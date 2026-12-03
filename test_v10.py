"""Tests v10 : page d'accueil, comptes patient et médecin, sessions, contrôle d'accès hors démo, tableau du médecin."""
from datetime import datetime

from fastapi.testclient import TestClient

import auth
import db as base
import main
from carnet_repond import Question
from lecture import Lecture

NOW = datetime(2026, 12, 9, 22, 30)


def client(demo=False):
    auth._echecs.clear()
    db = base.connexion(":memory:")
    app = main.creer_app(db, lire=lambda i, m: Lecture(lisible=True, valeur=1.2, unite="g/L", confiance="haute"),
                         modele=lambda t: Question(intention="compter_hypos"), maintenant=lambda: NOW,
                         planifier=False, exiger_relecture=False, demo=demo)
    return TestClient(app), db


PATIENT = {"prenom": "Hédi", "annee_naissance": 1956, "telephone": "22 123 456", "pin": "482913", "pin2": "482913"}
MEDECIN = {"nom": "Dr Fictif", "specialite": "Endocrinologie", "email": "dr@exemple.invalid", "mot_de_passe": "un-long-mot-de-passe"}


def test_secrets_haches_et_verifies():
    h = auth.hacher("482913")
    assert h.startswith("scrypt$") and "482913" not in h and auth.verifier("482913", h) and not auth.verifier("482914", h)
    assert auth.telephone_normalise("+216 22 123 456") == "22123456" and auth.telephone_normalise("12") is None
    assert not auth.pin_valide("111111") and not auth.pin_valide("123456") and auth.pin_valide("482913")


def test_inscription_puis_connexion_patient():
    c, _ = client()
    r = c.post("/api/inscription", json=PATIENT)
    assert r.status_code == 200 and r.json()["redirection"].startswith("/app/") and auth.COOKIE in r.cookies
    pid = int(r.json()["redirection"].split("/")[-1])
    assert c.get(f"/app/{pid}").status_code == 200                               # session ouverte : accès à son application
    assert c.post("/api/inscription", json=PATIENT).status_code == 409             # même numéro : refusé
    c.post("/api/deconnexion")
    assert c.get(f"/app/{pid}", follow_redirects=False).status_code == 303        # déconnecté : renvoyé vers la connexion
    assert c.post("/api/connexion", json={"telephone": "22123456", "pin": "482913"}).status_code == 200
    assert c.get(f"/aujourdhui/{pid}").status_code == 200


def test_mauvais_code_bloque_apres_5_essais():
    c, _ = client()
    c.post("/api/inscription", json=PATIENT)
    c.post("/api/deconnexion")
    for _ in range(5):
        assert c.post("/api/connexion", json={"telephone": "22123456", "pin": "000001"}).status_code == 401
    assert c.post("/api/connexion", json={"telephone": "22123456", "pin": "482913"}).status_code == 429


def test_hors_demo_un_patient_ne_voit_pas_un_autre():
    c, db = client()
    autre = base.creer_patient(db, "Autre")
    r = c.post("/api/inscription", json=PATIENT)
    pid = int(r.json()["redirection"].split("/")[-1])
    assert c.get(f"/aujourdhui/{autre}").status_code == 401
    assert c.post("/mesures", json={"patient_id": autre, "valeur": 1.2, "unite": "g/L", "moment": "a_jeun"}).status_code == 401
    assert c.post("/mesures", json={"patient_id": pid, "valeur": 1.2, "unite": "g/L", "moment": "a_jeun"}).json()["ok"]
    assert c.post("/patients").status_code == 403                                 # hors démo : création par l'inscription seulement


def test_medecin_ne_voit_que_les_patients_qui_lui_ont_donne_un_code():
    c, db = client()
    r = c.post("/api/inscription", json=PATIENT)
    pid = int(r.json()["redirection"].split("/")[-1])
    code = c.post(f"/medecins/{pid}", json={"nom": "Mon médecin"}).json()["code"]
    c.post("/api/deconnexion")
    medecin = TestClient(c.app)
    assert medecin.post("/api/medecin/inscription", json=MEDECIN).json()["redirection"] == "/medecin/tableau"
    assert medecin.get("/api/medecin/patients").json()["patients"] == []         # un compte médecin seul ne donne accès à personne
    assert medecin.get(f"/rapport/{pid}").status_code == 401
    assert medecin.post("/api/medecin/ajouter-patient", json={"code": "FAUXCODE12"}).status_code == 403
    assert medecin.post("/api/medecin/ajouter-patient", json={"code": code}).json()["ok"]
    liste = medecin.get("/api/medecin/patients").json()
    assert liste["medecin"]["nom"] == "Dr Fictif" and liste["patients"][0]["prenom"] == "Hédi" and liste["patients"][0]["age"] == 70
    page = medecin.get(f"/medecin/patient/{pid}").text
    assert "Hédi" in page and "← Mes patients" in page and "Imprimer" in page
    assert medecin.get(f"/rapport/{pid}").status_code == 200                      # lecture autorisée
    assert medecin.put(f"/plan/{pid}", json={"prises": [], "controles": []}).status_code == 401   # écriture refusée
    # le patient retire l'accès : le médecin ne le voit plus
    aid = [a for a in base.aidants_de(db, pid) if a["role"] == "medecin"][0]["id"]
    base.revoquer_aidant(db, pid, aid)
    assert medecin.get("/api/medecin/patients").json()["patients"] == []


def test_pages_accueil_et_connexion():
    c, _ = client(demo=True)
    accueil = c.get("/").text
    assert "Installer l" in accueil and "Je suis médecin" in accueil and 'href="/manifest/accueil"' in accueil
    assert c.get("/manifest/accueil").json()["start_url"] == "/"
    for chemin in ("/connexion", "/inscription", "/medecin/connexion", "/medecin/inscription"):
        assert c.get(chemin).status_code == 200
    assert "Créer un compte" in c.get("/medecin").text
    assert c.get("/medecin/tableau", follow_redirects=False).status_code == 303

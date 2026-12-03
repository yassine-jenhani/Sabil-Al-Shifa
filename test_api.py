"""Tests de l'API avec un FAUX modèle : aucune clé, aucun réseau."""
from datetime import datetime

from fastapi.testclient import TestClient

import db as base
import main
from carnet_repond import Question
from lecture import Lecture
from seed import semer

NOW = datetime(2026, 12, 1, 20, 0)


def client(lire=None, modele=None):
    db = base.connexion(":memory:")
    lire = lire or (lambda img, mime: Lecture(lisible=True, valeur=0.62, unite="g/L", confiance="haute"))
    modele = modele or (lambda t: Question(intention="compter_hypos", jours=14))
    app = main.creer_app(db, lire=lire, modele=modele, maintenant=lambda: NOW)
    return TestClient(app), db


def photo():
    return {"photo": ("lecteur.jpg", b"fake-bytes", "image/jpeg")}


def test_lecture_nette():
    c, _ = client()
    r = c.post("/lire-photo", files=photo(), data={"unite_profil": "g/L"}).json()
    assert r["valeur"] == 0.62 and r["unite"] == "g/L" and r["a_confirmer"] is False
    assert r["heure"]["source"] == "telephone" and r["heure"]["a_confirmer"] is False


def test_lecture_illisible_et_lo():
    c, _ = client(lire=lambda i, m: Lecture(lisible=False, probleme="reflet"))
    r = c.post("/lire-photo", files=photo()).json()
    assert r["lisible"] is False and r["valeur"] is None and r["a_confirmer"] is True
    c, _ = client(lire=lambda i, m: Lecture(lisible=True, hors_plage="LO", unite="mg/dL", confiance="haute"))
    assert c.post("/lire-photo", files=photo(), data={"unite_profil": "mg/dL"}).json()["a_confirmer"] is True


def test_unite_differente_demande_confirmation():
    c, _ = client(lire=lambda i, m: Lecture(lisible=True, valeur=3.4, unite="mmol/L", confiance="haute"))
    assert c.post("/lire-photo", files=photo(), data={"unite_profil": "g/L"}).json()["a_confirmer"] is True


def test_date_ambigue_du_lecteur():
    c, _ = client(lire=lambda i, m: Lecture(lisible=True, valeur=1.1, unite="g/L", confiance="haute", date_heure_brute="11/10 07:42"))
    h = c.post("/lire-photo", files=photo(), data={"unite_profil": "g/L"}).json()["heure"]
    assert h["a_confirmer"] is True and len(h["propositions"]) == 3 and h["source"] == "telephone"


def test_photo_trop_lourde():
    c, _ = client()
    gros = {"photo": ("x.jpg", b"0" * (main.TAILLE_MAX + 1), "image/jpeg")}
    assert c.post("/lire-photo", files=gros).status_code == 413


def test_mesure_hypo_alerte_fixe_et_unite_memorisee():
    c, db = client()
    pid = c.post("/patients").json()["id"]
    r = c.post("/mesures", json={"patient_id": pid, "valeur": 0.62, "unite": "g/L", "moment": "a_jeun",
                                 "contexte": ["tremblements_sueurs"]}).json()
    assert r["ok"] and r["mg"] == 62 and len(r["alertes"]) == 1 and "sous 0,70 g/L" in r["alertes"][0] and "15 à 20 g" in r["alertes"][0]
    assert base.profil_de(db, pid).unite == "g/L"


def test_valeur_aberrante_refusee():
    c, _ = client()
    pid = c.post("/patients").json()["id"]
    r = c.post("/mesures", json={"patient_id": pid, "valeur": 9.5, "unite": "g/L", "moment": "a_jeun"}).json()
    assert r["ok"] is False                                   # 950 mg/dL : hors de 20 à 600, on demande de vérifier
    r = c.post("/mesures", json={"patient_id": pid, "valeur": 1.2, "moment": "a_jeun"}).json()
    assert r["ok"] is False                                   # aucune unité connue : on demande


def test_tres_haute_message_fixe():
    c, _ = client()
    pid = c.post("/patients").json()["id"]
    r = c.post("/mesures", json={"patient_id": pid, "valeur": 3.4, "unite": "g/L", "moment": "apres_repas"}).json()
    assert "très élevée" in r["alertes"][0]


def test_moment_invalide_rejete():
    c, _ = client()
    pid = c.post("/patients").json()["id"]
    assert c.post("/mesures", json={"patient_id": pid, "valeur": 1, "unite": "g/L", "moment": "matin"}).status_code == 422


def test_resume_carnet_rapport_question_sur_donnees_de_demo():
    c, db = client()
    pid = semer(db, NOW)
    base.mettre_a_jour_profil(db, pid, traitements=["insuline"])
    obs = c.get(f"/resume/{pid}").json()
    assert obs[0]["code"] == "hypos" and obs[0]["gravite"] == "important"
    assert any(o["code"] == "a_jeun_haut" for o in obs)
    assert len(c.get(f"/carnet/{pid}").json()) >= 10
    page = c.get(f"/rapport/{pid}").text
    assert "IMPORTANT" in page and "▼" in page and "Aucun diagnostic" in page and "Question sur le carnet" in page
    assert r"\n\nMesures sources" in page   # \n écrit pour JavaScript, pas un vrai saut de ligne dans une chaîne
    q = c.post(f"/question/{pid}", json={"texte": "Combien de valeurs basses ?"}).json()
    assert "Valeurs sous 0,70 g/L" in q["reponse"] and len(q["sources"]) == 2


def test_question_interdite_ne_touche_pas_le_modele():
    appels = []
    c, db = client(modele=lambda t: appels.append(t) or Question(intention="moyenne"))
    pid = semer(db, NOW)
    r = c.post(f"/question/{pid}", json={"texte": "Dois-je augmenter ma dose ?"}).json()
    assert "Je ne peux répondre qu'à des questions chiffrées" in r["reponse"] and appels == [] and r["sources"] == []


def test_patient_inconnu():
    c, _ = client()
    assert c.get("/resume/999").status_code == 404


def test_synthese_verifiee_et_rejet_d_un_chiffre_invente():
    c, db = client(modele=None)
    pid = semer(db, NOW)
    bon = main.creer_app(db, maintenant=lambda: NOW, modele_texte=lambda p: "Il y a 2 valeurs basses [m43, m44].")
    mauvais = main.creer_app(db, maintenant=lambda: NOW, modele_texte=lambda p: "Il y a 99 valeurs basses [m43].")
    assert TestClient(bon).get(f"/synthese/{pid}").json()["synthese"] == "Il y a 2 valeurs basses [m43, m44]."
    assert TestClient(mauvais).get(f"/synthese/{pid}").json()["synthese"] is None      # 99 n'existe pas dans les faits

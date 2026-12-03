"""Tests v9 : écarts avec l'Annexe A déposée. Application installable, notifications (patient et proche),
espace médecin par code, fiches montrées seulement une fois relues. Aucune clé, aucun réseau."""
import json
from datetime import date, datetime

from fastapi.testclient import TestClient

import db as base
import fiches
import main
from carnet_repond import Question
from lecture import Lecture
from notifications import a_envoyer
from plan import Plan, Prise, cle_prise

NOW = datetime(2026, 12, 9, 22, 30)
ABO = {"endpoint": "https://push.exemple.invalid/abc", "keys": {"p256dh": "cle", "auth": "secret"}}


def client(exiger_relecture=False):
    db = base.connexion(":memory:")
    envois = []
    app = main.creer_app(db, lire=lambda i, m: Lecture(lisible=True, valeur=1.2, unite="g/L", confiance="haute"),
                         modele=lambda t: Question(intention="compter_hypos"), maintenant=lambda: NOW,
                         choisir_fiche=lambda q: fiches.ChoixFiche(fiche="ramadan"),
                         envoyer_notif=lambda abo, charge: envois.append((abo["endpoint"], charge)) or True,
                         planifier=False, exiger_relecture=exiger_relecture)
    return TestClient(app), db, app, envois


def plan_json():
    return {"prises": [{"code": "insuline_soir", "medicament": "Insuline lente", "heures": ["21:00"]}],
            "controles": ["2026-09-10", "2026-12-10"]}


# --- Ce que chacun reçoit ---------------------------------------------------------------------------------------
def test_patient_recoit_les_rappels_dus_et_non_faits():
    p = Plan(prises=[Prise("insuline_soir", "Insuline lente", ["21:00"]), Prise("matin", "Metformine", ["08:00"])],
             controles=[date(2026, 12, 10)], depuis=date(2026, 12, 1))
    faites = {cle_prise("insuline_soir", date(2026, 12, 9), "21:00"): "pris"}
    envois = a_envoyer(p, "Hédi", [], faites, NOW, roles=("patient",))
    titres = [c["titre"] for _, _, c in envois]
    assert any("2 h après le dîner" in t for t in titres)           # 22:00, dû et pas fait
    assert not any("Insuline" in t for t in titres)                  # déjà pris
    assert not any("Metformine" in t for t in titres)                # 08:00 : plus de 3 h, pas de rattrapage en rafale


def test_proche_recoit_les_alertes():
    p = Plan(prises=[Prise("insuline_soir", "Insuline lente", ["21:00"])], controles=[date(2026, 12, 10)])
    mesures = [{"id": "m1", "date": datetime(2026, 12, 9, 14, 0), "mg": 60, "moment": "avant_repas", "contexte": set()}]
    titres = [c["titre"] for _, _, c in a_envoyer(p, "Hédi", mesures, {}, NOW, roles=("aidant",))]
    assert "Hédi : sucre bas" in titres and "Hédi : prise non confirmée" in titres and "Hédi : contrôle demain" in titres


def test_notifications_envoyees_une_seule_fois_et_au_bon_role():
    c, db, app, envois = client()
    pid = c.post("/patients", params={"prenom": "Hédi (fictif)"}).json()["id"]
    c.put(f"/plan/{pid}", json=plan_json())
    assert c.post(f"/push/abonner/{pid}", json={"abonnement": ABO}).json()["ok"]
    code = c.post(f"/aidants/{pid}", json={"nom": "Sonia"}).json()["code"]
    abo2 = dict(ABO, endpoint="https://push.exemple.invalid/aidant")
    assert c.post("/aidant/abonner", json={"code": code, "abonnement": abo2}).json()["ok"]
    n = app.state.tour()
    assert n > 0
    vers_aidant = [ch for ep, ch in envois if ep.endswith("/aidant")]
    assert any("prise non confirmée" in ch["titre"] for ch in vers_aidant) and all(ch["url"] == "/aidant" for ch in vers_aidant)
    assert not any("Hédi (fictif)" in ch["titre"] for _, ch in envois)
    avant = len(envois)
    assert app.state.tour() == 0 and len(envois) == avant          # pas de doublon


def test_abonnement_invalide_et_code_aidant_revoque():
    c, db, app, envois = client()
    pid = c.post("/patients").json()["id"]
    assert c.post(f"/push/abonner/{pid}", json={"abonnement": {"endpoint": "http://pas-https"}}).status_code == 422
    r = c.post(f"/aidants/{pid}", json={"nom": "Sonia"}).json()
    c.post("/aidant/abonner", json={"code": r["code"], "abonnement": ABO})
    c.post(f"/aidants/{pid}/{r['id']}/revoquer")
    assert base.abonnements_de(db, pid, "aidant") == []              # un proche retiré ne reçoit plus rien


# --- Espace médecin -----------------------------------------------------------------------------------------------
def test_espace_medecin_par_code_du_patient():
    c, db, app, _ = client()
    pid = c.post("/patients").json()["id"]
    c.put(f"/plan/{pid}", json=plan_json())
    r = c.post(f"/medecins/{pid}", json={"nom": "Dr fictif"}).json()
    assert r["expire"] == "2027-01-08"
    page = c.post("/medecin/rapport", data={"code": r["code"]})
    assert page.status_code == 200 and "Points à vérifier" in page.text
    assert c.post("/medecin/rapport", data={"code": "FAUXCODE99"}).status_code == 403
    aidant = c.post(f"/aidants/{pid}", json={"nom": "Sonia"}).json()["code"]
    assert c.post("/medecin/rapport", data={"code": aidant}).status_code == 403        # un code d'aidant n'ouvre pas le rapport
    assert c.post("/aidant/alertes", json={"code": r["code"]}).status_code == 403      # un code de médecin n'ouvre pas l'espace aidant
    assert "Espace médecin" in c.get("/medecin").text


def test_code_medecin_expire():
    db = base.connexion(":memory:")
    pid = base.creer_patient(db)
    from aidant import empreinte
    base.ajouter_aidant(db, pid, "Dr", empreinte("CODE123456"), datetime(2026, 10, 1), role="medecin", expire=datetime(2026, 10, 31))
    assert base.aidant_par_empreinte(db, empreinte("CODE123456"), role="medecin", maintenant=datetime(2026, 12, 1)) is None
    assert base.aidant_par_empreinte(db, empreinte("CODE123456"), role="medecin", maintenant=datetime(2026, 10, 15)) is not None


# --- Fiches relues ----------------------------------------------------------------------------------------------------
def test_fiche_non_relue_pas_affichee(tmp_path, monkeypatch):
    monkeypatch.setattr(fiches, "FICHIER_RELECTURE", tmp_path / "rel.json")
    (tmp_path / "rel.json").write_text(json.dumps({"ramadan": {"relu_par": "", "date": ""}}), encoding="utf-8")
    r = fiches.repondre("Ramadan ?", lambda q: fiches.ChoixFiche(fiche="ramadan"), exiger_relecture=True)
    assert r["fiche"] is None and r["non_relue"] == "ramadan" and r["proposer_ajout"]
    (tmp_path / "rel.json").write_text(json.dumps({"ramadan": {"relu_par": "Dr X (fictif)", "date": "03/12/2026"}}), encoding="utf-8")
    r = fiches.repondre("Ramadan ?", lambda q: fiches.ChoixFiche(fiche="ramadan"), exiger_relecture=True)
    assert r["fiche"] == "ramadan" and r["valide_par"] == "Dr X (fictif), le 03/12/2026"


def test_par_defaut_l_api_exige_la_relecture():
    c, *_ = client(exiger_relecture=True)
    pid = c.post("/patients").json()["id"]
    r = c.post(f"/fiches/question/{pid}", json={"texte": "Je peux jeûner ?"}).json()
    assert r["fiche"] is None and "pas encore été relue" in r["texte"]


# --- Application installable -------------------------------------------------------------------------------------------
def test_application_installable():
    c, *_ = client()
    pid = c.post("/patients").json()["id"]
    m = c.get(f"/manifest/{pid}").json()
    assert m["start_url"] == f"/app/{pid}" and m["display"] == "standalone" and len(m["icons"]) == 3
    assert c.get("/manifest/aidant").json()["start_url"] == "/aidant"
    sw = c.get("/sw.js")
    assert sw.headers["service-worker-allowed"] == "/" and "showNotification" in sw.text
    page = c.get(f"/app/{pid}").text
    assert f'href="/manifest/{pid}"' in page and "serviceWorker" in page and "Activer les notifications" in page
    assert c.get("/static/icone-512.png").status_code == 200

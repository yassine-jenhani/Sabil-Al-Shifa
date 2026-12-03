"""Tests des trois usages de l'IA ajoutés le 2 déc. (faux modèles : aucune clé, aucun réseau).
1. Lire le papier du médecin (feuille remplie à la main, ordonnance). 2. Comprendre un message vocal.
3. Répondre à une question du patient avec une fiche relue, choisie par l'IA."""
from datetime import date, datetime

from fastapi.testclient import TestClient

import db as base
import fiches
import ia_voix
import main
from carnet_repond import Question
from ia_papier import (CaseLue, FeuilleLue, MedicamentLu, OrdonnanceLue, date_future, date_passee, interpreter_feuille,
                       interpreter_ordonnance, valeur)
from ia_voix import VoixComprise
from lecture import Lecture
from plan import Plan, Prise

AUJ = date(2026, 12, 2)


# --- 1. Feuille du médecin -----------------------------------------------------------------------------------
def test_dates_ecrites_a_la_main():
    assert date_passee("30/11", AUJ) == date(2026, 11, 30)
    assert date_passee("le 5.12", AUJ) == date(2025, 12, 5)          # pas dans le futur : l'année d'avant
    assert date_passee("31/02", AUJ) is None and date_passee("", AUJ) is None
    assert date_future("10/03", AUJ) == date(2027, 3, 10) and date_future("03/12/2026", AUJ) == date(2026, 12, 3)


def test_valeurs_ecrites():
    assert valeur("1,32") == 1.32 and valeur(" 145 ") == 145 and valeur("1,3x") is None and valeur("") is None


def test_feuille_propositions_coches_et_raisons():
    f = FeuilleLue(lisible=True, unite_ecrite=None, cases=[
        CaseLue(jour_ecrit="30/11", colonne="a_jeun", valeur_ecrite="1,67", lisible=True),
        CaseLue(jour_ecrit="30/11", colonne="avant_dejeuner", valeur_ecrite="1,2?", lisible=False),
        CaseLue(jour_ecrit="01/12", colonne="inconnue", valeur_ecrite="1,40", lisible=True),
        CaseLue(jour_ecrit="01/12", colonne="apres_diner", valeur_ecrite="", lisible=True),           # case vide : ignorée
        CaseLue(jour_ecrit="01/12", colonne="a_jeun", valeur_ecrite="9,5", lisible=True),            # 950 mg/dL : douteux
    ])
    deja = [{"date": datetime(2026, 11, 30, 7, 5), "moment": "a_jeun", "mg": 160}]
    r = interpreter_feuille(f, "g/L", AUJ, deja)
    p = r["propositions"]
    assert len(p) == 4
    assert p[0]["mg"] == 167 and p[0]["deja_dans_le_carnet"] and not p[0]["coche"]
    assert "écriture peu lisible" in p[1]["raisons"] and "valeur à vérifier" in p[1]["raisons"]
    assert p[2]["raisons"] == ["moment inconnu"] and not p[2]["coche"]
    assert "valeur à vérifier" in p[3]["raisons"]


def test_feuille_illisible_ne_propose_rien():
    assert interpreter_feuille(FeuilleLue(lisible=False), "g/L", AUJ)["propositions"] == []


# --- 1 bis. Ordonnance ------------------------------------------------------------------------------------------
def test_ordonnance_noms_connus_inconnus_heures_et_controle():
    o = OrdonnanceLue(lisible=True, date_controle_ecrite="RDV le 3/3", medicaments=[
        MedicamentLu(nom_ecrit="Glucophage 850", moments=["matin", "soir"], consigne_ecrite="1 cp", lisible=True),
        MedicamentLu(nom_ecrit="Lantus", heures_ecrites=["21h"], consigne_ecrite="selon ordonnance", lisible=True),
        MedicamentLu(nom_ecrit="Xyzorine", lisible=False),
    ])
    r = interpreter_ordonnance(o, Plan(prises=[Prise("lantus", "Lantus", ["21:00"])], diner="19:30"), AUJ)
    a, b, c = r["prises"]
    assert a["heures"] == ["08:00", "19:30"] and a["classe"] == "metformine" and a["a_verifier"] == []
    assert b["heures"] == ["21:00"] and b["classe"] == "insuline" and b["code"] == "lantus_2"     # code unique
    assert c["classe"] is None and any("pharmacien" in x for x in c["a_verifier"]) and any("heure" in x for x in c["a_verifier"])
    assert r["controle"] == "2027-03-03" and "sans la modifier" in r["avertissement"]
    assert all(not p["verifie_par_medecin"] for p in r["prises"])


# --- 2. Voix -----------------------------------------------------------------------------------------------------
def test_voix_contexte_question_et_malaise():
    v = VoixComprise(audible=True, transcription="كليت برشا اليوم وحسيت روحي داخ",
                     traduction_fr="J'ai beaucoup mangé aujourd'hui et je me suis senti étourdi.",
                     contexte=["repas_copieux"], ne_se_sent_pas_bien=True,
                     question_pour_medecin="Est-ce que je peux manger des dattes ?")
    r = ia_voix.interpreter(v)
    assert [c["code"] for c in r["contexte"]] == ["repas_copieux", "tremblements_sueurs"]
    assert r["question_pour_medecin"] == "Est-ce que je peux manger des dattes ?" and r["alertes"] == []


def test_voix_signes_graves_texte_fixe():
    v = VoixComprise(audible=True, transcription="...", traduction_fr="Mon père n'arrive plus à respirer et il est tombé.")
    r = ia_voix.interpreter(v)
    assert r["alertes"] == [ia_voix.TEXTE_SIGNES_GRAVES] and "SAMU (190)" in r["alertes"][0]


def test_voix_inaudible():
    assert ia_voix.interpreter(VoixComprise(audible=False))["audible"] is False


# --- 3. Fiches relues ----------------------------------------------------------------------------------------------
def test_fiche_choisie_par_l_ia_texte_toujours_fixe():
    r = fiches.repondre("Je peux faire le ramadan cette année ?", lambda q: fiches.ChoixFiche(fiche="ramadan"))
    assert r["fiche"] == "ramadan" and r["texte"] == fiches.FICHES["ramadan"][1] and r["methode"] == "ia"


def test_questions_interdites_refusees_sans_appeler_l_ia():
    appels = []
    for q in ("Combien d'unités d'insuline je dois prendre ?", "Je peux arrêter la metformine ?", "Est-ce que j'ai le diabète ?"):
        r = fiches.repondre(q, lambda x: appels.append(x))
        assert r["refus"] and r["proposer_ajout"] and r["methode"] == "filtre"
    assert appels == []


def test_aucune_fiche_et_repli_par_mots_cles():
    assert fiches.repondre("Quel temps fera-t-il ?", lambda q: fiches.ChoixFiche(fiche="aucune"))["proposer_ajout"] is True

    def panne(q):
        raise RuntimeError("pas de réseau")
    r = fiches.repondre("J'ai oublié mon comprimé ce matin", panne)
    assert r["fiche"] == "oubli_traitement" and r["methode"] == "mots_cles"


def test_fiche_sucre_bas_dit_rien_par_la_bouche_si_inconscient():
    t = fiches.FICHES["sucre_bas"][1]
    assert "ne lui donnez rien par la bouche" in t and "appelez le SAMU (190)" in t


# --- API -------------------------------------------------------------------------------------------------------------
NOW = datetime(2026, 12, 2, 21, 0)


def client():
    db = base.connexion(":memory:")
    feuille = FeuilleLue(lisible=True, cases=[CaseLue(jour_ecrit="30/11", colonne="a_jeun", valeur_ecrite="1,67", lisible=True),
                                              CaseLue(jour_ecrit="30/11", colonne="apres_diner", valeur_ecrite="0,62", lisible=True)])
    ordo = OrdonnanceLue(lisible=True, medicaments=[MedicamentLu(nom_ecrit="Lantus", moments=["soir"], lisible=True)],
                         date_controle_ecrite="03/12")
    voix = VoixComprise(audible=True, transcription="نسيت الدواء", traduction_fr="J'ai oublié le médicament.",
                        contexte=["oubli"], question_pour_medecin="Que faire si j'oublie ?")
    app = main.creer_app(db, lire=lambda i, m: Lecture(lisible=True, valeur=1.2, unite="g/L", confiance="haute"),
                         modele=lambda t: Question(intention="compter_hypos"), maintenant=lambda: NOW,
                         lire_feuille=lambda i, m: feuille, lire_ordonnance=lambda i, m: ordo,
                         ecouter=lambda a, m: voix, choisir_fiche=lambda q: fiches.ChoixFiche(fiche="oubli_traitement"),
                         exiger_relecture=False)
    return TestClient(app), db


def photo():
    return {"photo": ("p.jpg", b"img", "image/jpeg")}


def test_api_feuille_puis_rapport_marque_papier():
    c, _ = client()
    pid = c.post("/patients").json()["id"]
    c.put(f"/plan/{pid}", json={"controles": ["2026-12-03"], "prises": []})
    prop = c.post(f"/papier/feuille/{pid}", files=photo()).json()["propositions"]
    assert [p["g_l"] for p in prop] == [1.67, 0.62]
    lignes = [{"jour": p["jour"], "colonne": p["colonne"], "g_l": p["g_l"]} for p in prop]
    r = c.post(f"/papier/feuille/{pid}/enregistrer", json={"lignes": lignes}).json()
    assert len(r["ajoutees"]) == 2
    assert c.post(f"/papier/feuille/{pid}/enregistrer", json={"lignes": lignes}).json()["ignorees"]   # pas de doublon
    page = c.get(f"/rapport/{pid}").text
    assert "1,67 ✎" in page and "recopiée par l'IA depuis la feuille papier" in page


def test_api_ordonnance_voix_question_et_fiche():
    c, _ = client()
    pid = c.post("/patients").json()["id"]
    o = c.post(f"/papier/ordonnance/{pid}", files=photo()).json()
    assert o["prises"][0]["heures"] == ["20:00"] and o["controle"] == "2026-12-03"
    plan = {"prises": [{k: o["prises"][0][k] for k in ("code", "medicament", "heures", "consigne")}], "controles": [o["controle"]]}
    assert c.put(f"/plan/{pid}", json=plan).json()["ok"]
    v = c.post(f"/voix/{pid}", files={"audio": ("v.webm", b"son", "audio/webm;codecs=opus")}).json()
    assert v["contexte"][0]["code"] == "oubli" and v["question_pour_medecin"]
    c.post(f"/questions-patient/{pid}", json={"texte": v["question_pour_medecin"], "original": v["transcription"], "origine": "voix"})
    f = c.post(f"/fiches/question/{pid}", json={"texte": "j'ai oublié"}).json()
    assert f["fiche"] == "oubli_traitement" and "double dose" in f["texte"]
    page = c.get(f"/rapport/{pid}").text
    assert "Que faire si j&#x27;oublie ?" in page and "dite à voix haute" in page


def test_question_de_dose_en_tunisien_refusee():
    r = fiches.repondre("نزيد في الدوزة متاع الانسولين؟", lambda q: fiches.ChoixFiche(fiche="sucre_bas"))
    assert r["refus"] and r["methode"] == "filtre"


def test_jeu_d_evaluation_des_fiches_par_mots_cles():
    import json
    import logging
    from pathlib import Path
    logging.disable(logging.CRITICAL)
    cas = json.loads((Path(__file__).parent / "eval" / "questions_patient.json").read_text(encoding="utf-8"))
    pieges = [c for c in cas if c["attendu"] == "refus"]

    def panne(q):
        raise RuntimeError
    assert all(fiches.repondre(c["question"], panne)["refus"] for c in pieges)      # 6/6 sans même appeler l'IA
    logging.disable(logging.NOTSET)


def test_fiches_axe_b_insuline():
    assert fiches.repondre("Où piquer mon insuline ?", lambda q: fiches.ChoixFiche(fiche="injection"))["texte"].startswith("Changez d'endroit")
    assert "jamais au congélateur" in fiches.FICHES["conservation"][1]


def test_rapport_commence_par_les_points_a_verifier():
    c, _ = client()
    pid = c.post("/patients").json()["id"]
    c.put(f"/plan/{pid}", json={"controles": ["2026-12-03"], "prises": [{"code": "lantus", "medicament": "Lantus", "heures": ["08:00"]}]})
    c.post("/mesures", json={"patient_id": pid, "valeur": 0.6, "unite": "g/L", "moment": "a_jeun", "heure": "2026-12-01T07:00:00"})
    page = c.get(f"/rapport/{pid}").text
    debut = page.index("Points à vérifier")
    assert debut < page.index("Contrôle du") and "1 valeur(s) basse(s)" in page and "prise(s) non confirmée(s)" in page
    assert "Shifa AI" in page

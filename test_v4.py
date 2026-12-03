"""Tests v4 (après l'entretien du 2 déc.) : plan du médecin, rappels, cycle de 3 jours, aidant, encouragements,
questions d'avant contrôle, rapport du contrôle. Aucune clé, aucun réseau."""
from datetime import date, datetime, timedelta

from fastapi.testclient import TestClient

import db as base
import main
from aidant import alertes_aidant, empreinte, nouveau_code
from carnet_repond import Question
from controle import evolution, grille_cycle, malaises_entre_controles, observance
from encouragements import MESSAGES as ENC, choisir
from lecture import Lecture
from messages_fixes import MESSAGES, alertes_pour, texte_hypo_aidant
from plan import Plan, Prise, cle_prise, colonne_de, heures_cycle, jours_du_cycle, lire_cle_prise, rappels_du_jour, verifier

CONTROLE = date(2026, 12, 10)
PRECEDENT = date(2026, 9, 10)


def plan_demo(**kw):
    base_kw = dict(prises=[Prise("insuline_soir", "Insuline lente", ["21:00"], "comme écrit sur l'ordonnance"),
                           Prise("comprime_matin", "Metformine", ["08:00"])],
                   controles=[PRECEDENT, CONTROLE], depuis=date(2026, 9, 1))
    base_kw.update(kw)
    return Plan(**base_kw)


def m(i, dt, mg, moment, repas=None, contexte=(), symptomes=False):
    return {"id": f"m{i}", "date": dt, "mg": mg, "moment": moment, "repas": repas, "contexte": set(contexte),
            "corrige": False, "symptomes": symptomes}


def cycle_complet(controle, mg=150, debut=0):
    out, i = [], debut
    for j in (controle - timedelta(days=k) for k in (3, 2, 1)):
        for h, moment, repas in ((7, "a_jeun", None), (12, "avant_repas", "dejeuner"), (15, "apres_repas", "dejeuner"),
                                 (19, "avant_repas", "diner"), (22, "apres_repas", "diner")):
            i += 1
            out.append(m(i, datetime.combine(j, datetime.min.time()).replace(hour=h), mg, moment, repas))
    return out


# --- Plan et cycle -----------------------------------------------------------------------------------------
def test_cycle_trois_jours_avant_le_controle_et_heures():
    p = plan_demo()
    assert jours_du_cycle(p, CONTROLE) == [date(2026, 12, 7), date(2026, 12, 8), date(2026, 12, 9)]
    assert heures_cycle(p) == {"a_jeun": "07:00", "avant_dejeuner": "12:30", "apres_dejeuner": "15:00",
                               "avant_diner": "19:30", "apres_diner": "22:00"}


def test_colonne_repas_explicite_ou_deduit_de_l_heure():
    assert colonne_de(m(1, datetime(2026, 12, 7, 13, 0), 120, "avant_repas", "diner")) == "avant_diner"   # le patient a précisé
    assert colonne_de(m(2, datetime(2026, 12, 7, 15, 0), 120, "apres_repas")) == "apres_dejeuner"         # déduit (avant 17 h)
    assert colonne_de(m(3, datetime(2026, 12, 7, 3, 0), 120, "nuit")) is None


def test_plan_mal_forme_refuse_mais_contenu_medical_jamais_juge():
    assert verifier(plan_demo(prises=[Prise("a", "X", ["25:00"])]))
    assert verifier(plan_demo(prises=[Prise("a", "X", ["08:00"]), Prise("a", "Y", ["09:00"])]))
    assert verifier(plan_demo(prises=[Prise("ok", "N'importe quel nom", ["08:00"], "2 comprimés")])) == []


def test_rappels_un_jour_du_cycle():
    p = plan_demo()
    jour = date(2026, 12, 8)
    mesures = [m(1, datetime(2026, 12, 8, 7, 5), 140, "a_jeun")]
    faites = {cle_prise("comprime_matin", jour, "08:00"): "pris"}
    r = rappels_du_jour(p, jour, mesures, faites, maintenant=datetime(2026, 12, 8, 23, 0))
    types = [x["type"] for x in r]
    assert types.count("mesure") == 5 and types.count("prise") == 2
    assert [x["fait"] for x in r if x["type"] == "mesure" and x["colonne"] == "a_jeun"] == [True]
    insuline = next(x for x in r if x["titre"] == "Insuline lente")
    assert insuline["en_retard"] and "recopiée, non vérifiée par le médecin" in insuline["texte"]
    assert all("dose" not in x["texte"].lower() or "aucune" in x["texte"].lower() for x in r)
    assert [x["heure"] for x in r] == sorted(x["heure"] for x in r)


def test_rappels_controle_j7_veille_et_debut_du_cycle():
    p = plan_demo()
    suivi = [{"libelle": "Examen du fond d'œil", "statut": "a_prevoir"}]
    j7 = rappels_du_jour(p, CONTROLE - timedelta(days=7), [], {}, suivi, datetime(2026, 12, 3, 9))
    assert any(x["type"] == "controle" and "fond d'œil" in x["texte"] for x in j7)
    veille_cycle = rappels_du_jour(p, date(2026, 12, 6), [], {}, (), datetime(2026, 12, 6, 9))
    assert any(x["type"] == "info" and "Demain commencent vos 3 jours" in x["texte"] for x in veille_cycle)
    hors_cycle = rappels_du_jour(p, date(2026, 11, 20), [], {}, (), datetime(2026, 11, 20, 9))
    assert {x["type"] for x in hors_cycle} == {"prise"}            # hors cycle : pas de mesure imposée


def test_cle_de_prise_verifiee_contre_le_plan():
    p = plan_demo()
    assert lire_cle_prise(p, "prise:insuline_soir:2026-12-08:21:00")[2] == "21:00"
    assert lire_cle_prise(p, "prise:insuline_soir:2026-12-08:09:00") is None     # heure absente du plan
    assert lire_cle_prise(p, "prise:inconnu:2026-12-08:21:00") is None
    assert lire_cle_prise(p, "prise:insuline_soir:2026-13-40:21:00") is None


# --- Contrôle ----------------------------------------------------------------------------------------------
def test_grille_du_controle_remplie_et_valeurs_basses():
    p = plan_demo()
    mesures = cycle_complet(CONTROLE)
    mesures[0]["mg"] = 62
    g = grille_cycle(p, mesures, CONTROLE)
    assert g["remplies"] == 15 and g["attendues"] == 15
    assert g["jours"][0]["cases"]["a_jeun"]["bas"] is True and g["jours"][0]["cases"]["a_jeun"]["g_l"] == 0.62


def test_evolution_par_moment_avec_sources():
    p = plan_demo()
    mesures = cycle_complet(PRECEDENT, mg=180) + cycle_complet(CONTROLE, mg=140, debut=100)
    ev = evolution(p, mesures, date(2026, 12, 9))
    a_jeun = next(l for l in ev["lignes"] if l["colonne"] == "a_jeun")
    assert (a_jeun["avant_g_l"], a_jeun["maintenant_g_l"], a_jeun["nb_avant"], a_jeun["nb_maintenant"]) == (1.8, 1.4, 3, 3)
    assert len(a_jeun["ids"]) == 6


def test_evolution_sans_controle_precedent():
    assert evolution(plan_demo(controles=[CONTROLE]), [], date(2026, 12, 9))["comparable"] is False


def test_malaises_entre_deux_controles():
    p = plan_demo()
    mesures = [m(1, datetime(2026, 10, 3, 13), 64, "avant_repas"),
               m(2, datetime(2026, 10, 9, 11), 150, "autre", contexte=["tremblements_sueurs"], symptomes=True),
               m(3, datetime(2026, 11, 2, 8), 130, "a_jeun"),
               m(4, datetime(2026, 8, 1, 8), 60, "a_jeun")]                       # avant le contrôle précédent
    mal = malaises_entre_controles(p, mesures, date(2026, 12, 9))
    assert [x["id"] for x in mal] == ["m1", "m2"]
    assert mal[0]["raisons"] == ["valeur basse"] and "signes signalés" in mal[1]["raisons"]


def test_observance_declaree_depuis_le_controle_precedent():
    p = plan_demo(prises=[Prise("comprime_matin", "Metformine", ["08:00"])], controles=[date(2026, 12, 1), CONTROLE])
    faites = {cle_prise("comprime_matin", date(2026, 12, d), "08:00"): "pris" for d in (2, 3, 5)}
    o = observance(p, faites, date(2026, 12, 5), datetime(2026, 12, 5, 12))
    assert (o[0]["prevues"], o[0]["declarees_prises"], o[0]["non_confirmees"]) == (5, 3, 2)
    assert o[0]["dernieres_non_confirmees"] == ["01/12 08:00", "04/12 08:00"]


# --- Aidant ------------------------------------------------------------------------------------------------
def test_code_aidant_sur_et_empreinte_seulement():
    c = nouveau_code()
    assert len(c) == 10 and c.isalnum() and not set(c) & set("0O1lI")
    assert empreinte(c) == empreinte(c.lower()) and empreinte(c) != c


def test_alertes_aidant_prise_non_confirmee_valeur_basse_cycle_et_veille():
    p = plan_demo()
    now = datetime(2026, 12, 9, 22, 30)                         # veille du contrôle, après 21 h + 60 min
    mesures = [m(1, datetime(2026, 12, 9, 14, 5), 62, "avant_repas")] + \
              [m(2, datetime(2026, 12, 8, 7, 0), 140, "a_jeun")]   # hier : seulement 1 mesure sur 5
    faites = {cle_prise("comprime_matin", now.date(), "08:00"): "pris"}
    al = alertes_aidant(p, "Hédi", mesures, faites, now)
    types = [a["type"] for a in al]
    assert types[0] == "valeur_basse" and "ne lui donnez rien à boire ni à manger" in al[0]["texte"]
    assert "prise_non_confirmee" in types and "cycle_incomplet" in types and "controle_demain" in types
    prise = next(a for a in al if a["type"] == "prise_non_confirmee")
    assert "Insuline lente" in prise["texte"] and "doubler" in prise["texte"]       # jamais « rattraper » une dose


def test_pas_d_alerte_de_prise_avant_le_delai():
    p = plan_demo()
    al = alertes_aidant(p, "Hédi", [], {}, datetime(2026, 11, 20, 21, 30))           # 30 min après 21:00 : trop tôt
    assert not [a for a in al if a["type"] == "prise_non_confirmee" and "Insuline" in a["texte"]]


# --- Messages fixes révisés après l'entretien ----------------------------------------------------------------
def test_tres_haute_oriente_selon_les_signes_pas_selon_le_chiffre_seul():
    t = MESSAGES["tres_haute"]["texte"]
    assert "Contactez votre médecin aujourd'hui" not in t
    assert "urgences" in t and "respirez mal" in t and "si vos valeurs restent élevées" in t
    assert alertes_pour(320, [], {"insuline"})[0] == t


def test_message_aidant_hypo_rien_par_la_bouche_si_inconscient():
    t = texte_hypo_aidant("Hédi", "14:05", 0.62)
    assert "0,62 g/L" in t and "sucre rapide" in t and "aliment qui tient" in t and "SAMU (190)" in t


# --- Encouragements ----------------------------------------------------------------------------------------
def test_encouragements_fixes_sans_reproche():
    for code, msg in ENC.items():
        assert msg["fr"] and msg["tn"]
        assert not any(mot in msg["fr"].lower() for mot in ("oublié", "pas fait", "manqué", "dommage", "devriez"))


def test_encouragement_cycle_complet_ou_merci():
    p = plan_demo()
    dernier = date(2026, 12, 9)
    assert choisir(p, dernier, cycle_complet(CONTROLE) + [m(999, datetime(2026, 11, 1, 8), 140, "a_jeun")], {}) == "cycle_complet"
    partiel = cycle_complet(CONTROLE)[:7] + [m(999, datetime(2026, 11, 1, 8), 140, "a_jeun")]
    assert choisir(p, dernier, partiel, {}) == "cycle_merci"


def test_encouragement_premiere_mesure_et_retour():
    p = plan_demo()
    assert choisir(p, date(2026, 11, 20), [m(1, datetime(2026, 11, 20, 8), 140, "a_jeun")], {}) == "premiere_mesure"
    mesures = [m(1, datetime(2026, 11, 1, 8), 140, "a_jeun"), m(2, datetime(2026, 11, 20, 8), 140, "a_jeun")]
    assert choisir(p, date(2026, 11, 20), mesures, {}) == "retour"


# --- API -----------------------------------------------------------------------------------------------------
NOW = datetime(2026, 12, 9, 22, 30)


def client():
    db = base.connexion(":memory:")
    app = main.creer_app(db, lire=lambda img, mime: Lecture(lisible=True, valeur=0.62, unite="g/L", confiance="haute"),
                         modele=lambda t: Question(intention="compter_hypos", jours=14), maintenant=lambda: NOW)
    return TestClient(app), db


PLAN = {"prises": [{"code": "insuline_soir", "medicament": "Insuline lente", "heures": ["21:00"]}],
        "controles": ["2026-09-10", "2026-12-10"], "ramadan": "deconseille_par_medecin"}


def test_api_parcours_complet_patient_aidant_medecin():
    c, _ = client()
    pid = c.post("/patients", params={"prenom": "Hédi (fictif)"}).json()["id"]
    r = c.put(f"/plan/{pid}", json=PLAN).json()
    assert r["ok"] and "aucune dose" in r["avertissement"] and "ne pas jeûner" in r["ramadan"]
    for h, moment, repas in ((7, "a_jeun", None), (12, "avant_repas", "dejeuner")):
        c.post("/mesures", json={"patient_id": pid, "valeur": 1.4, "unite": "g/L", "moment": moment, "repas": repas,
                                 "heure": f"2026-12-09T{h:02d}:00:00"})
    jour = c.get(f"/aujourdhui/{pid}").json()
    assert jour["questions_avant_controle"] is True
    assert sum(1 for x in jour["rappels"] if x["type"] == "mesure" and x["fait"]) == 2
    # Aidant : code montré une fois, alertes protégées
    code = c.post(f"/aidants/{pid}", json={"nom": "Sonia (fille)"}).json()["code"]
    assert c.post("/aidant/alertes", json={"code": "FAUXCODE12"}).status_code == 403
    al = c.post("/aidant/alertes", json={"code": code}).json()
    assert al["patient"] == "Hédi (fictif)" and any(a["type"] == "prise_non_confirmee" for a in al["alertes"])
    cle = "prise:insuline_soir:2026-12-09:21:00"
    assert c.post("/aidant/prise", json={"code": code, "cle": cle, "statut": "pris"}).json()["ok"]
    al = c.post("/aidant/alertes", json={"code": code}).json()
    assert not any(a["type"] == "prise_non_confirmee" for a in al["alertes"])
    # Questions d'avant contrôle et rapport du médecin
    assert c.put(f"/pre-controle/{pid}", json={"reponses": {"pieds": "oui", "vue": "non"}}).json()["controle"] == "2026-12-10"
    d = c.get(f"/controle/{pid}").json()
    assert d["tableau"]["remplies"] == 2 and d["reponses"][0] == {"code": "pieds", "libelle": "Fourmillements, brûlures ou engourdissement des pieds", "reponse": "oui"}
    page = c.get(f"/rapport/{pid}").text
    assert "Contrôle du 10/12/2026" in page and "Mesures du cycle : 2 sur 15" in page and "Déclarées prises" in page
    assert "Carnet peu rempli" not in page                           # rythme « cycle de contrôle » : pas de faux reproche
    # Révocation
    aid = c.get(f"/aidants/{pid}").json()[0]["id"]
    assert c.post(f"/aidants/{pid}/{aid}/revoquer").json()["ok"]
    assert c.post("/aidant/alertes", json={"code": code}).status_code == 403


def test_api_refuse_une_prise_hors_plan_ou_future():
    c, _ = client()
    pid = c.post("/patients").json()["id"]
    c.put(f"/plan/{pid}", json=PLAN)
    assert c.post(f"/prises/{pid}", json={"cle": "prise:autre:2026-12-09:21:00", "statut": "pris"}).status_code == 422
    assert c.post(f"/prises/{pid}", json={"cle": "prise:insuline_soir:2026-12-12:21:00", "statut": "pris"}).status_code == 422
    assert c.put(f"/plan/{pid}", json={**PLAN, "prises": [{"code": "x", "medicament": "Y", "heures": ["8h"]}]}).status_code == 422


def test_pages_simples_patient_et_aidant():
    c, _ = client()
    pid = c.post("/patients").json()["id"]
    page = c.get(f"/app/{pid}").text
    assert f"const PID = {pid};" in page and "Je ne me sens pas bien" in page and "innerHTML" not in page
    assert "Espace aidant" in c.get("/aidant").text


# --- v7 : tous les adultes, affichage adapté à l'âge -----------------------------------------------------------
def test_personnalisation_par_age_et_situation():
    from profil import Profil
    assert Profil(annee_naissance=1956).personnalisation(2026)["affichage"] == "grand"          # 70 ans : grand affichage
    assert Profil(annee_naissance=1992).personnalisation(2026)["affichage"] == "standard"       # 34 ans
    assert Profil(annee_naissance=1992, affichage="grand").personnalisation(2026)["affichage"] == "grand"   # choix du patient
    assert Profil().personnalisation(2026)["affichage"] == "standard"                            # âge inconnu
    seul = Profil(annee_naissance=1992, vit_seul=True).personnalisation(2026, nb_aidants=0)
    assert [c["code"] for c in seul["conseils"]] == ["ajouter_proche"]
    assert Profil(annee_naissance=1956, vit_seul=True).personnalisation(2026, nb_aidants=1)["conseils"] == []
    mineur = Profil(annee_naissance=2012).personnalisation(2026)
    assert mineur["conseils"][0]["code"] == "mineur" and "pédiatre" in mineur["conseils"][0]["texte"]


def test_api_profil_et_aujourdhui_personnalise():
    c, _ = client()
    pid = c.post("/patients").json()["id"]
    assert c.put(f"/profil/{pid}", json={"annee_naissance": 1955, "vit_seul": True}).json()["ok"]
    p = c.get(f"/profil/{pid}").json()
    assert p["vit_seul"] is True and p["personnalisation"]["affichage"] == "grand"
    j = c.get(f"/aujourdhui/{pid}").json()["personnalisation"]
    assert j["parler_en_premier"] and j["conseils"][0]["code"] == "ajouter_proche"
    c.post(f"/aidants/{pid}", json={"nom": "Sonia"})
    assert c.get(f"/aujourdhui/{pid}").json()["personnalisation"]["conseils"] == []
    assert c.put(f"/profil/{pid}", json={"annee_naissance": 1850}).status_code == 422

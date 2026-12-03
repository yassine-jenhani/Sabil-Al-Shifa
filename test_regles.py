"""Tests des règles médicales du carnet (objectifs, hypoglycémie, messages fixes, suivi).
Chaque test indique la règle qu'il protège. Aucune clé, aucun réseau."""
import re
import sqlite3
from datetime import date, datetime, timedelta

from fastapi.testclient import TestClient

import db as base
import main
from carnet_repond import Question
from clinique import lire_carnet
from lecture import Lecture
from medicaments import classer, profil_depuis_noms
from messages_fixes import MESSAGES, alertes_pour
from profil import OBJECTIFS, Profil
from suivi import etat_suivi

NOW = datetime(2026, 12, 1, 20, 0)


def mk(i, jours_avant, h, mg, moment, **kw):
    d = (NOW - timedelta(days=jours_avant)).replace(hour=h, minute=0)
    return {"id": f"m{i}", "date": d, "mg": mg, "moment": moment, **kw}


def codes(mesures, profil, **kw):
    return {o.code: o for o in lire_carnet(mesures, profil, maintenant=NOW, **kw)}


def client(**kw):
    db = base.connexion(":memory:")
    lire = kw.get("lire") or (lambda img, mime: Lecture(lisible=True, valeur=0.62, unite="g/L", confiance="haute"))
    app = main.creer_app(db, lire=lire, modele=lambda t: Question(intention="compter_hypos"), maintenant=lambda: NOW)
    return TestClient(app), db


# --- Médicaments : « insulinosécréteurs » = sulfamides ET glinides (hypoglycémie sous insuline ou insulinosécréteurs)
def test_glinide_est_a_risque_d_hypo():
    t, reconnus, inconnus = profil_depuis_noms(["Novonorm 1 mg", "Daonil 5mg", "Glucophage 1000", "Lantus", "Zzzxyl"])
    assert t == {"sulfamides", "autres_comprimes", "insuline"} and inconnus == ["Zzzxyl"]
    assert Profil(traitements={"sulfamides"}).risque_hypo
    assert profil_depuis_noms(["Glucovance"])[0] == {"sulfamides", "autres_comprimes"}      # association metformine + sulfamide
    assert profil_depuis_noms(["Januvia", "Jardiance", "Victoza"])[0] == {"autres_comprimes"}   # pas d'hypo à eux seuls
    assert classer("DIAMICRON LM 60") == "sulfamide" and classer("glucophage") == "metformine" and classer("???") is None


# --- Objectifs personnalisés (choisis par le médecin)
def test_objectifs_personnalises_et_effet_sur_les_observations():
    assert OBJECTIFS["strict"]["cible"] == (80, 120) and OBJECTIFS["strict"]["apres"] == 160
    assert OBJECTIFS["standard"]["cible"] == (80, 130) and OBJECTIFS["standard"]["apres"] == 180
    assert OBJECTIFS["allege"]["cible"][1] == 150 and OBJECTIFS["allege"]["apres"] == 200
    m = [mk(i, i, 7, 140, "a_jeun") for i in range(1, 9)]
    def profil(nom):
        pre = OBJECTIFS[nom]
        return Profil(cible_a_jeun=pre["cible"], cible_apres_repas_max=pre["apres"], objectif=nom)
    assert "a_jeun_haut" in codes(m, profil("standard")) and "a_jeun_haut" in codes(m, profil("strict"))
    assert "a_jeun_haut" not in codes(m, profil("allege"))                    # 1,40 g/L est acceptable avec un objectif allégé


def test_objectif_enregistre_par_le_medecin():
    db = base.connexion(":memory:")
    pid = base.creer_patient(db, "x")
    base.mettre_a_jour_profil(db, pid, objectif="allege")
    p = base.profil_de(db, pid)
    assert (p.objectif, p.cible_a_jeun, p.cible_apres_repas_max) == ("allege", (80, 150), 200)
    base.mettre_a_jour_profil(db, pid, objectif="strict", cible_max=125)        # une borne explicite l'emporte sur le préréglage
    assert base.profil_de(db, pid).cible_a_jeun == (80, 125)
    try:
        base.mettre_a_jour_profil(db, pid, objectif="nimporte")
        assert False
    except ValueError:
        pass


# --- Hypoglycémie : sévérité, nuit, sulfamides
def test_hypo_sous_sulfamide_ou_la_nuit_est_importante():
    une = [mk(1, 2, 16, 62, "avant_repas")]
    assert codes(une, Profil(traitements={"insuline"}))["hypos"].gravite == "a_discuter"      # une hypo légère isolée
    sulf = codes(une, Profil(traitements={"sulfamides"}))["hypos"]
    assert sulf.gravite == "important" and "action prolongée" in sulf.texte                    # peut récidiver
    nuit = [mk(1, 2, 3, 65, "nuit")]
    assert codes(nuit, Profil(traitements={"insuline"}))["hypos"].gravite == "important"       # resucrage impossible en dormant


def test_hypo_non_ressentie_et_hypo_severe():
    m = [mk(1, 2, 16, 60, "avant_repas", contexte={"sans_signe"}), mk(2, 4, 9, 118, "a_jeun", contexte={"aide_tierce"})]
    o = codes(m, Profil(traitements={"insuline"}))
    assert o["hypo_non_ressentie"].gravite == "important" and o["hypo_non_ressentie"].ids == ["m1"]
    assert o["hypo_severe"].gravite == "important" and o["hypo_severe"].ids == ["m2"]          # sévère = aide d'un tiers, même si la valeur est normale


def test_zone_de_coma_signalee():
    o = codes([mk(1, 1, 4, 25, "nuit")], Profil())["hypos"]
    assert "sous 0,30 g/L" in o.texte and o.gravite == "important"


def test_collation_au_coucher():
    m = [mk(1, 1, 22, 100, "coucher"), mk(2, 2, 22, 110, "coucher"), mk(3, 3, 22, 150, "coucher")]
    assert "coucher_bas" in codes(m, Profil(traitements={"insuline"}))
    assert "coucher_bas" not in codes(m, Profil(traitements={"regime"}))                       # sans risque d'hypo : pas concerné


def test_grossesse_hors_perimetre():
    m = [mk(i, i, 7, 150, "a_jeun") for i in range(1, 9)] + [mk(20 + i, i, 21, 200, "apres_repas") for i in range(1, 6)]
    o = codes(m, Profil(grossesse=True))
    assert "grossesse" in o and "a_jeun_haut" not in o and "apres_repas_haut" not in o
    assert "a_jeun_haut" in codes(m, Profil())


def test_frequence_type1():
    m = [mk(i, i, 7, 110, "a_jeun") for i in range(1, 10)]
    assert "frequence_type1" in codes(m, Profil(type_diabete="type1"))
    assert "frequence_type1" not in codes(m, Profil(type_diabete="type2"))


# --- Textes fixes
def test_messages_fixes():
    assert "15 à 20 g" in MESSAGES["hypo"]["texte"] and "15 minutes" in MESSAGES["hypo"]["texte"]
    for nom, m in MESSAGES.items():
        assert m["motif"] and m["valide_par"], nom                                           # chaque texte a un motif et un relecteur à remplir
        assert not re.search(r"augmentez|diminuez|injectez|\bunités? d'insuline|\bUI\b", m["texte"], re.I), nom   # jamais de dose
    assert "glucagon" not in " ".join(m["texte"].lower() for m in MESSAGES.values())          # contre-indiqué sous sulfamide, hors périmètre
    a = alertes_pour(50, ["aide_tierce"], {"sulfamides"})
    assert "très basse" in a[0] and any("plusieurs heures" in x for x in a) and any("besoin d'aide" in x for x in a)
    assert alertes_pour(260, [], {"insuline"})[0].startswith("Votre glycémie dépasse 2,50 g/L")
    assert alertes_pour(260, [], {"regime"}) == []                                            # seuil cétose : seulement sous insuline
    assert "malade" in alertes_pour(110, ["malade"])[0]


def test_api_alertes_selon_le_profil_et_lo_hi():
    c, db = client(lire=lambda i, m: Lecture(lisible=True, hors_plage="HI", unite="mg/dL", confiance="haute"))
    pid = c.post("/patients").json()["id"]
    c.put(f"/profil/{pid}", json={"traitements": ["sulfamides"], "unite": "g/L"})
    r = c.post("/mesures", json={"patient_id": pid, "valeur": 0.5, "unite": "g/L", "moment": "a_jeun"}).json()
    assert len(r["alertes"]) == 2 and "plusieurs heures" in r["alertes"][1]
    photo = {"photo": ("l.jpg", b"x", "image/jpeg")}
    lecture = c.post("/lire-photo", files=photo, data={"unite_profil": "mg/dL"}).json()
    assert lecture["a_confirmer"] is True and "HI" in lecture["alertes"][0]                     # message fixe avant toute saisie
    r = c.post("/mesures", json={"patient_id": pid, "borne": "HI", "moment": "apres_repas"}).json()   # HI enregistré, pas perdu
    assert r["ok"] and r["mg"] == 600 and "très élevée" in r["alertes"][0]
    r = c.post("/mesures", json={"patient_id": pid, "borne": "LO", "moment": "nuit"}).json()
    assert r["ok"] and r["mg"] == 20 and "très basse" in r["alertes"][0]


def test_api_profil_medicaments_suivi_et_rapport():
    c, db = client()
    pid = c.post("/patients").json()["id"]
    assert c.put(f"/profil/{pid}", json={"objectif": "allege", "type_diabete": "type1"}).json()["ok"]
    p = base.profil_de(db, pid)
    assert p.objectif == "allege" and p.type_diabete == "type1" and p.cible_a_jeun == (80, 150)
    assert c.put(f"/profil/{pid}", json={"objectif": "magique"}).status_code == 422
    cl = c.post("/medicaments/classer", json={"noms": ["Novonorm", "Mystère"]}).json()
    assert cl["traitements"] == ["sulfamides"] and cl["inconnus"] == ["Mystère"] and cl["reconnus"][0][0] == "Novonorm"
    assert c.put(f"/suivi/{pid}", json={"element": "hba1c", "date": "2026-06-01"}).json()["ok"]
    assert c.put(f"/suivi/{pid}", json={"element": "pieds", "date": "2027-01-01"}).status_code == 422     # date future
    assert c.put(f"/suivi/{pid}", json={"element": "inconnu", "date": "2026-06-01"}).status_code == 422
    etat = {e["code"]: e for e in c.get(f"/suivi/{pid}").json()}
    assert etat["hba1c"]["statut"] == "a_prevoir" and etat["pieds"]["statut"] == "a_renseigner" and "auto_immun" in etat
    for i in range(1, 9):
        base.ajouter_mesure(db, pid, NOW - timedelta(days=i, hours=-1), 60 if i == 1 else 140, "a_jeun",
                            ["sans_signe"] if i == 1 else [])
    page = c.get(f"/rapport/{pid}").text
    assert "Objectif utilisé" in page and "mmol/L" in page and "allégé" in page
    assert "Pistes d'interrogatoire" in page and "Suivi médical" in page and "À prévoir" in page and "▼" in page
    assert "hypoglycémie non ressentie" in page


# --- Suivi annuel (bilan annuel ; HbA1c tous les 3-4 mois)
def test_suivi_rythmes():
    auj = date(2026, 12, 1)
    dates = {"hba1c": date(2026, 9, 1), "fond_oeil": date(2025, 10, 1), "pieds": date(2026, 6, 1)}
    e = {x["code"]: x["statut"] for x in etat_suivi(dates, "type2", auj)}
    assert e["hba1c"] == "a_jour" and e["fond_oeil"] == "a_prevoir" and e["pieds"] == "a_jour" and e["rein"] == "a_renseigner"
    assert "auto_immun" not in e and "auto_immun" in {x["code"] for x in etat_suivi({}, "type1", auj)}
    assert etat_suivi(dates, "type2", auj)[0]["statut"] == "a_prevoir"                          # à prévoir en premier


# --- Bases créées avant la v2 : migration sans perte
def test_migration_ancienne_base(tmp_path):
    chemin = str(tmp_path / "ancienne.db")
    c = sqlite3.connect(chemin)
    c.executescript("""CREATE TABLE patient (id INTEGER PRIMARY KEY, prenom TEXT, unite TEXT DEFAULT 'g/L',
      traitements TEXT DEFAULT '[]', cible_min INTEGER DEFAULT 80, cible_max INTEGER DEFAULT 130, apres_repas_max INTEGER DEFAULT 180);
      INSERT INTO patient(prenom, unite, traitements) VALUES ('Ancien', 'mg/dL', '["insuline"]');""")
    c.commit(); c.close()
    db = base.connexion(chemin)
    p = base.profil_de(db, 1)
    assert p.traitements == {"insuline"} and p.unite == "mg/dL" and p.objectif == "standard" and p.grossesse is False

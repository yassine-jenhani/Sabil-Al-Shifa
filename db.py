"""SQLite : un seul fichier. Les photos ne sont JAMAIS conservées, seulement la valeur confirmée."""
import json
import os
import sqlite3
from datetime import datetime

from datetime import date

from profil import OBJECTIFS, Profil

CHEMIN = os.environ.get("DAFTARI_DB", "daftari.db")


def connexion(chemin=None):
    db = sqlite3.connect(chemin or CHEMIN, check_same_thread=False)
    db.row_factory = sqlite3.Row
    db.executescript("""
    CREATE TABLE IF NOT EXISTS patient (
      id INTEGER PRIMARY KEY, prenom TEXT, unite TEXT DEFAULT 'g/L', traitements TEXT DEFAULT '[]',
      cible_min INTEGER DEFAULT 80, cible_max INTEGER DEFAULT 130, apres_repas_max INTEGER DEFAULT 180);
    CREATE TABLE IF NOT EXISTS mesure (
      id INTEGER PRIMARY KEY, patient_id INTEGER REFERENCES patient(id), date TEXT NOT NULL, source_heure TEXT,
      mg INTEGER NOT NULL, moment TEXT NOT NULL, corrige INTEGER DEFAULT 0, symptomes INTEGER DEFAULT 0);
    CREATE TABLE IF NOT EXISTS contexte (mesure_id INTEGER REFERENCES mesure(id), code TEXT);
    CREATE TABLE IF NOT EXISTS suivi (
      patient_id INTEGER REFERENCES patient(id), element TEXT, date TEXT, PRIMARY KEY (patient_id, element));
    CREATE TABLE IF NOT EXISTS plan (patient_id INTEGER PRIMARY KEY REFERENCES patient(id), json TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS prise (
      patient_id INTEGER REFERENCES patient(id), cle TEXT, statut TEXT, par TEXT, quand TEXT, PRIMARY KEY (patient_id, cle));
    CREATE TABLE IF NOT EXISTS aidant (
      id INTEGER PRIMARY KEY, patient_id INTEGER REFERENCES patient(id), nom TEXT, empreinte TEXT UNIQUE, cree TEXT,
      actif INTEGER DEFAULT 1);
    CREATE TABLE IF NOT EXISTS abonnement (
      id INTEGER PRIMARY KEY, patient_id INTEGER REFERENCES patient(id), role TEXT, aidant_id INTEGER, endpoint TEXT UNIQUE,
      json TEXT, cree TEXT);
    CREATE TABLE IF NOT EXISTS envoi (
      patient_id INTEGER, role TEXT, cle TEXT, quand TEXT, PRIMARY KEY (patient_id, role, cle));
    CREATE TABLE IF NOT EXISTS compte_patient (
      patient_id INTEGER PRIMARY KEY REFERENCES patient(id), telephone TEXT UNIQUE, pin TEXT, cree TEXT);
    CREATE TABLE IF NOT EXISTS medecin (
      id INTEGER PRIMARY KEY, nom TEXT, email TEXT UNIQUE, mdp TEXT, specialite TEXT, cree TEXT);
    CREATE TABLE IF NOT EXISTS lien_medecin (
      medecin_id INTEGER REFERENCES medecin(id), patient_id INTEGER REFERENCES patient(id), code_id INTEGER, cree TEXT,
      PRIMARY KEY (medecin_id, patient_id));
    CREATE TABLE IF NOT EXISTS session (empreinte TEXT PRIMARY KEY, role TEXT, ref_id INTEGER, expire TEXT);
    CREATE TABLE IF NOT EXISTS question_patient (
      id INTEGER PRIMARY KEY, patient_id INTEGER REFERENCES patient(id), quand TEXT, texte TEXT, original TEXT, origine TEXT);
    CREATE TABLE IF NOT EXISTS reponse_controle (
      patient_id INTEGER REFERENCES patient(id), controle TEXT, code TEXT, reponse TEXT, PRIMARY KEY (patient_id, controle, code));
    """)
    # Bases créées avant la v2 : on ajoute les colonnes manquantes (sans rien perdre).
    existantes = {r["name"] for r in db.execute("PRAGMA table_info(patient)")}
    for col, definition in (("objectif", "TEXT DEFAULT 'standard'"), ("type_diabete", "TEXT"), ("grossesse", "INTEGER DEFAULT 0"),
                            ("annee_naissance", "INTEGER"), ("vit_seul", "INTEGER DEFAULT 0"), ("affichage", "TEXT DEFAULT 'auto'")):
        if col not in existantes:
            db.execute(f"ALTER TABLE patient ADD COLUMN {col} {definition}")   # col vient de la liste ci-dessus
    cols_aidant = {r["name"] for r in db.execute("PRAGMA table_info(aidant)")}
    if "role" not in cols_aidant:                                        # v9 : codes « médecin » (expirent)
        db.execute("ALTER TABLE aidant ADD COLUMN role TEXT DEFAULT 'aidant'")
        db.execute("ALTER TABLE aidant ADD COLUMN expire TEXT")
    if "repas" not in {r["name"] for r in db.execute("PRAGMA table_info(mesure)")}:
        db.execute("ALTER TABLE mesure ADD COLUMN repas TEXT")             # v4 : déjeuner / dîner pour le cycle de contrôle
    db.commit()
    return db


def creer_patient(db, prenom="Patient fictif", unite=None, traitements=()):
    cur = db.execute("INSERT INTO patient(prenom, unite, traitements) VALUES (?,?,?)",
                     (prenom, unite, json.dumps(sorted(traitements))))
    db.commit()
    return cur.lastrowid


def profil_de(db, patient_id):
    p = db.execute("SELECT * FROM patient WHERE id=?", (patient_id,)).fetchone()
    if p is None:
        return None
    return Profil(unite=p["unite"], traitements=set(json.loads(p["traitements"])),
                  cible_a_jeun=(p["cible_min"], p["cible_max"]), cible_apres_repas_max=p["apres_repas_max"],
                  objectif=p["objectif"] or "standard", type_diabete=p["type_diabete"], grossesse=bool(p["grossesse"]),
                  annee_naissance=p["annee_naissance"], vit_seul=bool(p["vit_seul"]), affichage=p["affichage"] or "auto")


def mettre_a_jour_profil(db, patient_id, unite=None, traitements=None, cible_min=None, cible_max=None,
                         apres_repas_max=None, objectif=None, type_diabete=None, grossesse=None,
                         annee_naissance=None, vit_seul=None, affichage=None):
    """objectif = « strict », « standard », « allege » ou « limite » : applique les bornes de l'objectif choisi par le médecin, sauf bornes explicites."""
    champs = {"unite": unite, "cible_min": cible_min, "cible_max": cible_max, "apres_repas_max": apres_repas_max,
              "type_diabete": type_diabete}
    if objectif is not None:
        if objectif not in OBJECTIFS:
            raise ValueError(f"objectif inconnu : {objectif}")
        pre = OBJECTIFS[objectif]
        champs["objectif"] = objectif
        champs["cible_min"] = cible_min if cible_min is not None else pre["cible"][0]
        champs["cible_max"] = cible_max if cible_max is not None else pre["cible"][1]
        champs["apres_repas_max"] = apres_repas_max if apres_repas_max is not None else pre["apres"]
    if grossesse is not None:
        champs["grossesse"] = int(grossesse)
    if vit_seul is not None:
        champs["vit_seul"] = int(vit_seul)
    champs["annee_naissance"], champs["affichage"] = annee_naissance, affichage
    if traitements is not None:
        champs["traitements"] = json.dumps(sorted(traitements))
    for k, v in champs.items():
        if v is not None:
            db.execute(f"UPDATE patient SET {k}=? WHERE id=?", (v, patient_id))   # k vient de la liste ci-dessus, pas de l'utilisateur
    db.commit()


def noter_suivi(db, patient_id, element, jour: date):
    db.execute("INSERT INTO suivi(patient_id, element, date) VALUES (?,?,?) "
               "ON CONFLICT(patient_id, element) DO UPDATE SET date=excluded.date", (patient_id, element, jour.isoformat()))
    db.commit()


def suivi_de(db, patient_id):
    return {r["element"]: date.fromisoformat(r["date"])
            for r in db.execute("SELECT element, date FROM suivi WHERE patient_id=?", (patient_id,))}


def ajouter_mesure(db, patient_id, date, mg, moment, contexte=(), corrige=False, symptomes=False, source_heure="telephone",
                   repas=None):
    cur = db.execute("INSERT INTO mesure(patient_id,date,source_heure,mg,moment,corrige,symptomes,repas) VALUES (?,?,?,?,?,?,?,?)",
                     (patient_id, date.isoformat(timespec="minutes"), source_heure, mg, moment, int(corrige), int(symptomes), repas))
    for code in contexte:
        db.execute("INSERT INTO contexte(mesure_id, code) VALUES (?,?)", (cur.lastrowid, code))
    db.commit()
    return cur.lastrowid


def mesures_de(db, patient_id):
    """Liste de dicts au format attendu par regles.py, clinique.py et carnet_repond.py."""
    out = []
    for r in db.execute("SELECT * FROM mesure WHERE patient_id=? ORDER BY date", (patient_id,)):
        ctx = {c["code"] for c in db.execute("SELECT code FROM contexte WHERE mesure_id=?", (r["id"],))}
        out.append({"id": f"m{r['id']}", "date": datetime.fromisoformat(r["date"]), "mg": r["mg"], "moment": r["moment"],
                    "contexte": ctx, "corrige": bool(r["corrige"]), "symptomes": bool(r["symptomes"]), "repas": r["repas"],
                    "source_heure": r["source_heure"]})
    return out


def prenom_de(db, patient_id):
    r = db.execute("SELECT prenom FROM patient WHERE id=?", (patient_id,)).fetchone()
    return r["prenom"] if r else None


# --- v4 : plan du médecin, prises déclarées, aidants, réponses d'avant contrôle ---
def enregistrer_plan(db, patient_id, plan):
    db.execute("INSERT INTO plan(patient_id, json) VALUES (?,?) ON CONFLICT(patient_id) DO UPDATE SET json=excluded.json",
               (patient_id, json.dumps(plan.en_dict(), ensure_ascii=False)))
    db.commit()


def plan_de(db, patient_id):
    from plan import Plan
    r = db.execute("SELECT json FROM plan WHERE patient_id=?", (patient_id,)).fetchone()
    return Plan.depuis_dict(json.loads(r["json"])) if r else None


def noter_prise(db, patient_id, cle, statut, par, quand):
    db.execute("INSERT INTO prise(patient_id, cle, statut, par, quand) VALUES (?,?,?,?,?) "
               "ON CONFLICT(patient_id, cle) DO UPDATE SET statut=excluded.statut, par=excluded.par, quand=excluded.quand",
               (patient_id, cle, statut, par, quand.isoformat(timespec="minutes")))
    db.commit()


def prises_de(db, patient_id):
    return {r["cle"]: r["statut"] for r in db.execute("SELECT cle, statut FROM prise WHERE patient_id=?", (patient_id,))}


def ajouter_aidant(db, patient_id, nom, empreinte, quand, role="aidant", expire=None):
    cur = db.execute("INSERT INTO aidant(patient_id, nom, empreinte, cree, role, expire) VALUES (?,?,?,?,?,?)",
                     (patient_id, nom, empreinte, quand.isoformat(timespec="minutes"), role,
                      expire.isoformat(timespec="minutes") if expire else None))
    db.commit()
    return cur.lastrowid


def aidant_par_empreinte(db, empreinte, role="aidant", maintenant=None):
    r = db.execute("SELECT * FROM aidant WHERE empreinte=? AND actif=1 AND COALESCE(role,'aidant')=?", (empreinte, role)).fetchone()
    if r is not None and r["expire"] and maintenant and maintenant.isoformat(timespec="minutes") > r["expire"]:
        return None
    return r


def aidants_de(db, patient_id):
    return [{"id": r["id"], "nom": r["nom"], "cree": r["cree"], "actif": bool(r["actif"]), "role": r["role"] or "aidant",
             "expire": r["expire"]}
            for r in db.execute("SELECT * FROM aidant WHERE patient_id=?", (patient_id,))]


def revoquer_aidant(db, patient_id, aidant_id):
    cur = db.execute("UPDATE aidant SET actif=0 WHERE id=? AND patient_id=?", (aidant_id, patient_id))
    db.commit()
    return cur.rowcount == 1


def noter_reponses(db, patient_id, controle, reponses):
    for code, rep in reponses.items():
        db.execute("INSERT INTO reponse_controle(patient_id, controle, code, reponse) VALUES (?,?,?,?) "
                   "ON CONFLICT(patient_id, controle, code) DO UPDATE SET reponse=excluded.reponse",
                   (patient_id, controle.isoformat(), code, rep))
    db.commit()


def ajouter_question(db, patient_id, texte, original, origine, quand):
    cur = db.execute("INSERT INTO question_patient(patient_id, quand, texte, original, origine) VALUES (?,?,?,?,?)",
                     (patient_id, quand.isoformat(timespec="minutes"), texte, original, origine))
    db.commit()
    return cur.lastrowid


def questions_de(db, patient_id, depuis=None):
    lignes = db.execute("SELECT * FROM question_patient WHERE patient_id=? ORDER BY quand", (patient_id,)).fetchall()
    return [{"id": r["id"], "quand": r["quand"], "texte": r["texte"], "original": r["original"], "origine": r["origine"]}
            for r in lignes if depuis is None or r["quand"][:10] >= depuis.isoformat()]


def reponses_de(db, patient_id, controle):
    if controle is None:
        return {}
    return {r["code"]: r["reponse"] for r in db.execute(
        "SELECT code, reponse FROM reponse_controle WHERE patient_id=? AND controle=?", (patient_id, controle.isoformat()))}


# --- v9 : notifications du téléphone ---
def ajouter_abonnement(db, patient_id, role, aidant_id, abonnement: dict, quand):
    db.execute("INSERT INTO abonnement(patient_id, role, aidant_id, endpoint, json, cree) VALUES (?,?,?,?,?,?) "
               "ON CONFLICT(endpoint) DO UPDATE SET patient_id=excluded.patient_id, role=excluded.role, "
               "aidant_id=excluded.aidant_id, json=excluded.json",
               (patient_id, role, aidant_id, abonnement["endpoint"], json.dumps(abonnement), quand.isoformat(timespec="minutes")))
    db.commit()


def abonnements_de(db, patient_id, role):
    return db.execute("SELECT a.* FROM abonnement a LEFT JOIN aidant x ON a.aidant_id = x.id WHERE a.patient_id=? AND a.role=? "
                      "AND (a.aidant_id IS NULL OR x.actif=1)", (patient_id, role)).fetchall()


def patients_abonnes(db):
    return [r["patient_id"] for r in db.execute("SELECT DISTINCT patient_id FROM abonnement")]


def supprimer_abonnement(db, abonnement_id):
    db.execute("DELETE FROM abonnement WHERE id=?", (abonnement_id,))
    db.commit()


def deja_envoye(db, patient_id, role, cle):
    return db.execute("SELECT 1 FROM envoi WHERE patient_id=? AND role=? AND cle=?", (patient_id, role, cle)).fetchone() is not None


def noter_envoi(db, patient_id, role, cle, quand):
    db.execute("INSERT OR IGNORE INTO envoi(patient_id, role, cle, quand) VALUES (?,?,?,?)",
               (patient_id, role, cle, quand.isoformat(timespec="minutes")))
    db.commit()


# --- v10 : comptes, sessions, médecins ---
def creer_compte_patient(db, patient_id, telephone, pin_hache, quand):
    db.execute("INSERT INTO compte_patient(patient_id, telephone, pin, cree) VALUES (?,?,?,?)",
               (patient_id, telephone, pin_hache, quand.isoformat(timespec="minutes")))
    db.commit()


def compte_par_telephone(db, telephone):
    return db.execute("SELECT * FROM compte_patient WHERE telephone=?", (telephone,)).fetchone()


def creer_medecin(db, nom, email, mdp_hache, specialite, quand):
    cur = db.execute("INSERT INTO medecin(nom, email, mdp, specialite, cree) VALUES (?,?,?,?,?)",
                     (nom, email, mdp_hache, specialite, quand.isoformat(timespec="minutes")))
    db.commit()
    return cur.lastrowid


def medecin_par_email(db, email):
    return db.execute("SELECT * FROM medecin WHERE email=?", (email,)).fetchone()


def medecin_par_id(db, mid):
    return db.execute("SELECT * FROM medecin WHERE id=?", (mid,)).fetchone()


def lier_medecin(db, medecin_id, patient_id, code_id, quand):
    db.execute("INSERT INTO lien_medecin(medecin_id, patient_id, code_id, cree) VALUES (?,?,?,?) "
               "ON CONFLICT(medecin_id, patient_id) DO UPDATE SET code_id=excluded.code_id",
               (medecin_id, patient_id, code_id, quand.isoformat(timespec="minutes")))
    db.commit()


def patients_du_medecin(db, medecin_id, maintenant):
    """Seulement les liens dont le code est encore actif et non expiré (le patient garde la main)."""
    m = maintenant.isoformat(timespec="minutes")
    return [r["patient_id"] for r in db.execute(
        "SELECT l.patient_id FROM lien_medecin l JOIN aidant a ON a.id = l.code_id "
        "WHERE l.medecin_id=? AND a.actif=1 AND (a.expire IS NULL OR a.expire >= ?) ORDER BY l.cree", (medecin_id, m))]


def ouvrir_session(db, empreinte, role, ref_id, expire):
    db.execute("INSERT INTO session(empreinte, role, ref_id, expire) VALUES (?,?,?,?)",
               (empreinte, role, ref_id, expire.isoformat(timespec="minutes")))
    db.commit()


def session_de(db, empreinte, maintenant):
    r = db.execute("SELECT * FROM session WHERE empreinte=?", (empreinte,)).fetchone()
    if r is None or r["expire"] < maintenant.isoformat(timespec="minutes"):
        return None
    return {"role": r["role"], "ref_id": r["ref_id"]}


def fermer_session(db, empreinte):
    db.execute("DELETE FROM session WHERE empreinte=?", (empreinte,))
    db.commit()

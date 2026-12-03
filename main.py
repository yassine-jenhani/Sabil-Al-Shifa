"""API Shifa AI. Lancer : uvicorn main:app --host 0.0.0.0 --port 8000
L'IA ne sert qu'à lire la photo et comprendre une question ; tout le reste est du Python déterministe et des textes fixes."""
import asyncio
import html
import json
import logging
from pathlib import Path
from datetime import date as date_type, datetime
from typing import Literal, Optional

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from contextlib import asynccontextmanager
import os
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import db as base
import lecture as lect
from carnet_repond import Question, comprendre, repondre
from clinique import RAPPELS, lire_carnet
from horodatage import choisir_horodatage, interpreter_date_lecteur
from medicaments import profil_depuis_noms
from messages_fixes import alertes_lecteur, alertes_pour
from profil import OBJECTIFS
from regles import carnet, faits_periode, unite_a_utiliser, vers_mg_dl
from suivi import ELEMENTS, etat_suivi
from synthese import rediger_synthese
import fiches as fiches_mod
import ia_papier
import ia_voix
import notifications
from datetime import timedelta
from aidant import alertes_aidant, empreinte, nouveau_code
from controle import (CODES_QUESTIONS, QUESTIONS, TEXTE_QUESTIONNAIRE, evolution, grille_cycle, malaises_entre_controles,
                      observance, reponses_lisibles)
from encouragements import MESSAGES as ENCOURAGEMENTS, VALIDE_PAR as ENC_VALIDE_PAR, choisir as choisir_encouragement
from pages import PAGE_ACCUEIL, PAGE_AIDANT, PAGE_MEDECIN, PAGE_TABLEAU_MEDECIN, POLICES, page_auth, page_patient
import auth
import re
from fastapi import Request
from fastapi.responses import RedirectResponse
from plan import (CYCLE, LIBELLES, TEXTE_PLAN, TEXTE_RAMADAN, Plan, Prise, colonne_de, lire_cle_prise, rappels_du_jour,
                  verifier)

MOMENTS = ("a_jeun", "avant_repas", "apres_repas", "coucher", "nuit", "autre")
Moment = Literal["a_jeun", "avant_repas", "apres_repas", "coucher", "nuit", "autre"]
Contexte = Literal["repas_copieux", "repas_saute", "activite", "malade", "stress", "oubli",
                   "tremblements_sueurs", "question_medecin", "jeune",
                   "alcool", "doute_dose",            # facteurs d'hypoglycémie courants (boutons « Plus… »)
                   "sans_signe", "aide_tierce"]       # questions posées seulement après une valeur basse
TAILLE_MAX = 8 * 1024 * 1024   # 8 Mo


class MesureIn(BaseModel):
    patient_id: int
    valeur: Optional[float] = None         # absent si le lecteur affiche LO ou HI (voir « borne »)
    borne: Optional[Literal["LO", "HI"]] = None   # LO : sous la limite du lecteur ; HI : au-dessus
    unite: Optional[str] = None
    moment: Moment
    contexte: list[Contexte] = []
    corrigee: bool = False                 # le patient a-t-il modifié la lecture de l'IA ?
    heure: Optional[datetime] = None       # heure confirmée par le patient (sinon : maintenant)
    source_heure: Literal["telephone", "lecteur"] = "telephone"
    repas: Optional[Literal["petit_dejeuner", "dejeuner", "diner"]] = None   # pour le tableau du contrôle


class ProfilIn(BaseModel):
    unite: Optional[Literal["g/L", "mg/dL", "mmol/L"]] = None
    traitements: Optional[list[Literal["insuline", "sulfamides", "autres_comprimes", "regime"]]] = None
    cible_min: Optional[int] = Field(None, ge=40, le=200)
    cible_max: Optional[int] = Field(None, ge=60, le=300)
    apres_repas_max: Optional[int] = Field(None, ge=100, le=400)
    objectif: Optional[Literal["strict", "standard", "allege", "limite"]] = None   # choisi par le médecin
    type_diabete: Optional[Literal["type1", "type2"]] = None
    grossesse: Optional[bool] = None
    annee_naissance: Optional[int] = Field(None, ge=1900, le=2026)
    vit_seul: Optional[bool] = None
    affichage: Optional[Literal["auto", "grand", "standard"]] = None


class MedicamentsIn(BaseModel):
    noms: list[str] = Field(max_length=20)


class SuiviIn(BaseModel):
    element: Literal[tuple(ELEMENTS)]      # hba1c, fond_oeil, rein, lipides, ecg, pieds, auto_immun
    date: date_type


class PriseIn(BaseModel):
    code: str = Field(pattern=r"^[a-z0-9_]{1,30}$")
    medicament: str = Field(min_length=1, max_length=60)
    heures: list[str] = Field(min_length=1, max_length=6)
    consigne: str = Field("", max_length=200)          # recopiée de l'ordonnance, jamais calculée
    verifie_par_medecin: bool = False


class PlanIn(BaseModel):
    prises: list[PriseIn] = Field(default=[], max_length=12)
    controles: list[date_type] = Field(default=[], max_length=20)
    reveil: str = "07:00"
    dejeuner: str = "13:00"
    diner: str = "20:00"
    jours_cycle: int = Field(3, ge=1, le=7)
    rythme_mesures: Literal["cycle_controle", "quotidien"] = "cycle_controle"
    ramadan: Literal["autorise_par_medecin", "deconseille_par_medecin", "non_discute"] = "non_discute"
    delai_aidant_min: int = Field(60, ge=15, le=240)


class PriseStatutIn(BaseModel):
    cle: str = Field(max_length=80)
    statut: Literal["pris", "pas_encore"]
    par: Literal["patient", "aidant"] = "patient"


class AidantIn(BaseModel):
    nom: str = Field(min_length=1, max_length=40)


class CodeAidantIn(BaseModel):
    code: str = Field(min_length=6, max_length=20)


class PriseAidantIn(CodeAidantIn):
    cle: str = Field(max_length=80)
    statut: Literal["pris", "pas_encore"]


class ReponsesIn(BaseModel):
    reponses: dict[Literal[CODES_QUESTIONS], Literal["oui", "non", "ne_sait_pas"]]


class LigneFeuilleIn(BaseModel):
    jour: date_type
    colonne: Literal["a_jeun", "avant_dejeuner", "apres_dejeuner", "avant_diner", "apres_diner"]
    g_l: float = Field(gt=0, lt=10)
    corrigee: bool = False


class FeuilleIn(BaseModel):
    lignes: list[LigneFeuilleIn] = Field(min_length=1, max_length=60)


class QuestionPatientIn(BaseModel):
    texte: str = Field(min_length=2, max_length=300)
    original: Optional[str] = Field(None, max_length=600)     # transcription en tunisien, si la question vient de la voix
    origine: Literal["voix", "ecrit"] = "ecrit"


class AbonnementIn(BaseModel):
    abonnement: dict


class AbonnementAidantIn(CodeAidantIn):
    abonnement: dict


class InscriptionIn(BaseModel):
    prenom: str = Field(min_length=1, max_length=40)
    annee_naissance: Optional[int] = Field(None, ge=1900, le=2026)
    telephone: str = Field(max_length=20)
    pin: str = Field(max_length=6)
    pin2: str = Field(max_length=6)


class ConnexionIn(BaseModel):
    telephone: str = Field(max_length=20)
    pin: str = Field(max_length=6)


class InscriptionMedecinIn(BaseModel):
    nom: str = Field(min_length=2, max_length=60)
    specialite: str = Field("", max_length=60)
    email: str = Field(max_length=120)
    mot_de_passe: str = Field(max_length=200)


class ConnexionMedecinIn(BaseModel):
    email: str = Field(max_length=120)
    mot_de_passe: str = Field(max_length=200)


class QuestionIn(BaseModel):
    texte: str = Field(min_length=2, max_length=300)


def modele_question(texte: str) -> Question:
    """Appel du modèle pour comprendre la question (schéma imposé). À adapter à la doc Gemini du jour."""
    from google.genai import types
    rep = lect.client().models.generate_content(
        model=lect.MODELE,
        contents=f"Question d'un médecin sur un carnet de glycémie : {texte}",
        config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=Question))
    return Question.model_validate_json(rep.text)


def creer_app(db, lire=lect.lire_photo, modele=modele_question, maintenant=datetime.now, modele_texte=None,
              lire_feuille=ia_papier.lire_feuille_modele, lire_ordonnance=ia_papier.lire_ordonnance_modele,
              ecouter=ia_voix.ecouter_modele, choisir_fiche=fiches_mod.choisir_modele,
              envoyer_notif=None, planifier=True, exiger_relecture=None, demo=None):
    if demo is None:                                   # démo : liens directs ouverts ; SHIFA_DEMO=0 : tout passe par la connexion
        demo = os.environ.get("SHIFA_DEMO", "1") == "1"
    if exiger_relecture is None:                       # par défaut : une fiche n'est montrée qu'une fois relue
        exiger_relecture = os.environ.get("SHIFA_EXIGER_RELECTURE", "1") == "1"
    verrou = asyncio.Lock()
    cles = {}

    def cles_vapid():
        if not cles:
            cles["prive"], cles["public"] = notifications.cles_vapid(Path(os.environ.get("SHIFA_DOSSIER_CLES", ".")))
        return cles["prive"], cles["public"]

    def envoyer(abonnement, charge):
        f = envoyer_notif or notifications.envoyeur_webpush(cles_vapid()[0])
        return f(abonnement, charge)

    async def boucle_notifications():
        while True:
            await asyncio.sleep(60)
            try:
                async with verrou:
                    await asyncio.to_thread(notifications.tour, db, maintenant(), envoyer)
            except Exception:
                logging.getLogger("daftari").exception("Tour de notifications échoué")

    @asynccontextmanager
    async def cycle_de_vie(_app):
        tache = asyncio.create_task(boucle_notifications()) if planifier else None
        yield
        if tache:
            tache.cancel()

    app = FastAPI(title="Shifa AI API", lifespan=cycle_de_vie)
    app.state.tour = lambda pid=None: notifications.tour(db, maintenant(), envoyer, pid)
    app.mount("/static", StaticFiles(directory=str(Path(__file__).parent / "static")), name="static")   # polices (OFL)
    @app.middleware("http")
    async def une_requete_a_la_fois(request, call_next):
        # Une seule connexion SQLite partagée : sans ce verrou, des requêtes simultanées (la page charge la semaine
        # en parallèle) la font échouer. Suffisant pour une démo ; une vraie version aurait une connexion par requête.
        if request.url.path.startswith("/static"):
            return await call_next(request)
        async with verrou:
            if not demo:
                refus = controle_acces(request)
                if refus is not None:
                    return refus
            return await call_next(request)

    CHEMINS_PATIENT = re.compile(r"^/(app|aujourdhui|plan|profil|carnet|resume|question|synthese|rapport|controle|prises|aidants|"
                                 r"medecins|pre-controle|papier/feuille|papier/ordonnance|voix|questions-patient|fiches/question|"
                                 r"push/abonner|push/essai|suivi)/(\d+)")
    LECTURE_MEDECIN = {"rapport", "controle", "carnet", "resume", "question", "synthese"}

    def session_de(request):
        jeton = request.cookies.get(auth.COOKIE)
        return base.session_de(db, auth.empreinte_jeton(jeton), maintenant()) if jeton else None

    def controle_acces(request):
        chemin = request.url.path
        if chemin == "/patients" and request.method == "POST":
            return JSONResponse({"detail": "Créez un compte sur /inscription"}, status_code=403)
        m = CHEMINS_PATIENT.match(chemin)
        if not m:
            return None
        pid, sess = int(m.group(2)), session_de(request)
        if sess and sess["role"] == "patient" and sess["ref_id"] == pid:
            return None
        if sess and sess["role"] == "medecin" and m.group(1) in LECTURE_MEDECIN and pid in base.patients_du_medecin(db, sess["ref_id"], maintenant()):
            return None
        if m.group(1) == "app":
            return RedirectResponse("/connexion", status_code=303)
        return JSONResponse({"detail": "Connexion requise"}, status_code=401)

    def patient_ou_404(pid):
        profil = base.profil_de(db, pid)
        if profil is None:
            raise HTTPException(404, "Patient inconnu")
        return profil

    @app.get("/sante")
    def sante():
        return {"ok": True}

    @app.post("/patients")
    def nouveau_patient(prenom: str = "Patient fictif"):
        return {"id": base.creer_patient(db, prenom)}

    @app.put("/profil/{pid}")
    def maj_profil(pid: int, p: ProfilIn):
        patient_ou_404(pid)
        base.mettre_a_jour_profil(db, pid, p.unite, p.traitements, p.cible_min, p.cible_max, p.apres_repas_max,
                                  p.objectif, p.type_diabete, p.grossesse, p.annee_naissance, p.vit_seul, p.affichage)
        return {"ok": True}

    @app.get("/profil/{pid}")
    def le_profil(pid: int):
        p = patient_ou_404(pid)
        return {"prenom": base.prenom_de(db, pid), "annee_naissance": p.annee_naissance, "vit_seul": p.vit_seul,
                "affichage": p.affichage, "type_diabete": p.type_diabete, "traitements": sorted(p.traitements),
                "personnalisation": p.personnalisation(maintenant().year, sum(a["actif"] for a in base.aidants_de(db, pid)))}

    @app.post("/medicaments/classer")
    def classer_medicaments(m: MedicamentsIn):
        """Noms lus sur les boîtes -> classes -> traitements du profil. À faire CONFIRMER par le patient avant d'enregistrer."""
        traitements, reconnus, inconnus = profil_depuis_noms(m.noms)
        return {"traitements": sorted(traitements), "reconnus": reconnus, "inconnus": inconnus,
                "avertissement": "Nom inconnu = à vérifier avec votre pharmacien. Rien n'est deviné."}

    @app.put("/suivi/{pid}")
    def noter_suivi(pid: int, s: SuiviIn):
        patient_ou_404(pid)
        if s.date > maintenant().date():
            raise HTTPException(422, "Date dans le futur")
        base.noter_suivi(db, pid, s.element, s.date)
        return {"ok": True}

    @app.get("/suivi/{pid}")
    def le_suivi(pid: int):
        profil = patient_ou_404(pid)
        return etat_suivi(base.suivi_de(db, pid), profil.type_diabete, maintenant().date())

    @app.post("/lire-photo")
    async def lire_photo(photo: UploadFile = File(...), unite_profil: Optional[str] = Form(None)):
        octets = await photo.read()
        if len(octets) > TAILLE_MAX:
            raise HTTPException(413, "Photo trop lourde")
        lecture = lire(octets, photo.content_type or "image/jpeg")                  # IA (vision)
        unite, a_confirmer = unite_a_utiliser(lecture.unite, unite_profil)           # règle
        now = maintenant()
        candidats = interpreter_date_lecteur(lecture.date_heure_brute, now)          # règle (dates ambiguës)
        if len(candidats) == 1:
            dt, source, doute, props = choisir_horodatage(candidats[0], now)
        elif len(candidats) == 2:
            dt, source, doute, props = now, "telephone", True, [now] + candidats
        else:
            dt, source, doute, props = now, "telephone", False, []
        return {**lecture.model_dump(), "unite": unite, "alertes": alertes_lecteur(lecture.hors_plage),   # LO/HI : texte fixe immédiat
                "a_confirmer": a_confirmer or not lecture.lisible or lecture.confiance != "haute" or lecture.hors_plage is not None,
                "heure": {"valeur": dt.isoformat(timespec="minutes"), "source": source, "a_confirmer": doute,
                          "propositions": [p.isoformat(timespec="minutes") for p in props]}}

    @app.post("/mesures")
    def enregistrer(m: MesureIn, request: Request):
        if not demo:
            sess = session_de(request)
            if not (sess and sess["role"] == "patient" and sess["ref_id"] == m.patient_id):
                raise HTTPException(401, "Connexion requise")
        profil = patient_ou_404(m.patient_id)
        contexte = list(m.contexte)
        if m.borne:                                                                  # LO / HI : on garde la borne du lecteur
            mg, douteux = (20 if m.borne == "LO" else 600), False
            contexte.append("lecteur_" + m.borne)
        else:
            mg, douteux = vers_mg_dl(m.valeur, m.unite, profil.unite)                # règle
        if mg is None or douteux:
            return {"ok": False, "message": "Valeur ou unité à vérifier avant d'enregistrer."}
        base.mettre_a_jour_profil(db, m.patient_id, unite=m.unite or profil.unite)    # l'unité confirmée est mémorisée
        mid = base.ajouter_mesure(db, m.patient_id, m.heure or maintenant(), mg, m.moment, contexte,
                                  m.corrigee, "tremblements_sueurs" in m.contexte, m.source_heure, m.repas)
        return {"ok": True, "id": f"m{mid}", "mg": mg,
                "alertes": alertes_pour(mg, contexte, profil.traitements)}          # textes fixes

    @app.get("/carnet/{pid}")
    def le_carnet(pid: int, jours: int = 14):
        patient_ou_404(pid)
        return carnet(base.mesures_de(db, pid), jours, maintenant())

    @app.get("/resume/{pid}")
    def resume(pid: int, jours: int = 14):
        profil = patient_ou_404(pid)
        return [o.__dict__ for o in lire_carnet(base.mesures_de(db, pid), profil, jours, maintenant(), rythme_de(pid))]

    @app.post("/question/{pid}")
    def question(pid: int, q: QuestionIn):
        profil = patient_ou_404(pid)
        comprise = comprendre(q.texte, modele)                                       # IA, avec filtre Python avant
        reponse, sources = repondre(comprise, base.mesures_de(db, pid), cible_max=profil.cible_a_jeun[1], maintenant=maintenant())
        return {"reponse": reponse, "sources": sources}

    @app.get("/synthese/{pid}")
    def synthese(pid: int, jours: int = 14):
        patient_ou_404(pid)
        faits = faits_periode(base.mesures_de(db, pid), jours, maintenant())
        return {"faits": faits, "synthese": rediger_synthese(faits, appeler=modele_texte)}   # None si un chiffre n'est pas vérifié

    @app.get("/rapport/{pid}", response_class=HTMLResponse)
    def rapport(pid: int, jours: int = 14, retour: Optional[str] = None):
        profil = patient_ou_404(pid)
        grille = carnet(base.mesures_de(db, pid), jours, maintenant())
        obs = lire_carnet(base.mesures_de(db, pid), profil, jours, maintenant(), rythme_de(pid))
        suivi = etat_suivi(base.suivi_de(db, pid), profil.type_diabete, maintenant().date())
        dossier = dossier_controle(pid) if base.plan_de(db, pid) else None
        return HTMLResponse(page_rapport(pid, grille, obs, profil, jours, suivi, dossier, base.prenom_de(db, pid), retour))

    # ---------- v4 : plan du médecin, rappels, aidant, cycle et questions d'avant contrôle ----------
    def rythme_de(pid):
        plan = base.plan_de(db, pid)
        return plan.rythme_mesures if plan else None

    def plan_ou_404(pid):
        plan = base.plan_de(db, pid)
        if plan is None:
            raise HTTPException(404, "Aucun plan enregistré pour ce patient")
        return plan

    def dossier_controle(pid):
        profil = patient_ou_404(pid)
        plan = base.plan_de(db, pid) or Plan()
        jour = maintenant().date()
        mesures, faites = base.mesures_de(db, pid), base.prises_de(db, pid)
        controle = plan.prochain_controle(jour)
        return {"controle": controle.isoformat() if controle else None,
                "tableau": grille_cycle(plan, mesures, controle) if controle else None,
                "evolution": evolution(plan, mesures, jour),
                "malaises": malaises_entre_controles(plan, mesures, jour),
                "prises": observance(plan, faites, jour, maintenant()),
                "reponses": reponses_lisibles(base.reponses_de(db, pid, controle)),
                "questions": base.questions_de(db, pid, plan.controle_precedent(controle) if controle else None),
                "suivi": etat_suivi(base.suivi_de(db, pid), profil.type_diabete, jour),
                "ramadan": TEXTE_RAMADAN[plan.ramadan]}

    @app.put("/plan/{pid}")
    def maj_plan(pid: int, p: PlanIn):
        patient_ou_404(pid)
        ancien = base.plan_de(db, pid)
        donnees = p.model_dump()
        donnees["prises"] = [Prise(**x) for x in donnees["prises"]]
        donnees["controles"] = sorted(set(p.controles))
        plan = Plan(depuis=(ancien.depuis if ancien and ancien.depuis else maintenant().date()), **donnees)
        erreurs = verifier(plan)
        if erreurs:
            raise HTTPException(422, erreurs)
        base.enregistrer_plan(db, pid, plan)
        return {"ok": True, "avertissement": TEXTE_PLAN, "ramadan": TEXTE_RAMADAN[plan.ramadan]}

    @app.get("/plan/{pid}")
    def le_plan(pid: int):
        patient_ou_404(pid)
        plan = plan_ou_404(pid)
        return {**plan.en_dict(), "avertissement": TEXTE_PLAN, "ramadan_texte": TEXTE_RAMADAN[plan.ramadan]}

    @app.get("/aujourdhui/{pid}")
    def aujourdhui(pid: int, jour: Optional[date_type] = None):
        profil = patient_ou_404(pid)
        plan = base.plan_de(db, pid) or Plan()
        now = maintenant()
        jour = jour or now.date()
        mesures, faites = base.mesures_de(db, pid), base.prises_de(db, pid)
        suivi = etat_suivi(base.suivi_de(db, pid), profil.type_diabete, jour)
        code = choisir_encouragement(plan, jour, mesures, faites)
        controle = plan.prochain_controle(jour)
        return {"jour": jour.isoformat(), "aujourdhui": now.date().isoformat(), "prenom": base.prenom_de(db, pid),
                "controle": controle.isoformat() if controle else None,
                "rappels": rappels_du_jour(plan, jour, mesures, faites, suivi, now),
                "encouragement": ({"code": code, **ENCOURAGEMENTS[code], "valide_par": ENC_VALIDE_PAR} if code else None),
                "questions_avant_controle": controle is not None and 0 <= (controle - jour).days <= 1,
                "reponses_deja": base.reponses_de(db, pid, controle),
                "ramadan": TEXTE_RAMADAN[plan.ramadan], "avertissement": TEXTE_PLAN,
                "personnalisation": profil.personnalisation(now.year, sum(a["actif"] for a in base.aidants_de(db, pid)))}

    def noter_statut(pid, cle, statut, par):
        plan = plan_ou_404(pid)
        lu = lire_cle_prise(plan, cle)
        if lu is None:
            raise HTTPException(422, "Cette prise ne figure pas dans le plan")
        if lu[1] > maintenant().date():
            raise HTTPException(422, "Prise dans le futur")
        base.noter_prise(db, pid, cle, statut, par, maintenant())

    @app.post("/prises/{pid}")
    def prise(pid: int, s: PriseStatutIn):
        patient_ou_404(pid)
        noter_statut(pid, s.cle, s.statut, s.par)
        return {"ok": True}

    @app.post("/aidants/{pid}")
    def nouvel_aidant(pid: int, a: AidantIn):
        patient_ou_404(pid)
        code = nouveau_code()
        aid = base.ajouter_aidant(db, pid, a.nom, empreinte(code), maintenant())
        return {"id": aid, "code": code,
                "avertissement": "Ce code n'est affiché qu'une fois. Donnez-le seulement à une personne de confiance ; "
                                 "vous pouvez le révoquer à tout moment."}

    @app.get("/aidants/{pid}")
    def les_aidants(pid: int):
        patient_ou_404(pid)
        return base.aidants_de(db, pid)

    @app.post("/aidants/{pid}/{aid}/revoquer")
    def revoquer(pid: int, aid: int):
        patient_ou_404(pid)
        if not base.revoquer_aidant(db, pid, aid):
            raise HTTPException(404, "Aidant inconnu")
        return {"ok": True}

    def aidant_ou_403(code):
        r = base.aidant_par_empreinte(db, empreinte(code))
        if r is None:
            raise HTTPException(403, "Code invalide ou révoqué")
        return r

    @app.post("/aidant/alertes")
    def alertes_pour_aidant(c: CodeAidantIn):
        r = aidant_ou_403(c.code)
        pid = r["patient_id"]
        prenom = base.prenom_de(db, pid)
        plan = base.plan_de(db, pid) or Plan()
        now = maintenant()
        return {"patient": prenom, "alertes": alertes_aidant(plan, prenom, base.mesures_de(db, pid), base.prises_de(db, pid), now),
                "rappels": rappels_du_jour(plan, now.date(), base.mesures_de(db, pid), base.prises_de(db, pid), (), now)}

    @app.post("/aidant/prise")
    def prise_par_aidant(p: PriseAidantIn):
        r = aidant_ou_403(p.code)
        noter_statut(r["patient_id"], p.cle, p.statut, "aidant")
        return {"ok": True}

    @app.get("/pre-controle/questions")
    def questions_avant_controle():
        return {"questions": [{"code": c, "texte": t} for c, t, _ in QUESTIONS], "texte": TEXTE_QUESTIONNAIRE}

    @app.put("/pre-controle/{pid}")
    def reponses_avant_controle(pid: int, r: ReponsesIn):
        patient_ou_404(pid)
        controle = plan_ou_404(pid).prochain_controle(maintenant().date())
        if controle is None:
            raise HTTPException(422, "Aucun contrôle à venir dans le plan")
        base.noter_reponses(db, pid, controle, r.reponses)
        return {"ok": True, "controle": controle.isoformat()}

    @app.get("/controle/{pid}")
    def le_controle(pid: int):
        return dossier_controle(pid)

    # ---------- v6 : l'IA lit le papier, écoute la voix, choisit une fiche relue ----------
    async def photo_limitee(photo):
        octets = await photo.read()
        if len(octets) > TAILLE_MAX:
            raise HTTPException(413, "Photo trop lourde")
        return octets, photo.content_type or "image/jpeg"

    @app.post("/papier/feuille/{pid}")
    async def lire_la_feuille(pid: int, photo: UploadFile = File(...)):
        profil = patient_ou_404(pid)
        octets, mime = await photo_limitee(photo)
        lu = lire_feuille(octets, mime)                                              # IA (vision) : recopie
        return ia_papier.interpreter_feuille(lu, profil.unite, maintenant().date(), base.mesures_de(db, pid))   # règles

    @app.post("/papier/feuille/{pid}/enregistrer")
    def enregistrer_la_feuille(pid: int, f: FeuilleIn):
        patient_ou_404(pid)
        plan = base.plan_de(db, pid) or Plan()
        heures = ia_papier.heures_par_colonne(plan)
        moments = {c[0]: (c[1], c[2]) for c in CYCLE}
        deja = {(m["date"].date(), colonne_de(m)) for m in base.mesures_de(db, pid)}
        ajoutees, ignorees = [], []
        for l in f.lignes:
            mg = round(l.g_l * 100)
            if l.jour > maintenant().date() or not 20 <= mg <= 600 or (l.jour, l.colonne) in deja:
                ignorees.append({"jour": l.jour.isoformat(), "colonne": l.colonne})
                continue
            moment, repas = moments[l.colonne]
            quand = datetime.combine(l.jour, datetime.strptime(heures[l.colonne], "%H:%M").time())
            mid = base.ajouter_mesure(db, pid, quand, mg, moment, (), l.corrigee, False, "feuille", repas)
            deja.add((l.jour, l.colonne))
            ajoutees.append(f"m{mid}")
        return {"ok": True, "ajoutees": ajoutees, "ignorees": ignorees,
                "note": "Heure inconnue sur la feuille : l'heure habituelle du moment est utilisée, et la mesure est marquée « feuille »."}

    @app.post("/papier/ordonnance/{pid}")
    async def lire_l_ordonnance(pid: int, photo: UploadFile = File(...)):
        patient_ou_404(pid)
        octets, mime = await photo_limitee(photo)
        lu = lire_ordonnance(octets, mime)                                           # IA (vision) : recopie
        return ia_papier.interpreter_ordonnance(lu, base.plan_de(db, pid), maintenant().date())   # règles

    @app.post("/voix/{pid}")
    async def message_vocal(pid: int, audio: UploadFile = File(...)):
        patient_ou_404(pid)
        octets = await audio.read()
        if len(octets) > TAILLE_MAX:
            raise HTTPException(413, "Message trop long")
        mime = (audio.content_type or "audio/webm").split(";")[0]
        return ia_voix.interpreter(ecouter(octets, mime))                             # IA (audio) puis règles

    @app.post("/questions-patient/{pid}")
    def question_du_patient(pid: int, q: QuestionPatientIn):
        patient_ou_404(pid)
        qid = base.ajouter_question(db, pid, q.texte.strip(), q.original, q.origine, maintenant())
        return {"ok": True, "id": qid, "message": "Votre question sera montrée à votre médecin au prochain contrôle."}

    @app.get("/fiches")
    def les_fiches():
        relues = fiches_mod.relectures()
        return [{"code": c, "titre": t, "texte": x, "relue": c in relues, "valide_par": relues.get(c, fiches_mod.A_RELIRE)}
                for c, (t, x) in fiches_mod.FICHES.items()]

    @app.post("/fiches/question/{pid}")
    def question_sur_une_fiche(pid: int, q: QuestionIn):
        patient_ou_404(pid)
        return fiches_mod.repondre(q.texte, choisir_fiche, exiger_relecture)                            # filtre, IA qui choisit, texte fixe

    # ---------- v9 : application installable, notifications, espace médecin ----------
    @app.get("/sw.js")
    def service_worker():
        return FileResponse(Path(__file__).parent / "static" / "sw.js", media_type="application/javascript",
                            headers={"Service-Worker-Allowed": "/", "Cache-Control": "no-cache"})

    @app.get("/manifest/{qui}")
    def manifeste(qui: str):
        if qui == "accueil":
            debut, nom = "/", "Shifa AI"
        elif qui == "aidant":
            debut, nom = "/aidant", "Shifa AI, espace aidant"
        elif qui.isdigit():
            patient_ou_404(int(qui))
            debut, nom = f"/app/{int(qui)}", "Shifa AI"
        else:
            raise HTTPException(404, "Inconnu")
        icones = [{"src": "/static/icone-192.png", "sizes": "192x192", "type": "image/png"},
                  {"src": "/static/icone-512.png", "sizes": "512x512", "type": "image/png"},
                  {"src": "/static/icone-masquable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]
        return JSONResponse({"name": nom, "short_name": "Shifa AI", "start_url": debut, "scope": "/", "display": "standalone",
                             "background_color": "#F5F8FC", "theme_color": "#DCEAF8", "lang": "fr", "icons": icones},
                            media_type="application/manifest+json")

    @app.get("/push/cle")
    def cle_publique():
        return {"cle": cles_vapid()[1]}

    def abonnement_valide(a: dict):
        if not (isinstance(a, dict) and str(a.get("endpoint", "")).startswith("https://")
                and isinstance(a.get("keys"), dict) and a["keys"].get("p256dh") and a["keys"].get("auth")):
            raise HTTPException(422, "Abonnement invalide")
        return {"endpoint": a["endpoint"], "keys": {"p256dh": a["keys"]["p256dh"], "auth": a["keys"]["auth"]}}

    @app.post("/push/abonner/{pid}")
    def abonner_patient(pid: int, a: AbonnementIn):
        patient_ou_404(pid)
        base.ajouter_abonnement(db, pid, "patient", None, abonnement_valide(a.abonnement), maintenant())
        return {"ok": True}

    @app.post("/aidant/abonner")
    def abonner_aidant(a: AbonnementAidantIn):
        r = aidant_ou_403(a.code)
        base.ajouter_abonnement(db, r["patient_id"], "aidant", r["id"], abonnement_valide(a.abonnement), maintenant())
        return {"ok": True}

    @app.post("/push/essai/{pid}")
    def notification_d_essai(pid: int):
        patient_ou_404(pid)
        envoyees = 0
        for ab in base.abonnements_de(db, pid, "patient"):
            envoyees += bool(envoyer(json.loads(ab["json"]),
                                     {"titre": "Shifa AI", "corps": "Les rappels arriveront ici, à l'heure prévue.", "cle": "essai",
                                      "url": f"/app/{pid}"}))
        return {"envoyees": envoyees}

    @app.post("/medecins/{pid}")
    def code_medecin(pid: int, a: AidantIn):
        patient_ou_404(pid)
        code = nouveau_code()
        fin = maintenant() + timedelta(days=30)
        mid = base.ajouter_aidant(db, pid, a.nom, empreinte(code), maintenant(), role="medecin", expire=fin)
        return {"id": mid, "code": code, "expire": fin.date().isoformat(),
                "avertissement": "Donnez ce code à votre médecin. Il lui permet de lire votre rapport pendant 30 jours ; "
                                 "vous pouvez le retirer à tout moment."}

    @app.get("/medecin", response_class=HTMLResponse)
    def espace_medecin(request: Request):
        sess = session_de(request)
        if sess and sess["role"] == "medecin":
            return RedirectResponse("/medecin/tableau", status_code=303)
        return HTMLResponse(PAGE_MEDECIN)

    @app.post("/medecin/rapport", response_class=HTMLResponse)
    def rapport_pour_le_medecin(code: str = Form(..., min_length=6, max_length=20), jours: int = Form(14)):
        r = base.aidant_par_empreinte(db, empreinte(code), role="medecin", maintenant=maintenant())
        if r is None:
            return HTMLResponse(PAGE_MEDECIN.replace("<!--erreur-->", "<p class='erreur'>Code invalide, expiré ou retiré. "
                                                     "Demandez un nouveau code au patient.</p>"), status_code=403)
        return rapport(r["patient_id"], jours, "/medecin")

    # ---------- v10 : accueil, comptes, espace médecin avec compte ----------
    def ouvrir(reponse, role, ref_id, request):
        jeton, emp = auth.nouveau_jeton()
        base.ouvrir_session(db, emp, role, ref_id, maintenant() + auth.DUREE_SESSION)
        reponse.set_cookie(auth.COOKIE, jeton, max_age=int(auth.DUREE_SESSION.total_seconds()), httponly=True,
                           samesite="lax", secure=request.url.scheme == "https")
        return reponse

    @app.get("/", response_class=HTMLResponse)
    def accueil():
        return HTMLResponse(PAGE_ACCUEIL)

    for chemin, sorte in (("/connexion", "connexion"), ("/inscription", "inscription"),
                          ("/medecin/connexion", "medecin_connexion"), ("/medecin/inscription", "medecin_inscription")):
        app.add_api_route(chemin, (lambda sorte=sorte: HTMLResponse(page_auth(sorte))), methods=["GET"], response_class=HTMLResponse)

    @app.post("/api/inscription")
    def inscription(i: InscriptionIn, request: Request):
        tel = auth.telephone_normalise(i.telephone)
        if tel is None:
            raise HTTPException(422, "Numéro de téléphone invalide.")
        if not auth.pin_valide(i.pin) or i.pin != i.pin2:
            raise HTTPException(422, "Le code secret doit avoir 6 chiffres, pas tous identiques, et être tapé deux fois de la même façon.")
        if base.compte_par_telephone(db, tel):
            raise HTTPException(409, "Ce numéro a déjà un compte : connectez-vous.")
        pid = base.creer_patient(db, i.prenom.strip())
        base.mettre_a_jour_profil(db, pid, annee_naissance=i.annee_naissance)
        base.creer_compte_patient(db, pid, tel, auth.hacher(i.pin), maintenant())
        return ouvrir(JSONResponse({"ok": True, "redirection": f"/app/{pid}"}), "patient", pid, request)

    @app.post("/api/connexion")
    def connexion(c: ConnexionIn, request: Request):
        tel = auth.telephone_normalise(c.telephone) or ""
        if auth.bloque("p:" + tel, maintenant()):
            raise HTTPException(429, "Trop d'essais. Réessayez dans 15 minutes.")
        compte = base.compte_par_telephone(db, tel)
        if compte is None or not auth.verifier(c.pin, compte["pin"]):
            auth.noter_echec("p:" + tel, maintenant())
            raise HTTPException(401, "Numéro ou code secret incorrect.")
        auth.noter_succes("p:" + tel)
        return ouvrir(JSONResponse({"ok": True, "redirection": f"/app/{compte['patient_id']}"}), "patient", compte["patient_id"], request)

    @app.post("/api/medecin/inscription")
    def inscription_medecin(i: InscriptionMedecinIn, request: Request):
        email = i.email.strip().lower()
        if "@" not in email or not auth.mot_de_passe_valide(i.mot_de_passe):
            raise HTTPException(422, "E-mail invalide, ou mot de passe de moins de 10 caractères.")
        if base.medecin_par_email(db, email):
            raise HTTPException(409, "Cet e-mail a déjà un compte : connectez-vous.")
        mid = base.creer_medecin(db, i.nom.strip(), email, auth.hacher(i.mot_de_passe), i.specialite.strip(), maintenant())
        return ouvrir(JSONResponse({"ok": True, "redirection": "/medecin/tableau"}), "medecin", mid, request)

    @app.post("/api/medecin/connexion")
    def connexion_medecin(c: ConnexionMedecinIn, request: Request):
        email = c.email.strip().lower()
        if auth.bloque("m:" + email, maintenant()):
            raise HTTPException(429, "Trop d'essais. Réessayez dans 15 minutes.")
        m = base.medecin_par_email(db, email)
        if m is None or not auth.verifier(c.mot_de_passe, m["mdp"]):
            auth.noter_echec("m:" + email, maintenant())
            raise HTTPException(401, "E-mail ou mot de passe incorrect.")
        auth.noter_succes("m:" + email)
        return ouvrir(JSONResponse({"ok": True, "redirection": "/medecin/tableau"}), "medecin", m["id"], request)

    @app.post("/api/deconnexion")
    def deconnexion(request: Request):
        jeton = request.cookies.get(auth.COOKIE)
        if jeton:
            base.fermer_session(db, auth.empreinte_jeton(jeton))
        r = JSONResponse({"ok": True})
        r.delete_cookie(auth.COOKIE)
        return r

    def medecin_ou_401(request):
        sess = session_de(request)
        if not sess or sess["role"] != "medecin":
            raise HTTPException(401, "Connexion médecin requise")
        return sess["ref_id"]

    @app.get("/medecin/tableau", response_class=HTMLResponse)
    def tableau_medecin(request: Request):
        sess = session_de(request)
        if not sess or sess["role"] != "medecin":
            return RedirectResponse("/medecin/connexion", status_code=303)
        return HTMLResponse(PAGE_TABLEAU_MEDECIN)

    @app.get("/api/medecin/patients")
    def patients_du_medecin(request: Request):
        mid = medecin_ou_401(request)
        med = base.medecin_par_id(db, mid)
        jour, out = maintenant().date(), []
        for pid in base.patients_du_medecin(db, mid, maintenant()):
            profil = base.profil_de(db, pid)
            d = dossier_controle(pid)
            t = d["tableau"] or {"remplies": 0, "attendues": 0}
            out.append({"id": pid, "prenom": (base.prenom_de(db, pid) or "").replace(" (fictif)", "").replace(" (fictive)", ""),
                        "age": profil.age(jour.year), "type": {"type1": "type 1", "type2": "type 2"}.get(profil.type_diabete),
                        "controle": d["controle"], "cycle": {"remplies": t["remplies"], "attendues": t["attendues"]},
                        "points": {"bas": sum("valeur basse" in m["raisons"] for m in d["malaises"]),
                                   "malaises": sum("valeur basse" not in m["raisons"] for m in d["malaises"]),
                                   "non_confirmees": sum(x["non_confirmees"] for x in d["prises"]),
                                   "questions": len(d["questions"])}})
        return {"medecin": {"nom": med["nom"], "specialite": med["specialite"]}, "patients": out}

    @app.post("/api/medecin/ajouter-patient")
    def ajouter_patient(c: CodeAidantIn, request: Request):
        mid = medecin_ou_401(request)
        r = base.aidant_par_empreinte(db, empreinte(c.code), role="medecin", maintenant=maintenant())
        if r is None:
            raise HTTPException(403, "Code invalide, expiré ou retiré. Demandez un nouveau code au patient.")
        base.lier_medecin(db, mid, r["patient_id"], r["id"], maintenant())
        return {"ok": True, "patient_id": r["patient_id"]}

    @app.get("/medecin/patient/{pid}", response_class=HTMLResponse)
    def patient_du_medecin(pid: int, request: Request):
        sess = session_de(request)
        if not sess or sess["role"] != "medecin":
            return RedirectResponse("/medecin/connexion", status_code=303)
        if pid not in base.patients_du_medecin(db, sess["ref_id"], maintenant()):
            raise HTTPException(403, "Ce patient ne vous a pas donné accès, ou l'accès a expiré.")
        return rapport(pid, 14, "/medecin/tableau")

    @app.get("/app/{pid}", response_class=HTMLResponse)
    def page_du_patient(pid: int):
        patient_ou_404(pid)
        return HTMLResponse(page_patient(pid))

    @app.get("/aidant", response_class=HTMLResponse)
    def page_de_l_aidant():
        return HTMLResponse(PAGE_AIDANT)

    return app


ETIQ = {"important": ("IMPORTANT", "#b42318"), "a_discuter": ("À DISCUTER", "#b54708"), "info": ("INFO", "#475467")}
NOMS = {"a_jeun": "À jeun", "avant_repas": "Avant repas", "apres_repas": "Après repas", "coucher": "Coucher", "nuit": "Nuit", "autre": "Autre"}
STATUT = {"a_prevoir": ("À prévoir", "#b54708"), "a_renseigner": ("Date non renseignée", "#475467"), "a_jour": ("À jour", "#067647")}


def _fr(x):
    return f"{x:.2f}".replace(".", ",")


def _mmol(mg):
    return f"{mg / 18:.1f}".replace(".", ",")


def _objectif_texte(profil):
    """Objectif utilisé par la page, avec les mmol/L. Dit si les bornes ont été personnalisées."""
    pre = OBJECTIFS.get(profil.objectif)
    perso = pre is None or (tuple(profil.cible_a_jeun), profil.cible_apres_repas_max) != (tuple(pre["cible"]), pre["apres"])
    nom = "personnalisé par le médecin" if perso else pre["libelle"]
    a, b = profil.cible_a_jeun
    return (f"Objectif utilisé : {nom}. À jeun / avant repas : {_fr(a / 100)} à {_fr(b / 100)} g/L ({_mmol(a)} à {_mmol(b)} mmol/L) ; "
            f"après repas : au plus {_fr(profil.cible_apres_repas_max / 100)} g/L ({_mmol(profil.cible_apres_repas_max)} mmol/L). "
            "L'objectif est une décision du médecin ; l'application ne le modifie pas.")


def _case(c):
    if c is None:
        return "<td style='color:#98a2b3'>·</td>"
    v = _fr(c["g_l"]) + (" ✎" if c.get("papier") else "")
    if c["bas"]:
        return f"<td style='color:#b42318;font-weight:700'>▼ {v}</td>"
    if c["g_l"] >= 3.0:
        return f"<td style='color:#b54708;font-weight:700'>▲ {v}</td>"
    return f"<td>{v}</td>"


def _section_controle(d):
    """Le tableau que le médecin dessinait à la main, puis ce qui s'est passé depuis le dernier contrôle."""
    if not d or not d.get("tableau"):
        return ""
    t = d["tableau"]
    ent = "".join(f"<th>{html.escape(lib)}</th>" for _, lib in t["colonnes"])
    lignes = "".join(f"<tr><th>{html.escape(datetime.fromisoformat(j['date']).strftime('%d/%m'))}</th>"
                     + "".join(_case(j["cases"][col]) for col, _ in t["colonnes"]) + "</tr>" for j in t["jours"])
    ev = d["evolution"]
    if ev["lignes"]:
        evo = "".join(f"<li>{html.escape(l['libelle'])} : {_fr(l['avant_g_l'])} → {_fr(l['maintenant_g_l'])} g/L "
                      f"<small>(moyennes de {l['nb_avant']} et {l['nb_maintenant']} mesure(s) ; {html.escape(', '.join(l['ids']))})</small></li>"
                      for l in ev["lignes"])
        evo = f"<p>Contrôle précédent : {datetime.fromisoformat(ev['precedent']).strftime('%d/%m/%Y')}.</p><ul>{evo}</ul>"
    else:
        evo = f"<p>{html.escape(ev['texte'])}</p>"
    mal = "".join(f"<li>{html.escape(m['date'])} : {_fr(m['g_l'])} g/L — {html.escape(', '.join(m['raisons']))} <small>({m['id']})</small></li>"
                  for m in d["malaises"]) or "<li>Aucun événement noté.</li>"
    pri = "".join(f"<tr><td style='text-align:left'>{html.escape(x['medicament'])}</td><td>{x['prevues']}</td>"
                  f"<td>{x['declarees_prises']}</td><td>{x['non_confirmees']}</td>"
                  f"<td style='text-align:left'><small>{html.escape(', '.join(x['dernieres_non_confirmees']) or '—')}</small></td></tr>"
                  for x in d["prises"])
    pri = (f"<table><tr><th>Médicament</th><th>Prévues</th><th>Déclarées prises</th><th>Non confirmées</th>"
           f"<th>Dernières non confirmées</th></tr>{pri}</table>") if pri else "<p>Aucun médicament dans le plan.</p>"
    rep = "".join(f"<li>{'<b>' if r['reponse'] == 'oui' else ''}{html.escape(r['libelle'])} : "
                  f"{ {'oui': 'oui', 'non': 'non', 'ne_sait_pas': 'ne sait pas'}[r['reponse']] }{'</b>' if r['reponse'] == 'oui' else ''}</li>"
                  for r in d["reponses"]) or "<li>Le patient n'a pas encore répondu.</li>"
    qs = "".join(f"<li>{html.escape(q['texte'])} <small>({html.escape(q['quand'][8:10] + '/' + q['quand'][5:7])}"
                 f"{', dite à voix haute : « ' + html.escape(q['original']) + ' »' if q.get('original') else ''})</small></li>"
                 for q in d.get("questions", [])) or "<li>Aucune question.</li>"
    bas = [m for m in d["malaises"] if "valeur basse" in m["raisons"]]
    signes = [m for m in d["malaises"] if "valeur basse" not in m["raisons"]]
    non_conf = sum(x["non_confirmees"] for x in d["prises"])
    oui = [r["libelle"] for r in d["reponses"] if r["reponse"] == "oui"]
    points = [f"{len(bas)} valeur(s) basse(s) depuis le dernier contrôle" if bas else "",
              f"{len(signes)} malaise(s) ou signe(s) signalé(s)" if signes else "",
              f"{non_conf} prise(s) non confirmée(s)" if non_conf else "",
              ("Réponse « oui » : " + ", ".join(oui)) if oui else "",
              f"{t['attendues'] - t['remplies']} mesure(s) du cycle manquante(s)" if t["remplies"] < t["attendues"] else ""]
    points = "".join(f"<li>{html.escape(x)}</li>" for x in points if x) or "<li>Rien à signaler.</li>"
    encadre = ("<section class='carte points'>"
               f"<h2>Points à vérifier</h2><ul>{points}</ul><small>Comptages calculés à partir du carnet ; à interpréter par le médecin.</small></section>")
    return (encadre + f"<section class='carte'><h2>Contrôle du {html.escape(datetime.fromisoformat(d['controle']).strftime('%d/%m/%Y'))}</h2>"
            f"<p>Mesures du cycle : {t['remplies']} sur {t['attendues']} (g/L ; ▼ rouge : sous 0,70 ; ▲ orange : 3,00 ou plus ; "
            f"✎ : recopiée par l'IA depuis la feuille papier, confirmée par le patient).</p>"
            f"<table><tr><th></th>{ent}</tr>{lignes}</table>"
            f"<h3>Évolution par moment</h3>{evo}"
            f"<h3>Malaises et événements depuis le dernier contrôle</h3><ul>{mal}</ul>"
            f"<h3>Prises déclarées par le patient ou l'aidant</h3>{pri}"
            f"<p><small>« Déclaré pris » n'est pas une preuve de prise ; « non confirmé » ne veut pas dire « oublié ».</small></p>"
            f"<h3>Réponses du patient avant le contrôle</h3><ul>{rep}</ul>"
            f"<h3>Questions du patient pour vous</h3><ul>{qs}</ul>"
            f"<p><small>{html.escape(d['ramadan'])}</small></p></section>")


def page_rapport(pid, grille, obs, profil, jours, suivi=(), dossier=None, prenom=None, retour=None):
    lignes = ""
    for jour, vals in grille.items():
        cases = ""
        for m in MOMENTS:
            v = vals.get(m)
            if v is None:
                cases += "<td></td>"
            elif v < 0.70:
                cases += f"<td style='color:#b42318;font-weight:700'>▼ {str(v).replace('.', ',')}</td>"   # rouge + symbole + gras
            elif v >= 3.0:
                cases += f"<td style='color:#b54708;font-weight:700'>▲ {str(v).replace('.', ',')}</td>"   # orange + symbole + gras
            else:
                cases += f"<td>{str(v).replace('.', ',')}</td>"
        lignes += f"<tr><th>{html.escape(jour)}</th>{cases}</tr>"
    entetes = "".join(f"<th>{NOMS[m]}</th>" for m in MOMENTS)
    items = ""
    for o in obs:
        nom, couleur = ETIQ[o.gravite]
        src = f" <small>(mesures : {html.escape(', '.join(o.ids[:12]))}{'…' if len(o.ids) > 12 else ''})</small>" if o.ids else ""
        rappel = (f"<details><summary><small>Pistes d'interrogatoire</small></summary><small>{html.escape(RAPPELS[o.code])}</small></details>"
                  if o.code in RAPPELS else "")
        items += f"<li><b style='color:{couleur}'>{nom}</b> {html.escape(o.texte)}{src}{rappel}</li>"
    suivi_html = ""
    for e in suivi:
        lib, couleur = STATUT[e["statut"]]
        dernier = e["dernier"] or "—"
        suivi_html += (f"<tr><td style='text-align:left'>{html.escape(e['libelle'])}</td><td>{html.escape(e['rythme'])}</td>"
                       f"<td>{html.escape(dernier)}</td><td style='color:{couleur};font-weight:700'>{lib}</td></tr>")
    type_txt = {"type1": "type 1", "type2": "type 2"}.get(profil.type_diabete, "non précisé")
    nom = html.escape((prenom or "Patient").replace(" (fictif)", "").replace(" (fictive)", ""))
    age = profil.age(datetime.now().year)
    retour_html = (f"<a class='bouton doux' href='{html.escape(retour)}'>← Mes patients</a>" if retour and retour.startswith("/medecin/tableau")
                   else (f"<a class='bouton doux' href='{html.escape(retour)}'>← Espace médecin</a>" if retour else ""))
    return f"""<!doctype html><html lang="fr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Rapport Shifa AI, {nom}</title><link rel="icon" href="/static/icone-192.png">
<style>{POLICES}
:root{{--jasmin:#F5F8FC;--ciel:#DCEAF8;--bleu:#1F5FA8;--bleu-fonce:#164A85;--encre:#182A44;--brume:#56667D;--menthe:#2C9A78;
--lavande:#EEEAFB;--sable:#FBF0DC;--ambre:#A8661A;--grenade:#C2334A;--grenade-doux:#FBE7EA}}
body{{margin:0;background:var(--jasmin);color:var(--encre);font-family:system-ui,-apple-system,'Segoe UI',sans-serif;font-size:16px;line-height:1.5}}
h1,h2,h3{{font-family:'Baloo Bhaijaan 2',system-ui,sans-serif;font-weight:800;letter-spacing:-.2px}}
.barre{{display:flex;justify-content:space-between;align-items:center;padding:14px 32px;background:#fff;box-shadow:0 1px 0 #E3EBF5}}
.marque{{display:flex;align-items:center;gap:10px;font-family:'Baloo Bhaijaan 2',sans-serif;font-weight:800;font-size:20px;color:var(--bleu-fonce);text-decoration:none}}
.marque img{{width:36px;height:36px;border-radius:10px}}
.bouton{{display:inline-block;border-radius:22px;padding:8px 18px;font-weight:700;text-decoration:none;border:0;font:inherit;font-weight:700;cursor:pointer}}
.bouton.plein{{background:var(--bleu);color:#fff}}.bouton.doux{{background:var(--ciel);color:var(--bleu-fonce)}}
.bandeau{{background:linear-gradient(120deg,var(--ciel),#EEF4FC 60%,var(--lavande));padding:26px 32px}}
.bandeau h1{{margin:0;font-size:34px}}.bandeau p{{margin:4px 0 0;color:var(--brume)}}
.page{{max-width:1080px;margin:0 auto;padding:22px 32px 48px}}
.carte{{background:#fff;border-radius:24px;padding:18px 22px;margin:0 0 16px;box-shadow:0 1px 0 rgba(24,42,68,.05),0 8px 22px rgba(31,95,168,.07)}}
.carte h2{{margin:0 0 8px;font-size:24px}}.carte h3{{margin:16px 0 6px;font-size:19px}}
.points{{background:#FFF8EC;box-shadow:inset 5px 0 0 var(--ambre-vif,#E3A440),0 8px 22px rgba(31,95,168,.07)}}
table{{width:100%;border-collapse:separate;border-spacing:4px}}th{{color:var(--brume);font-weight:700;font-size:14px}}
td{{background:var(--ciel);border-radius:10px;text-align:center;padding:7px 4px;font-weight:600}}
th:first-child{{text-align:left}}td[style*='text-align:left']{{background:var(--jasmin)}}
li{{margin:6px 0}}details{{margin-top:2px}}small{{color:var(--brume)}}input{{font:inherit;padding:8px 12px;border-radius:12px;border:2px solid var(--ciel)}}
pre{{white-space:pre-wrap;background:var(--jasmin);border-radius:12px;padding:10px}}
@media print{{body{{background:#fff}}.barre .droite,.question,details{{display:none}}.carte{{box-shadow:none;border:1px solid #DCE3EC;break-inside:avoid}}
.bandeau{{background:#fff;padding:0 0 8px}}.page{{padding:0}}}}
</style>
<header class="barre"><a class="marque" href="/"><img src="/static/icone-192.png" alt="">Shifa AI</a>
<div class="droite">{retour_html} <button class="bouton plein" onclick="print()">Imprimer</button></div></header>
<section class="bandeau"><h1>{nom}</h1>
<p>{(str(age) + " ans, ") if age else ""}diabète {type_txt}. Traitements notés par le patient : {html.escape(', '.join(sorted(profil.traitements)) or 'non renseignés')}.</p></section>
<main class="page">
<p><small>Carnet de glycémie ({jours} jours, g/L). {html.escape(_objectif_texte(profil))}</small></p>
{_section_controle(dossier)}
<section class="carte"><h2>Observations</h2><ul>{items or '<li>Aucune observation.</li>'}</ul></section>
<section class="carte question"><h2>Question sur le carnet</h2><p><input id="q" size="50" placeholder="Ex. : combien de valeurs basses cette semaine ?"> <button class="bouton plein" onclick="poser()">Demander</button></p><pre id="r"></pre></section>
<section class="carte"><h2>Carnet</h2><p><small>Une valeur par moment et par jour (la dernière) ; le tableau du contrôle, plus haut, sépare déjeuner et dîner.</small></p><table><tr><th></th>{entetes}</tr>{lignes}</table></section>
<section class="carte"><h2>Suivi médical (rappels du programme de surveillance)</h2>
<table><tr><th>Examen</th><th>Rythme habituel</th><th>Dernière date notée</th><th>État</th></tr>{suivi_html}</table></section>
<script>async function poser(){{const t=document.getElementById('q').value;const r=await fetch('/question/{pid}',{{method:'POST',headers:{{'Content-Type':'application/json'}},body:JSON.stringify({{texte:t}})}});const j=await r.json();document.getElementById('r').textContent=r.ok?j.reponse+(j.sources.length?'\\n\\nMesures sources : '+j.sources.join(', '):''):'Question invalide.';}}</script>
<p><small>Observations calculées par des règles, avec les mesures sources. Aucun diagnostic, aucune cause, aucune dose.
Les « pistes d'interrogatoire » sont des listes de questions, pas des constats sur ce patient. Les dates de suivi sont saisies, non vérifiées.
Données fictives (hackathon). ▼ rouge : sous 0,70 g/L ; ▲ orange : 3,00 g/L ou plus.</small></p></main></html>"""


app = creer_app(base.connexion())

"""« Le plan de mon médecin » : ce que le médecin a prescrit, saisi depuis l'ordonnance (par le patient, l'aidant ou
le médecin). Shifa AI ne calcule et ne modifie AUCUNE dose : il reprend la consigne telle qu'elle est écrite et en tire
des rappels. Le cycle de contrôle reprend la pratique décrite par le référent médical de l'équipe : pendant les trois
jours qui précèdent le contrôle, cinq mesures par jour (à jeun, avant et 2 h après le déjeuner, avant et 2 h après le
dîner). Le nombre de jours et les heures des repas sont réglables ; tout est à faire valider par un médecin."""
import re
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta

# (code de colonne, moment enregistré, repas, libellé patient)
CYCLE = (
    ("a_jeun", "a_jeun", None, "À jeun, au réveil"),
    ("avant_dejeuner", "avant_repas", "dejeuner", "Avant le déjeuner"),
    ("apres_dejeuner", "apres_repas", "dejeuner", "2 h après le déjeuner"),
    ("avant_diner", "avant_repas", "diner", "Avant le dîner"),
    ("apres_diner", "apres_repas", "diner", "2 h après le dîner"),
)
COLONNES = tuple(c[0] for c in CYCLE)
LIBELLES = {c[0]: c[3] for c in CYCLE}
RAMADAN = ("autorise_par_medecin", "deconseille_par_medecin", "non_discute")
RYTHMES = ("cycle_controle", "quotidien")
HEURE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
CODE = re.compile(r"^[a-z0-9_]{1,30}$")

TEXTE_PLAN = ("Ces rappels reprennent ce que votre médecin a écrit sur l'ordonnance. Shifa AI ne calcule et ne change "
              "aucune dose. En cas de doute sur votre traitement, demandez à votre médecin ou à votre pharmacien.")
TEXTE_RAMADAN = {
    "autorise_par_medecin": "Jeûne du Ramadan : votre médecin a donné son accord. Suivez ses consignes pour les heures de prise.",
    "deconseille_par_medecin": "Jeûne du Ramadan : votre médecin vous a conseillé de ne pas jeûner, pour votre santé.",
    "non_discute": "Jeûne du Ramadan : parlez-en à votre médecin avant de décider. Ne jeûnez pas sans son avis.",
}


@dataclass
class Prise:
    code: str                      # identifiant court choisi à la saisie, ex. « insuline_soir »
    medicament: str                # nom lu sur la boîte
    heures: list                   # ["08:00", "20:00"]
    consigne: str = ""             # recopiée de l'ordonnance, jamais calculée
    verifie_par_medecin: bool = False


@dataclass
class Plan:
    prises: list = field(default_factory=list)
    controles: list = field(default_factory=list)    # dates de contrôle, passées et à venir
    depuis: date = None                               # date de saisie du plan (pas de rappel avant)
    reveil: str = "07:00"
    dejeuner: str = "13:00"
    diner: str = "20:00"
    jours_cycle: int = 3
    rythme_mesures: str = "cycle_controle"
    ramadan: str = "non_discute"
    delai_aidant_min: int = 60

    def prochain_controle(self, jour):
        return min((d for d in self.controles if d >= jour), default=None)

    def controle_precedent(self, jour):
        return max((d for d in self.controles if d < jour), default=None)

    def en_dict(self):
        d = asdict(self)
        d["controles"] = [x.isoformat() for x in self.controles]
        d["depuis"] = self.depuis.isoformat() if self.depuis else None
        return d

    @staticmethod
    def depuis_dict(d):
        d = dict(d)
        d["prises"] = [Prise(**p) for p in d.get("prises", [])]
        d["controles"] = sorted(date.fromisoformat(x) if isinstance(x, str) else x for x in d.get("controles", []))
        dep = d.get("depuis")
        d["depuis"] = date.fromisoformat(dep) if isinstance(dep, str) else dep
        return Plan(**d)


def verifier(plan: Plan):
    """Refuse un plan mal formé. Ne juge JAMAIS le contenu médical (médicament, consigne)."""
    erreurs = []
    codes = [p.code for p in plan.prises]
    if len(set(codes)) != len(codes):
        erreurs.append("Deux prises ont le même code.")
    for p in plan.prises:
        if not CODE.match(p.code):
            erreurs.append(f"Code de prise invalide : {p.code!r} (lettres minuscules, chiffres, _).")
        if not p.heures or any(not HEURE.match(h) for h in p.heures):
            erreurs.append(f"Heures invalides pour {p.code} (format HH:MM).")
    for h in (plan.reveil, plan.dejeuner, plan.diner):
        if not HEURE.match(h):
            erreurs.append(f"Heure de repas invalide : {h}")
    if not 1 <= plan.jours_cycle <= 7:
        erreurs.append("Le cycle de contrôle dure de 1 à 7 jours.")
    if plan.rythme_mesures not in RYTHMES:
        erreurs.append("Rythme de mesures inconnu.")
    if plan.ramadan not in RAMADAN:
        erreurs.append("Valeur Ramadan inconnue.")
    return erreurs


def _hm(texte):
    h, m = map(int, texte.split(":"))
    return h * 60 + m


def _texte_hm(minutes):
    minutes %= 24 * 60
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def heures_cycle(plan: Plan):
    """Heure de rappel de chaque mesure du cycle : avant le repas = 30 min avant ; après = 2 h après le début."""
    return {"a_jeun": plan.reveil,
            "avant_dejeuner": _texte_hm(_hm(plan.dejeuner) - 30), "apres_dejeuner": _texte_hm(_hm(plan.dejeuner) + 120),
            "avant_diner": _texte_hm(_hm(plan.diner) - 30), "apres_diner": _texte_hm(_hm(plan.diner) + 120)}


def jours_du_cycle(plan: Plan, controle):
    if controle is None:
        return []
    return [controle - timedelta(days=k) for k in range(plan.jours_cycle, 0, -1)]


def repas_probable(dt: datetime):
    """Si le patient n'a pas précisé le repas : avant 11 h = petit-déjeuner, avant 17 h = déjeuner, sinon dîner."""
    return "petit_dejeuner" if dt.hour < 11 else ("dejeuner" if dt.hour < 17 else "diner")


def colonne_de(mesure):
    """Colonne du tableau de contrôle pour une mesure, ou None (nuit, coucher, avant petit-déjeuner...)."""
    if mesure["moment"] == "a_jeun":
        return "a_jeun"
    if mesure["moment"] in ("avant_repas", "apres_repas"):
        repas = mesure.get("repas") or repas_probable(mesure["date"])
        if repas in ("dejeuner", "diner"):
            return ("avant_" if mesure["moment"] == "avant_repas" else "apres_") + repas
    return None


def cle_prise(code, jour, heure):
    return f"prise:{code}:{jour.isoformat()}:{heure}"


def lire_cle_prise(plan: Plan, cle):
    """Vérifie qu'une clé désigne bien une prise du plan : (prise, jour, heure) ou None."""
    m = re.match(r"^prise:([a-z0-9_]{1,30}):(\d{4}-\d{2}-\d{2}):(\d{2}:\d{2})$", cle or "")
    if not m:
        return None
    prise = next((p for p in plan.prises if p.code == m.group(1)), None)
    if prise is None or m.group(3) not in prise.heures:
        return None
    try:
        return prise, date.fromisoformat(m.group(2)), m.group(3)
    except ValueError:
        return None


def rappels_du_jour(plan: Plan, jour: date, mesures, prises_faites, suivi_lignes=(), maintenant=None):
    """Rappels d'un jour, triés par heure. prises_faites : {clé: statut}. Textes fixes, aucun conseil de dose."""
    if plan.depuis and jour < plan.depuis:
        return []
    maintenant = maintenant or datetime.now()
    out = []
    for p in plan.prises:
        for h in p.heures:
            cle = cle_prise(p.code, jour, h)
            texte = f"C'est l'heure de : {p.medicament}."
            if p.consigne:
                texte += (f" Consigne de l'ordonnance : {p.consigne}"
                          + (" (vérifiée par le médecin)." if p.verifie_par_medecin else " (recopiée, non vérifiée par le médecin)."))
            fait = prises_faites.get(cle) == "pris"
            heure_dt = datetime.combine(jour, datetime.strptime(h, "%H:%M").time())
            out.append({"cle": cle, "type": "prise", "heure": h, "titre": p.medicament, "texte": texte, "fait": fait,
                        "en_retard": (not fait) and maintenant >= heure_dt + timedelta(minutes=plan.delai_aidant_min)})
    controle = plan.prochain_controle(jour)
    cycle = jours_du_cycle(plan, controle)
    if jour in cycle:
        du_jour = {colonne_de(m) for m in mesures if m["date"].date() == jour}
        rang = cycle.index(jour) + 1
        for col, h in heures_cycle(plan).items():
            out.append({"cle": f"mesure:{col}:{jour.isoformat()}", "type": "mesure", "heure": h, "colonne": col,
                        "titre": LIBELLES[col],
                        "texte": f"Mesure pour votre contrôle (jour {rang} sur {len(cycle)}) : {LIBELLES[col].lower()}.",
                        "fait": col in du_jour, "en_retard": False})
    if controle is not None:
        ecart = (controle - jour).days
        a_prevoir = [s["libelle"] for s in suivi_lignes if s.get("statut") == "a_prevoir"]
        bilans = (" Examens à demander au médecin : " + " ; ".join(a_prevoir) + ".") if a_prevoir else ""
        if cycle and jour == cycle[0] - timedelta(days=1):
            out.append({"cle": f"info:debut_cycle:{jour.isoformat()}", "type": "info", "heure": "20:00", "titre": "Demain",
                        "texte": f"Demain commencent vos {len(cycle)} jours de mesures pour le contrôle du "
                                 f"{controle.strftime('%d/%m')}. Shifa AI vous rappellera chaque mesure.", "fait": False, "en_retard": False})
        textes = {7: f"Contrôle dans une semaine, le {controle.strftime('%d/%m')}.{bilans}",
                  1: "Demain : contrôle. Prenez votre lecteur et votre téléphone, et répondez aux questions d'avant "
                     f"contrôle dans Shifa AI.{bilans}",
                  0: "Aujourd'hui : contrôle. Montrez votre rapport Shifa AI au médecin."}
        if ecart in textes:
            out.append({"cle": f"info:controle:{jour.isoformat()}", "type": "controle", "heure": "09:00", "titre": "Contrôle",
                        "texte": textes[ecart], "fait": False, "en_retard": False})
    return sorted(out, key=lambda r: r["heure"])

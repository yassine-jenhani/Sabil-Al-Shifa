"""Ce que le médecin voit au contrôle : son tableau (jours du cycle × 5 moments), l'évolution depuis le contrôle
précédent, les malaises entre deux visites, les prises déclarées et les réponses du patient aux questions d'avant
contrôle. Uniquement des calculs vérifiables, chacun avec les identifiants des mesures sources. Aucune interprétation."""
from datetime import date, datetime, timedelta
from statistics import mean

from plan import COLONNES, LIBELLES, Plan, cle_prise, colonne_de, jours_du_cycle
from regles import niveau_hypo

# Questions fixes posées au patient la veille du contrôle (réponses : oui / non / ne_sait_pas).
# (code, question au patient, libellé pour le médecin). À faire relire par le référent médical.
QUESTIONS = (
    ("malaise", "Depuis le dernier contrôle, avez-vous eu des malaises (vertiges, faiblesse, sueurs) ?", "Malaises depuis le dernier contrôle"),
    ("aide_proche", "Avez-vous eu besoin de l'aide de quelqu'un pendant un malaise ?", "Aide d'un tiers pendant un malaise"),
    ("pieds", "Avez-vous des fourmillements, des brûlures ou des pieds engourdis ?", "Fourmillements, brûlures ou engourdissement des pieds"),
    ("plaie_pied", "Avez-vous une plaie ou une blessure au pied qui ne guérit pas ?", "Plaie au pied"),
    ("vue", "Votre vue a-t-elle baissé ou est-elle devenue floue ?", "Baisse de la vue ou vue floue"),
    ("souffle", "Êtes-vous essoufflé(e) plus vite qu'avant, ou avez-vous eu mal à la poitrine ?", "Essoufflement ou douleur thoracique"),
    ("urgences", "Êtes-vous allé(e) aux urgences ou à l'hôpital depuis le dernier contrôle ?", "Passage aux urgences ou hospitalisation"),
    ("nouveau_medicament", "Prenez-vous un nouveau médicament (même sans rapport avec le diabète) ?", "Nouveau médicament"),
    ("oublis", "Vous arrive-t-il d'oublier votre traitement ?", "Oublis de traitement déclarés"),
    ("jeune", "Avez-vous jeûné (Ramadan ou autre) depuis le dernier contrôle ?", "Jeûne depuis le dernier contrôle"),
)
CODES_QUESTIONS = tuple(q[0] for q in QUESTIONS)
REPONSES = ("oui", "non", "ne_sait_pas")
TEXTE_QUESTIONNAIRE = ("Ces questions préparent votre contrôle : vos réponses seront montrées à votre médecin. "
                       "Si vous vous sentez mal maintenant, n'attendez pas le contrôle : appelez un proche ou le SAMU (190).")


def _g(mg):
    return round(mg / 100, 2)


def grille_cycle(plan: Plan, mesures, controle: date):
    """Le tableau que le médecin dessinait à la main, rempli. Si deux mesures tombent dans la même case, la dernière
    est affichée et l'autre reste visible dans le carnet complet."""
    jours = jours_du_cycle(plan, controle)
    lignes, remplies = [], 0
    for j in jours:
        cases = {c: None for c in COLONNES}
        for m in sorted((m for m in mesures if m["date"].date() == j), key=lambda m: m["date"]):
            col = colonne_de(m)
            if col:
                cases[col] = {"id": m["id"], "g_l": _g(m["mg"]), "heure": m["date"].strftime("%H:%M"),
                              "bas": niveau_hypo(m["mg"]) > 0, "papier": m.get("source_heure") == "feuille"}
        remplies += sum(1 for v in cases.values() if v)
        lignes.append({"date": j.isoformat(), "cases": cases})
    return {"controle": controle.isoformat() if controle else None, "colonnes": [(c, LIBELLES[c]) for c in COLONNES],
            "jours": lignes, "remplies": remplies, "attendues": len(jours) * len(COLONNES)}


def _par_colonne(plan, mesures, controle):
    jours = set(jours_du_cycle(plan, controle))
    out = {}
    for m in mesures:
        col = colonne_de(m)
        if col and m["date"].date() in jours:
            out.setdefault(col, []).append(m)
    return out


def evolution(plan: Plan, mesures, aujourdhui: date):
    """Moyenne par moment : cycle avant le contrôle à venir (ou du jour) contre cycle avant le contrôle précédent."""
    actuel = plan.prochain_controle(aujourdhui)
    precedent = plan.controle_precedent(actuel) if actuel else None
    if actuel is None or precedent is None:
        return {"comparable": False, "texte": "Pas encore de contrôle précédent à comparer.", "lignes": []}
    a, p = _par_colonne(plan, mesures, actuel), _par_colonne(plan, mesures, precedent)
    lignes = []
    for col in COLONNES:
        if a.get(col) and p.get(col):
            va, vp = mean(m["mg"] for m in a[col]), mean(m["mg"] for m in p[col])
            lignes.append({"colonne": col, "libelle": LIBELLES[col], "avant_g_l": _g(vp), "maintenant_g_l": _g(va),
                           "nb_avant": len(p[col]), "nb_maintenant": len(a[col]),
                           "ids": [m["id"] for m in p[col] + a[col]]})
    return {"comparable": bool(lignes), "precedent": precedent.isoformat(), "actuel": actuel.isoformat(), "lignes": lignes,
            "texte": "" if lignes else "Aucun moment mesuré lors des deux cycles : pas de comparaison."}


def malaises_entre_controles(plan: Plan, mesures, aujourdhui: date):
    """Mesures depuis le contrôle précédent qui signalent un événement : valeur basse, signes, maladie, aide d'un tiers."""
    actuel = plan.prochain_controle(aujourdhui) or aujourdhui
    debut = plan.controle_precedent(actuel) or (actuel - timedelta(days=90))
    out = []
    for m in mesures:
        if not debut <= m["date"].date() <= actuel:
            continue
        ctx = set(m.get("contexte", ()))
        raisons = []
        if niveau_hypo(m["mg"]) > 0:
            raisons.append("valeur basse")
        if m.get("symptomes") or "tremblements_sueurs" in ctx:
            raisons.append("signes signalés")
        if "malade" in ctx:
            raisons.append("malade")
        if "aide_tierce" in ctx:
            raisons.append("aide d'un tiers")
        if raisons:
            out.append({"id": m["id"], "date": m["date"].strftime("%d/%m %H:%M"), "g_l": _g(m["mg"]), "raisons": raisons})
    return out


def observance(plan: Plan, prises_faites: dict, aujourdhui: date, maintenant: datetime = None):
    """Prises DÉCLARÉES depuis le contrôle précédent (ou depuis la saisie du plan). « Déclaré pris » n'est pas une preuve."""
    maintenant = maintenant or datetime.combine(aujourdhui, datetime.max.time())
    actuel = plan.prochain_controle(aujourdhui) or aujourdhui
    debut = max(d for d in (plan.controle_precedent(actuel), plan.depuis, actuel - timedelta(days=90)) if d)
    fin = min(aujourdhui, actuel)
    out = []
    for p in plan.prises:
        prevues, pris, non, oublis = 0, 0, 0, []
        j = debut
        while j <= fin:
            for h in p.heures:
                if datetime.combine(j, datetime.strptime(h, "%H:%M").time()) > maintenant:
                    continue
                prevues += 1
                statut = prises_faites.get(cle_prise(p.code, j, h))
                if statut == "pris":
                    pris += 1
                else:
                    non += 1
                    oublis.append(f"{j.strftime('%d/%m')} {h}")
            j += timedelta(days=1)
        out.append({"code": p.code, "medicament": p.medicament, "prevues": prevues, "declarees_prises": pris,
                    "non_confirmees": non, "dernieres_non_confirmees": oublis[-5:],
                    "depuis": debut.isoformat()})
    return out


def reponses_lisibles(reponses: dict):
    """Réponses du patient, « oui » d'abord, avec le libellé médecin."""
    libelle = {c: lib for c, _, lib in QUESTIONS}
    ordre = {"oui": 0, "ne_sait_pas": 1, "non": 2}
    lignes = [{"code": c, "libelle": libelle[c], "reponse": r} for c, r in reponses.items() if c in libelle]
    return sorted(lignes, key=lambda x: ordre.get(x["reponse"], 3))

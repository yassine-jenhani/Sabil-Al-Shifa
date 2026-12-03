"""Lecture du carnet dans l'ordre où un médecin le lit.
Sortie : des OBSERVATIONS tracées (avec les identifiants des mesures). Jamais de diagnostic, de cause, de dose."""
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from statistics import mean, median, pstdev

from profil import Profil
from regles import niveau_hypo

ORDRE = {"important": 0, "a_discuter": 1, "info": 2}
LIBELLE_MOMENT = {"a_jeun": "à jeun", "avant_repas": "avant un repas", "apres_repas": "après un repas",
                  "coucher": "au coucher", "nuit": "la nuit", "autre": "à un autre moment"}


LIBELLE_CTX = {"repas_saute": "repas sauté", "activite": "activité", "jeune": "jeûne", "alcool": "alcool",
               "doute_dose": "doute sur la dose"}

# Pistes d'interrogatoire affichées sous l'observation correspondante, dans la page du médecin. Ce sont des questions
# classiques, PAS des affirmations sur ce patient. À faire valider par un médecin avant tout usage réel.
RAPPELS = {
    "hypos": "Facteurs habituellement recherchés : repas sauté, retardé ou pauvre en glucides, jeûne, effort imprévu ou tardif, "
             "erreur de dose ou de flacon d'insuline, lipodystrophie aux points d'injection, médicaments associés aux sulfamides, "
             "alcool, insuffisance rénale ou hépatique, gastroparésie, insuffisance endocrinienne.",
    "hypo_non_ressentie": "Rappel : les hypoglycémies répétées, la neuropathie autonome et les bêtabloquants peuvent supprimer les signes "
                          "d'alerte ; le risque est alors une hypoglycémie sévère sans avertissement.",
    "hypo_severe": "Rappel : une hypoglycémie nécessitant l'aide d'un tiers est « sévère » quelle que soit la valeur ; "
                   "les hypoglycémies sous sulfamide sont plus longues et peuvent récidiver (le glucagon est contre-indiqué).",
    "tres_hautes": "Rappel : sous insuline, rechercher une cétonurie dès 2,5 g/L ; facteurs déclenchants classiques de décompensation : "
                   "arrêt ou erreur d'insuline, infection, accident cardiovasculaire (souvent silencieux), corticoïdes.",
    "coucher_bas": "Rappel : une collation au coucher se prescrit selon un seuil fixé pour chaque patient (en général 1,20 g/L).",
    "apres_repas_haut": "Rappel : la mesure après repas se fait en général 90 à 120 minutes après le repas ; une mesure plus précoce "
                        "peut donner une valeur plus haute sans signification.",
}


@dataclass
class Observation:
    code: str
    gravite: str                      # "important" | "a_discuter" | "info"
    texte: str
    ids: list = field(default_factory=list)


def g(mg):
    """Affichage en g/L à la française : 1,30"""
    return f"{mg / 100:.2f}".replace(".", ",")


def est_nocturne(m):
    return m["moment"] == "nuit" or 0 <= m["date"].hour < 5


def lire_carnet(mesures, profil: Profil, jours=14, maintenant=None, rythme=None):
    """rythme = « cycle_controle » quand le médecin demande des mesures seulement avant les contrôles : on ne signale
    alors ni un carnet « peu rempli » ni un nombre de mesures par jour trop faible (ce serait faux pour ce patient)."""
    maintenant = maintenant or datetime.now()
    fen = [m for m in mesures if maintenant - timedelta(days=jours) <= m["date"] <= maintenant]
    obs = []
    if not fen:
        return [Observation("vide", "info", f"Aucune mesure dans les {jours} derniers jours.")]

    # ÉTAPE 1 — Le carnet est-il exploitable ? (un médecin regarde d'abord ça)
    jours_remplis = len({m["date"].date() for m in fen})
    if jours_remplis < jours / 2 and rythme != "cycle_controle":
        obs.append(Observation("carnet_peu_rempli", "info",
                               f"Carnet peu rempli : {jours_remplis} jour(s) sur {jours} ont au moins une mesure. "
                               "Les observations ci-dessous sont à lire avec prudence.", [m["id"] for m in fen]))
    if profil.type_diabete == "type1" and jours_remplis and rythme != "cycle_controle":
        moy = len(fen) / jours_remplis
        if moy < 4:
            obs.append(Observation("frequence_type1", "info",
                                   f"En moyenne {moy:.1f} mesure(s) par jour renseigné ; au moins 4 glycémies sont habituellement recommandées "
                                   "capillaires par jour dans le diabète de type 1 (avant les repas et au coucher).", []))
    corrigees = [m for m in fen if m.get("corrige")]
    if corrigees:
        obs.append(Observation("valeurs_corrigees", "info",
                               f"{len(corrigees)} valeur(s) lue(s) par l'IA ont été corrigées à la main par le patient.",
                               [m["id"] for m in corrigees]))

    # ÉTAPE 2 — La sécurité d'abord : les valeurs basses
    if profil.grossesse:
        obs.append(Observation("grossesse", "important",
                               "Grossesse indiquée au profil : les objectifs glycémiques sont plus stricts et suivis en milieu spécialisé. "
                               "Les objectifs à jeun et après repas utilisés ici ne s'appliquent pas et ne sont pas évalués ; "
                               "les repères de valeurs basses et très hautes restent affichés.", []))
    hypos = [m for m in fen if niveau_hypo(m["mg"]) > 0]
    if hypos:
        tres_basses = [m for m in hypos if niveau_hypo(m["mg"]) == 2]
        extremes = [m for m in hypos if m["mg"] < 30]
        nocturnes = [m for m in hypos if est_nocturne(m)]
        # Important : valeur très basse, hypos répétées, hypo de nuit (le resucrage est impossible sans aide), ou traitement à action prolongée.
        gravite = "important" if (tres_basses or len(hypos) >= 2 or nocturnes or profil.action_prolongee) else "a_discuter"
        quand = Counter(("la nuit" if est_nocturne(m) else LIBELLE_MOMENT.get(m["moment"], m["moment"])) for m in hypos)
        texte = f"{len(hypos)} valeur(s) basse(s) (sous 0,70 g/L) en {jours} jours"
        if tres_basses:
            texte += f", dont {len(tres_basses)} sous 0,54 g/L (très basse)"
        if extremes:
            texte += f" et {len(extremes)} sous 0,30 g/L (zone où le risque de coma est décrit)"
        texte += " ; survenues " + ", ".join(f"{n} {q}" for q, n in quand.most_common()) + "."
        avec_symptomes = [m for m in hypos if m.get("symptomes")]
        if avec_symptomes:
            texte += f" {len(avec_symptomes)} avec symptômes notés par le patient."
        coincide = [m for m in hypos if set(LIBELLE_CTX) & set(m.get("contexte", ()))]
        if coincide:
            noms = sorted({LIBELLE_CTX[c] for m in coincide for c in set(m.get("contexte", ())) & set(LIBELLE_CTX)})
            texte += (f" {len(coincide)} avec " + ", ".join(f"« {n} »" for n in noms) +
                      " noté(s) par le patient sur la même mesure (coïncidence, pas une cause établie).")
        if profil.risque_hypo:
            texte += " Le traitement noté au profil peut provoquer des hypoglycémies : point à aborder en priorité avec le médecin."
        if profil.action_prolongee:
            texte += " Les sulfamides et glinides ont une action prolongée : une hypoglycémie peut durer ou revenir après le resucrage."
        obs.append(Observation("hypos", gravite, texte, [m["id"] for m in hypos]))

        non_ressenties = [m for m in hypos if "sans_signe" in set(m.get("contexte", ()))]
        if non_ressenties:
            obs.append(Observation("hypo_non_ressentie", "important",
                                   f"{len(non_ressenties)} valeur(s) basse(s) sans aucun signe ressenti, selon le patient "
                                   "(hypoglycémie non ressentie).", [m["id"] for m in non_ressenties]))
    aidees = [m for m in fen if "aide_tierce" in set(m.get("contexte", ()))]
    if aidees:
        obs.append(Observation("hypo_severe", "important",
                               f"{len(aidees)} hypoglycémie(s) ayant nécessité l'aide d'une autre personne, selon le patient "
                               "(définition de l'hypoglycémie sévère).", [m["id"] for m in aidees]))

    limite_basse = [m for m in fen if profil.cible_a_jeun[0] - 10 <= m["mg"] < profil.cible_a_jeun[0]
                    and niveau_hypo(m["mg"]) == 0 and m["moment"] in ("a_jeun", "avant_repas")]
    if profil.risque_hypo and len(limite_basse) >= 2:
        obs.append(Observation("limite_basse", "info",
                               f"{len(limite_basse)} valeurs entre 0,70 et {g(profil.cible_a_jeun[0])} g/L à jeun ou avant repas (proches du seuil bas).",
                               [m["id"] for m in limite_basse]))

    if profil.risque_hypo and any(m["moment"] == "a_jeun" and niveau_hypo(m["mg"]) > 0 for m in fen) \
            and not any(est_nocturne(m) for m in fen):
        obs.append(Observation("trou_nuit", "info",
                               "Des valeurs basses apparaissent à jeun, mais le carnet ne contient aucune mesure de nuit (0 h – 5 h).",
                               []))

    coucher_bas = [m for m in fen if m["moment"] == "coucher" and 70 <= m["mg"] < 120]
    if profil.risque_hypo and len(coucher_bas) >= 2:
        obs.append(Observation("coucher_bas", "a_discuter",
                               f"{len(coucher_bas)} valeur(s) au coucher entre 0,70 et 1,20 g/L : un seuil "
                               "de collation au coucher se fixe avec le médecin pour chaque patient (en général 1,20 g/L).",
                               [m["id"] for m in coucher_bas]))

    # ÉTAPE 3 — Les valeurs très hautes
    tres_hautes = [m for m in fen if m["mg"] >= 300]
    hautes = [m for m in fen if 250 <= m["mg"] < 300]
    if tres_hautes:
        obs.append(Observation("tres_hautes", "important",
                               f"{len(tres_hautes)} valeur(s) à 3,00 g/L ou plus (maximum {g(max(m['mg'] for m in tres_hautes))} g/L).",
                               [m["id"] for m in tres_hautes]))
    elif len(hautes) >= 2:
        obs.append(Observation("hautes_repetees", "a_discuter",
                               f"{len(hautes)} valeurs entre 2,50 et 3,00 g/L.", [m["id"] for m in hautes]))

    # ÉTAPE 4 — Les valeurs « de base » (réveil / avant repas) contre l'objectif
    cmin, cmax = profil.cible_a_jeun
    for moment, code in (("a_jeun", "a_jeun_haut"), ("avant_repas", "avant_repas_haut")):
        sel = [m for m in fen if m["moment"] == moment]
        if len(sel) >= 4 and not profil.grossesse:
            hors = [m for m in sel if m["mg"] > cmax]
            if len(hors) / len(sel) >= 0.5:
                obs.append(Observation(code, "a_discuter",
                                       f"{len(hors)} mesure(s) sur {len(sel)} {LIBELLE_MOMENT[moment]} dépassent {g(cmax)} g/L "
                                       f"(médiane {g(median(m['mg'] for m in sel))} g/L).", [m["id"] for m in hors]))

    # ÉTAPE 5 — Après les repas
    ap = [m for m in fen if m["moment"] == "apres_repas"]
    if len(ap) >= 4 and not profil.grossesse:
        hors = [m for m in ap if m["mg"] > profil.cible_apres_repas_max]
        if len(hors) / len(ap) >= 0.5:
            obs.append(Observation("apres_repas_haut", "a_discuter",
                                   f"{len(hors)} mesure(s) sur {len(ap)} après un repas dépassent {g(profil.cible_apres_repas_max)} g/L "
                                   f"(médiane {g(median(m['mg'] for m in ap))} g/L ; mesures supposées prises 90 à 120 minutes après le repas).",
                                   [m["id"] for m in hors]))

    # ÉTAPE 6 — Stabilité et vue d'ensemble
    if len(fen) >= 10:
        vals = [m["mg"] for m in fen]
        cv = pstdev(vals) / mean(vals) * 100
        if cv > 36:
            obs.append(Observation("variabilite", "a_discuter",
                                   f"Les valeurs varient beaucoup (écart relatif {cv:.0f} %, repère de consensus international : 36 %). "
                                   "Indicatif : mesures ponctuelles.", [m["id"] for m in fen]))
        dans = [v for v in vals if 70 <= v <= 180]
        obs.append(Observation("plage", "info",
                               f"{round(100 * len(dans) / len(vals))} % des mesures entre 0,70 et 1,80 g/L "
                               "(indicatif : mesures ponctuelles, pas un temps dans la cible mesuré par capteur).", []))

    recentes = [m for m in fen if m["date"] > maintenant - timedelta(days=7)]
    anciennes = [m for m in fen if m["date"] <= maintenant - timedelta(days=7)]
    if len(recentes) >= 5 and len(anciennes) >= 5:
        a, r = mean(m["mg"] for m in anciennes), mean(m["mg"] for m in recentes)
        if abs(r - a) / a >= 0.15:
            sens = "plus élevée" if r > a else "plus basse"
            obs.append(Observation("tendance", "info",
                                   f"Moyenne des 7 derniers jours {sens} que la semaine d'avant ({g(r)} contre {g(a)} g/L).", []))

    # ÉTAPE 7 — Contexte déclaré
    if any("jeune" in set(m.get("contexte", ())) for m in fen):
        obs.append(Observation("jeune", "info",
                               "Une période de jeûne est notée dans le carnet : à signaler au médecin pour l'adaptation du suivi."
                               + (" Sous insuline ou sulfamides, le jeûne de Ramadan ne se décide pas sans avis médical préalable."
                                  if profil.risque_hypo else ""), []))

    return sorted(obs, key=lambda o: ORDRE[o.gravite])

"""Messages d'encouragement FIXES, écrits par l'équipe, jamais générés par l'IA. Ils ne promettent rien sur la santé
et ne culpabilisent jamais. Au plus un par jour. Le texte en tunisien est à relire par l'équipe ; pour les patients qui
lisent mal, il pourra être enregistré par une voix humaine. « valide_par » : à remplir après relecture."""
from datetime import date, timedelta

from plan import COLONNES, Plan, cle_prise, colonne_de, jours_du_cycle

MESSAGES = {
    "premiere_mesure": {
        "fr": "Première mesure enregistrée. Bravo, c'est le premier pas.",
        "tn": "أول قيسة تسجّلت. برافو عليك، هاذي أول خطوة.",
    },
    "cycle_complet": {
        "fr": "Vos mesures pour le contrôle sont complètes. Votre médecin aura tout ce qu'il lui faut. Bravo !",
        "tn": "كمّلت القيسات متاع الكونترول. الطبيب باش يلقى كل شي حاضر. يعطيك الصحة!",
    },
    "cycle_merci": {
        "fr": "Merci pour vos mesures de ces derniers jours. Chacune aide votre médecin.",
        "tn": "يعطيك الصحة على القيسات متاع الأيامات اللي فاتت. كل قيسة تعاون الطبيب.",
    },
    "semaine_prises": {
        "fr": "Sept jours de traitement confirmés. Continuez comme ça : vous prenez soin de vous.",
        "tn": "سبعة أيام والدواء مأكّد. واصل هكّا، راك تتلهّى بصحتك.",
    },
    "retour": {
        "fr": "Content de vous revoir. Une mesure aujourd'hui, c'est déjà bien.",
        "tn": "مرحبا بيك من جديد. قيسة اليوم، هاذي حاجة باهية.",
    },
    "veille_controle": {
        "fr": "Demain, c'est votre contrôle. Votre carnet est prêt à être montré au médecin.",
        "tn": "غدوة الكونترول متاعك. الكرني حاضر باش توريه للطبيب.",
    },
}
VALIDE_PAR = "à compléter (relecture de l'équipe et du référent médical)"


def choisir(plan: Plan, jour: date, mesures, prises_faites: dict):
    """Retourne au plus un code de message pour ce jour, ou None. Règles simples, vérifiables, sans reproche."""
    du_jour = [m for m in mesures if m["date"].date() == jour]
    avant = [m for m in mesures if m["date"].date() < jour]
    if du_jour and not avant:
        return "premiere_mesure"
    controle = plan.prochain_controle(jour) if plan else None
    cycle = jours_du_cycle(plan, controle) if plan else []
    if cycle and jour == cycle[-1]:
        jours = set(cycle)
        cases = {(m["date"].date(), colonne_de(m)) for m in mesures if m["date"].date() in jours and colonne_de(m)}
        if len(cases) == len(cycle) * len(COLONNES):
            return "cycle_complet"
        if cases:
            return "cycle_merci"
    if du_jour and avant and (jour - max(m["date"].date() for m in avant)).days >= 7:
        return "retour"
    if controle is not None and (controle - jour).days == 1:
        return "veille_controle"
    if plan and plan.prises and plan.depuis and (jour - plan.depuis).days % 7 == 6:   # une fois par semaine pleine
        semaine = [jour - timedelta(days=k) for k in range(7)]
        if (not plan.depuis or semaine[-1] >= plan.depuis) and all(
                prises_faites.get(cle_prise(p.code, j, h)) == "pris" for j in semaine for p in plan.prises for h in p.heures):
            return "semaine_prises"
    return None

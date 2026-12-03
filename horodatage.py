"""Heure d'une mesure : l'horloge du lecteur est souvent déréglée, on ne lui fait donc jamais confiance seule.
Règle : le patient confirme. Par défaut : l'heure du téléphone au moment de la photo."""
import re
from datetime import datetime, timedelta

TOLERANCE_MIN = 30


def choisir_horodatage(heure_lecteur, heure_telephone, tolerance_min=TOLERANCE_MIN):
    """Retourne (datetime, source, a_confirmer, propositions)."""
    if heure_lecteur is None:
        return heure_telephone, "telephone", False, []
    if heure_lecteur > heure_telephone + timedelta(minutes=5):      # dans le futur : horloge forcément fausse
        return heure_telephone, "telephone", False, []
    ecart = abs((heure_telephone - heure_lecteur).total_seconds()) / 60
    if ecart <= tolerance_min:
        return heure_lecteur, "lecteur", False, []
    # écart notable : soit l'horloge est fausse, soit la photo montre une mesure en mémoire. Le patient tranche.
    return heure_telephone, "telephone", True, [heure_telephone, heure_lecteur]


def interpreter_date_lecteur(brut: str, heure_telephone: datetime, max_jours=90):
    """brut : texte lu sur l'écran, ex. '11/10 07:42'. Ambigu entre jj/mm et mm/jj.
    Retourne (liste de datetimes plausibles). 0 → on ignore, 1 → ok, 2 → on demande au patient."""
    m = re.search(r"(\d{1,2})[/.\-](\d{1,2})\s+(\d{1,2}):(\d{2})", brut or "")
    if not m:
        return []
    a, b, hh, mi = (int(x) for x in m.groups())
    plausibles = []
    for jour, mois in {(a, b), (b, a)}:                  # jj/mm puis mm/jj
        for annee in (heure_telephone.year, heure_telephone.year - 1):
            try:
                cand = datetime(annee, mois, jour, hh, mi)
            except ValueError:
                continue
            if timedelta(minutes=-5) <= heure_telephone - cand <= timedelta(days=max_jours):
                plausibles.append(cand)
                break
    return sorted(set(plausibles))

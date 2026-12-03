"""« Mon suivi » : rappel des examens du programme de surveillance du diabétique (dates saisies par le patient ou le médecin).
Aucune interprétation de résultat : seulement « date du dernier examen » et « à prévoir » si l'intervalle est dépassé.
Rythmes usuels de surveillance (consultations trimestrielles, bilan annuel : œil, rein, lipides, cœur ; examen des pieds
au moins annuel ; HbA1c tous les 3 à 4 mois), à faire valider par un médecin. Quand deux rythmes se présentent
(bilan lipidique et clairance de la créatinine : 12 ou 6 mois), on retient le plus long (rappel moins fréquent) : le médecin garde la main."""
from datetime import date

# code -> (libellé, intervalle en jours, rythme affiché, pour qui)
ELEMENTS = {
    "hba1c":      ("Hémoglobine glyquée (HbA1c)", 120, "tous les 3 à 4 mois", None),
    "fond_oeil":  ("Examen du fond d'œil", 365, "au moins une fois par an", None),
    "rein":       ("Rein : albumine/créatinine urinaire et créatinine", 365, "au moins une fois par an", None),
    "lipides":    ("Bilan lipidique", 365, "au moins une fois par an", None),
    "ecg":        ("Exploration cardiovasculaire (ECG)", 365, "au moins une fois par an", None),
    "pieds":      ("Examen des pieds", 365, "au moins une fois par an", None),
    "auto_immun": ("Dépistage des maladies auto-immunes (thyroïde, etc.)", 730, "tous les 1 à 2 ans", "type1"),
}


def etat_suivi(dates: dict, type_diabete=None, aujourdhui=None):
    """dates : {code: date}. Retourne une liste triée : à prévoir d'abord, puis à renseigner, puis à jour."""
    aujourdhui = aujourdhui or date.today()
    lignes = []
    for code, (libelle, intervalle, rythme, pour) in ELEMENTS.items():
        if pour and pour != type_diabete:
            continue
        d = dates.get(code)
        if d is None:
            statut, jours = "a_renseigner", None
        else:
            jours = (aujourdhui - d).days
            statut = "a_prevoir" if jours > intervalle else "a_jour"
        lignes.append({"code": code, "libelle": libelle, "rythme": rythme,
                       "dernier": d.isoformat() if d else None, "jours": jours, "statut": statut})
    ordre = {"a_prevoir": 0, "a_renseigner": 1, "a_jour": 2}
    return sorted(lignes, key=lambda x: ordre[x["statut"]])

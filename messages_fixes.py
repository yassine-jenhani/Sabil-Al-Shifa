# messages_fixes.py : textes FIXES, écrits à l'avance et relus par un humain. Jamais générés par l'IA.
# Avant la démo : faire relire par le référent santé (pharmacien ou médecin), remplir "valide_par", et confirmer
# le numéro d'urgence. Chaque texte indique son motif ; aucun ne donne de dose ni ne modifie un traitement.
SAMU = "appelez un proche ou le SAMU (190)"   # numéro à confirmer avec le référent santé

# Resucrage : 15 à 20 g de sucre, contrôle 15 min après, puis sucre lent (règle usuelle, à faire valider par le référent santé).
RESUCRAGE = ("Resucrez-vous tout de suite avec 15 à 20 g de sucre : 3 à 4 morceaux de sucre, ou un verre de jus ou de "
             "soda (environ 120 ml), ou une cuillère à soupe de miel. Refaites une mesure 15 minutes plus tard ; "
             "si elle est encore basse, recommencez. Quand elle est remontée, mangez un aliment qui tient "
             "(pain, pâtes).")
MOTIF_HYPO = "hypoglycémie : niveau 1 sous 0,70 g/L, niveau 2 sous 0,54 g/L (définitions de l'ADA, Standards of Care 2026, section 6)"

MESSAGES = {
    "hypo": {
        "texte": f"Votre glycémie est basse (sous 0,70 g/L). {RESUCRAGE} Si vous vous sentez confus ou très mal, {SAMU}.",
        "motif": MOTIF_HYPO, "valide_par": "à compléter (nom, date)",
    },
    "hypo_tres_basse": {
        "texte": (f"Votre glycémie est très basse (sous 0,54 g/L). {RESUCRAGE} Ne restez pas seul(e) : prévenez un "
                  f"proche. Si vous vous sentez confus, si vous ne pouvez pas avaler ou si vous perdez connaissance, "
                  f"{SAMU}."),
        "motif": MOTIF_HYPO, "valide_par": "à compléter",
    },
    "hypo_action_prolongee": {
        "texte": ("Avec vos comprimés, cette baisse peut revenir plusieurs heures plus tard, même après un resucrage : "
                  "refaites une mesure dans les heures qui suivent et prévenez votre médecin aujourd'hui."),
        "motif": "hypoglycémie sous sulfamides : action prolongée, récidive possible",
        "valide_par": "à compléter",
    },
    "hypo_aide": {
        "texte": "Vous avez eu besoin d'aide pour cette hypoglycémie : prévenez votre médecin aujourd'hui.",
        "motif": "hypoglycémie sévère : l'aide d'un tiers a été nécessaire",
        "valide_par": "à compléter",
    },
    "symptomes": {
        "texte": ("Vous signalez des signes qui peuvent évoquer une hypoglycémie. Cette mesure n'est pas basse, mais "
                  "une glycémie peut baisser vite : si les signes continuent, refaites une mesure et, si elle passe "
                  f"sous 0,70 g/L, resucrez-vous. Si vous vous sentez confus ou très mal, {SAMU}."),
        "motif": "signes évocateurs d'hypoglycémie (adrénergiques et neuroglucopéniques)",
        "valide_par": "à compléter",
    },
    "tres_haute": {
        # Révisé après l'entretien avec le référent médical (2 déc.) : ce n'est pas le chiffre seul qui décide, ce sont
        # les signes. Signes de gravité -> urgences directement (pas « appeler son médecin »).
        "texte": ("Votre valeur est très élevée (3,00 g/L ou plus). Si vous respirez mal, si vous vomissez, avez mal "
                  "au ventre, transpirez beaucoup, êtes très fatigué(e) ou si votre état s'aggrave : allez aux urgences "
                  f"tout de suite ou {SAMU}. Sinon, notez ce qui s'est passé (repas, oubli de traitement, maladie) et "
                  "refaites une mesure plus tard ; si vos valeurs restent élevées, parlez-en à votre médecin."),
        "motif": "valeur très élevée : l'orientation dépend des signes de gravité (avis du référent médical, 2 déc. 2026)",
        "valide_par": "à compléter",
    },
    "haute_insuline": {
        "texte": ("Votre glycémie dépasse 2,50 g/L. Avec de l'insuline, on recherche des corps cétoniques dans les urines "
                  "(bandelette) à partir de ce seuil : faites-le si vous avez des bandelettes. Si le test est positif, "
                  "si vous vomissez, avez mal au ventre ou respirez vite, contactez votre médecin tout de suite ou "
                  f"allez aux urgences ({SAMU} si vous vous sentez très mal)."),
        "motif": "recherche de cétonurie sous insuline lorsque la glycémie dépasse 2,5 g/L",
        "valide_par": "à compléter",
    },
    "lecteur_hi": {
        "texte": ("Le lecteur affiche HI : votre glycémie est trop haute pour être mesurée. Contactez votre médecin tout "
                  "de suite ou allez aux urgences. Si vous avez des vomissements, une respiration rapide, une grande "
                  f"fatigue ou de la confusion, {SAMU}."),
        "motif": "hyperglycémie majeure : avis médical urgent possible",
        "valide_par": "à compléter",
    },
    "lecteur_lo": {
        "texte": (f"Le lecteur affiche LO : votre glycémie est trop basse pour être mesurée. {RESUCRAGE} Ne restez pas "
                  f"seul(e). Si vous vous sentez confus ou très mal, {SAMU}."),
        "motif": MOTIF_HYPO, "valide_par": "à compléter",
    },
    "malade": {
        "texte": ("Vous êtes malade : appelez votre médecin ou votre pharmacien aujourd'hui. Demandez-lui quoi faire de "
                  "vos médicaments (certains doivent parfois être suspendus ; l'insuline ne doit pas être arrêtée "
                  "sans avis)."),
        "motif": "maladie aiguë : avis du médecin sur les médicaments (metformine, gliflozines)",
        "valide_par": "à compléter",
    },
    "traitement": {
        "texte": ("Je ne peux pas vous conseiller sur les doses ni sur votre traitement. Seul votre médecin "
                  "peut le faire. Votre question est ajoutée à votre prochaine synthèse."),
        "motif": "Cahier des charges HackNHeal : pas de prescription ni d'ajustement de traitement",
        "valide_par": "à compléter",
    },
}


def alertes_pour(mg, contexte, traitements=()):
    """Retourne la liste des textes fixes à afficher, la sécurité d'abord. mg en mg/dL, contexte = codes,
    traitements = ensemble du profil (« insuline », « sulfamides »...). Aucun texte n'est généré par l'IA."""
    from regles import niveau_hypo
    out = []
    niveau = niveau_hypo(mg)
    if niveau == 2:
        out.append(MESSAGES["hypo_tres_basse"]["texte"])
    elif niveau == 1:
        out.append(MESSAGES["hypo"]["texte"])
    elif "tremblements_sueurs" in contexte:
        out.append(MESSAGES["symptomes"]["texte"])
    if niveau > 0 and "sulfamides" in set(traitements):
        out.append(MESSAGES["hypo_action_prolongee"]["texte"])
    if niveau > 0 and "aide_tierce" in contexte:
        out.append(MESSAGES["hypo_aide"]["texte"])
    if mg >= 300:
        out.append(MESSAGES["tres_haute"]["texte"])
    elif mg >= 250 and "insuline" in set(traitements):
        out.append(MESSAGES["haute_insuline"]["texte"])
    if "malade" in contexte:
        out.append(MESSAGES["malade"]["texte"])
    if "question_medecin" in contexte:
        out.append(MESSAGES["traitement"]["texte"])
    return out


def alertes_lecteur(hors_plage):
    """Valeur « LO » ou « HI » lue sur l'écran : message fixe immédiat, avant toute autre étape."""
    return {"LO": [MESSAGES["lecteur_lo"]["texte"]], "HI": [MESSAGES["lecteur_hi"]["texte"]]}.get(hors_plage, [])


def texte_hypo_aidant(prenom, heure, g_l):
    """Message FIXE pour l'aidant après une valeur basse. Conduite décrite par le référent médical (2 déc. 2026) :
    conscient -> sucre rapide puis aliment qui tient ; inconscient -> rien par la bouche (fausse route), secours."""
    valeur = f"{g_l:.2f}".replace(".", ",")
    return (f"{prenom} a noté une glycémie basse à {heure} ({valeur} g/L). Appelez-le ou passez le voir. "
            "S'il est conscient, il doit prendre du sucre rapide (sucre, jus), puis un aliment qui tient (pain) pour que "
            "le sucre ne rebaisse pas. S'il ne répond pas, est inconscient ou ne peut pas avaler : ne lui donnez rien à "
            "boire ni à manger, et appelez immédiatement le SAMU (190).")


MOTIF_HYPO_AIDANT = "conduite à tenir pour l'aidant (avis du référent médical, 2 déc. 2026) ; numéro d'urgence à confirmer"


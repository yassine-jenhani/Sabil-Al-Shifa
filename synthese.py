"""Synthèse de 5 phrases pour le médecin. L'IA reformule des FAITS déjà calculés ; tout nombre absent des faits la fait rejeter."""
import json
import re

import lecture

CONSIGNE = """Tu rédiges une synthèse pour un médecin, en français, à partir UNIQUEMENT des faits JSON ci-dessous.
Règles :
- 5 phrases maximum, factuelles, sans interprétation médicale, sans conseil, sans diagnostic.
- N'utilise que des nombres présents dans les faits.
- Termine chaque phrase par les identifiants des mesures concernées entre crochets, par exemple [m12, m15].
Faits : {faits}"""


def nombres(texte):
    texte = re.sub(r"\[[^\]]*\]", " ", texte)  # on retire les références [m12, m15]
    return {float(n.replace(",", ".")) for n in re.findall(r"\d+(?:[.,]\d+)?", texte)}


def chiffres_ok(texte, faits):
    """Vrai si chaque nombre écrit dans la synthèse existe dans les faits (contrôle anti-invention)."""
    autorises = nombres(json.dumps(faits, ensure_ascii=False, default=str))
    return nombres(texte) <= autorises


def rediger_synthese(faits, essais=2, appeler=None):
    """appeler(prompt) -> texte. Par défaut : le modèle Gemini. Retourne None si aucun essai ne passe le contrôle."""
    donnees = json.dumps(faits, ensure_ascii=False, default=str)
    if appeler is None:
        def appeler(prompt):
            return lecture.client().models.generate_content(model=lecture.MODELE, contents=prompt).text
    for _ in range(essais):
        try:
            texte = appeler(CONSIGNE.format(faits=donnees)).strip()
        except Exception:
            return None
        if chiffres_ok(texte, faits):
            return texte
    return None  # l'app n'affiche alors que les observations brutes, sans texte généré

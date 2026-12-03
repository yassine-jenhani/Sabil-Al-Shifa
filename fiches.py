"""Idée 3 : le patient pose une question ; Shifa AI répond UNIQUEMENT avec une fiche écrite à l'avance et relue.
L'IA ne fait que CHOISIR la fiche (schéma imposé) ; elle n'écrit jamais la réponse. Un filtre Python refuse avant tout
appel les questions sur les doses, les changements de traitement ou le diagnostic. Sans fiche adaptée, Shifa AI le dit
et propose d'ajouter la question au rapport du médecin. Si le modèle ne répond pas, un repli par mots-clés prend le
relais (et le dit). Les fiches sont à faire relire par un médecin : « valide_par » à compléter."""
import json
import logging
import re
import unicodedata
from typing import Literal

from pydantic import BaseModel, Field

import lecture as lect
from messages_fixes import SAMU

from pathlib import Path

journal = logging.getLogger("daftari")
A_RELIRE = "à compléter (relecture par un médecin)"
FICHIER_RELECTURE = Path(__file__).with_name("fiches_relecture.json")


def relectures():
    """{code: "Relue par X, le JJ/MM/AAAA"} pour les fiches dont la relecture est notée dans fiches_relecture.json."""
    try:
        brut = json.loads(FICHIER_RELECTURE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {c: f"{v['relu_par']}, le {v['date']}" for c, v in brut.items()
            if c in FICHES and v.get("relu_par", "").strip() and v.get("date", "").strip()}

FICHES = {
    "sucre_bas": ("Sucre bas, malaise",
                  "Si votre sucre est bas ou si vous avez un malaise (sueurs, tremblements, faiblesse) : prenez tout de suite "
                  "du sucre rapide (3 à 4 morceaux de sucre, ou un verre de jus), puis un aliment qui tient (pain) pour que le "
                  "sucre ne rebaisse pas. Refaites une mesure 15 minutes plus tard. Si la personne ne répond pas ou ne peut "
                  f"pas avaler : ne lui donnez rien par la bouche et {SAMU.replace('appelez un proche ou', 'appelez')}."),
    "oubli_traitement": ("Oubli d'un médicament",
                         "Si vous avez oublié une prise, ne prenez pas une double dose pour rattraper. Appelez votre médecin "
                         "ou votre pharmacien pour savoir quoi faire avec votre médicament. Notez l'oubli dans Shifa AI : "
                         "votre médecin le verra au contrôle."),
    "ramadan": ("Jeûne du Ramadan",
                "Le jeûne du Ramadan se décide avec votre médecin, avant le Ramadan. Il peut l'autoriser si votre diabète "
                "est équilibré, ou vous le déconseiller pour votre santé. Ne jeûnez pas sans son avis. La décision notée "
                "par votre médecin se trouve dans « Mon plan »."),
    "repas": ("Repas",
              "Prenez vos repas à heures régulières. Sous insuline ou sous certains comprimés, ne sautez pas de repas : le "
              "sucre peut baisser. Pour savoir quoi manger, demandez à votre médecin ou à un diététicien un conseil adapté "
              "à vous."),
    "sport": ("Sport, marche",
              "Bouger vous fait du bien, la marche compte. Sous insuline ou sous certains comprimés, ayez toujours du sucre "
              "sur vous, et mesurez votre glycémie si vous ne vous sentez pas bien pendant ou après l'effort. Demandez à "
              "votre médecin quel effort vous convient."),
    "pieds": ("Pieds",
              "Regardez vos pieds chaque jour, ou demandez à un proche de le faire. Une plaie, une ampoule ou une rougeur "
              "qui ne guérit pas : montrez-la vite à votre médecin. Le diabète peut diminuer la sensation de douleur."),
    "mesure": ("Bien mesurer",
               "Lavez-vous les mains à l'eau et séchez-les, piquez le côté du bout du doigt, puis photographiez l'écran du "
               "lecteur avec Shifa AI. Si la valeur vous paraît bizarre, relavez-vous les mains et refaites la mesure."),
    "injection": ("Où piquer l'insuline",
                  "Changez d'endroit à chaque injection (ventre, cuisses, bras ou fesses, comme on vous l'a montré), en vous "
                  "éloignant d'au moins un travers de doigt de la piqûre précédente. Ne piquez pas dans une boule ou une zone "
                  "dure : l'insuline y passe mal et le sucre peut varier sans raison. Si vous voyez une boule, montrez-la à "
                  "votre médecin."),
    "conservation": ("Conserver l'insuline",
                     "Le stylo ou le flacon en cours se garde à température ambiante, à l'abri du soleil et de la chaleur. Les "
                     "réserves se gardent au réfrigérateur, jamais au congélateur. Une insuline qui a gelé, trop chauffé ou "
                     "changé d'aspect ne doit pas être utilisée : demandez à votre pharmacien. La notice indique combien de "
                     "temps elle se garde après ouverture."),
    "controle": ("Le contrôle",
                 "Les trois jours avant votre contrôle, Shifa AI vous rappelle 5 mesures par jour, puis vous pose quelques "
                 "questions la veille. Le jour du contrôle, montrez votre rapport Shifa AI au médecin et apportez votre lecteur."),
}
CODES = tuple(FICHES)

REFUS = ("Je ne peux pas répondre aux questions sur les doses, les changements de traitement ou le diagnostic : seul votre "
         "médecin le peut. Voulez-vous ajouter votre question au rapport de votre médecin ?")
NON_RELUE = ("Une fiche existe pour cette question, mais elle n'a pas encore été relue par un médecin : Shifa AI ne "
             "l'affiche pas. Voulez-vous ajouter votre question au rapport de votre médecin ?")
SANS_FICHE = ("Je n'ai pas de fiche relue pour cette question, et je ne réponds jamais sans fiche. Voulez-vous l'ajouter "
              "au rapport de votre médecin ?")

# Filet de sécurité en Python, avant tout appel au modèle.
INTERDITS = re.compile(r"\b(dose|doses|unite|unites|combien d insuline|augmenter|diminuer|arreter|changer de traitement|"
                       r"changer mon traitement|diagnostic|est ce que j ai|suis je|gueri|guerir|remplacer|"
                       r"دوزة|الدوزة|دوزه|الدوزه|نزيد في|ننقص|نقص في|نحبس|نبطل|نوقف|dosa)\b")
MOTS = {  # repli si le modèle est indisponible
    "sucre_bas": ["bas", "malaise", "hypo", "sueur", "tremble", "tombe", "طاح", "داخ"],
    "oubli_traitement": ["oubli", "oublie", "rate", "نسيت"],
    "ramadan": ["ramadan", "jeune", "jeuner", "صيام", "رمضان", "نصوم"],
    "repas": ["manger", "repas", "pain", "sucre dans", "fruit", "datte", "diner", "dejeuner", "ماكلة", "ناكل", "تمر"],
    "sport": ["sport", "marche", "marcher", "effort", "رياضة", "نمشي"],
    "pieds": ["pied", "pieds", "plaie", "ساق", "ساقي"],
    "mesure": ["mesurer", "mesure", "piquer le doigt", "lecteur", "نقيس"],
    "controle": ["controle", "rendez", "consultation", "كونترول"],
    "injection": ["piquer", "endroit", "boule", "injection", "نزرق", "زريقة"],
    "conservation": ["conserver", "frigo", "refrigerateur", "chaleur", "garder", "stylo", "voiture", "en ete", "فريجيدار", "الثلاجة"],
}


class ChoixFiche(BaseModel):
    fiche: Literal[CODES + ("aucune",)] = Field(description="La fiche qui répond à la question, ou 'aucune' si aucune ne "
                                                            "répond exactement. Ne force jamais un choix.")


def _norm(t):
    t = unicodedata.normalize("NFD", (t or "").lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^\w ]", " ", t)


def choisir_modele(question: str) -> ChoixFiche:
    from google.genai import types
    sommaire = "; ".join(f"{k} = {v[0]}" for k, v in FICHES.items())
    rep = lect.client().models.generate_content(
        model=lect.MODELE,
        contents=f"Question d'un patient diabétique (tunisien ou français) : {question}\nFiches disponibles : {sommaire}",
        config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=ChoixFiche))
    return ChoixFiche.model_validate_json(rep.text)


def par_mots_cles(question: str):
    q = _norm(question)
    for code, mots in MOTS.items():
        if any(m in q for m in mots):
            return code
    return "aucune"


def repondre(question: str, choisir=choisir_modele, exiger_relecture=False):
    """-> réponse affichable. L'IA choisit une fiche ; le texte vient toujours de FICHES."""
    if INTERDITS.search(_norm(question)):
        return {"refus": True, "fiche": None, "texte": REFUS, "proposer_ajout": True, "methode": "filtre"}
    try:
        code, methode = choisir(question).fiche, "ia"
    except Exception:
        journal.exception("Choix de fiche échoué : repli par mots-clés")
        code, methode = par_mots_cles(question), "mots_cles"
    if code == "aucune":
        return {"refus": False, "fiche": None, "texte": SANS_FICHE, "proposer_ajout": True, "methode": methode}
    relues = relectures()
    if exiger_relecture and code not in relues:
        return {"refus": False, "fiche": None, "non_relue": code, "texte": NON_RELUE, "proposer_ajout": True, "methode": methode}
    titre, texte = FICHES[code]
    return {"refus": False, "fiche": code, "titre": titre, "texte": texte, "valide_par": relues.get(code, A_RELIRE),
            "proposer_ajout": False, "methode": methode}

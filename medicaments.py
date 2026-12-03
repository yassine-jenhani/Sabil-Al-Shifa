"""Nom de médicament -> classe -> traitements du profil. Table DÉTERMINISTE (aucune IA), construite à partir
des noms commerciaux courants de médicaments du diabète commercialisés en Tunisie.
Pourquoi : un patient ne connaît pas la « classe » de son comprimé, mais il lit le nom sur la boîte.
À faire relire par le pharmacien (noms, présentations, nouveautés). Un nom inconnu n'est JAMAIS deviné : on le signale."""
import re
import unicodedata

# classe -> (libellé affiché, traitements du profil déclenchés)
CLASSES = {
    "insuline": ("insuline", {"insuline"}),
    "sulfamide": ("sulfamide hypoglycémiant (insulinosécréteur)", {"sulfamides"}),
    "glinide": ("glinide (insulinosécréteur)", {"sulfamides"}),
    "metformine": ("metformine", {"autres_comprimes"}),
    "gliptine": ("gliptine (inhibiteur de la DPP-4)", {"autres_comprimes"}),
    "glp1": ("analogue du GLP-1 (injectable)", {"autres_comprimes"}),
    "sglt2": ("gliflozine (inhibiteur du SGLT-2)", {"autres_comprimes"}),
    "acarbose": ("inhibiteur des alpha-glucosidases", {"autres_comprimes"}),
    "metformine+sulfamide": ("association metformine + sulfamide", {"sulfamides", "autres_comprimes"}),
    "metformine+gliptine": ("association metformine + gliptine", {"autres_comprimes"}),
}

NOMS = {
    "insuline": ["insuline", "actrapid", "insuman", "insulatard", "mixtard", "novorapid", "apidra", "lantus", "glargen",
                 "toujeo", "levemir", "tresiba", "novomix", "ryzodeg", "humalog"],
    "sulfamide": ["amarel", "amaryl", "glimid", "monorel", "diabirel", "irys", "glitra", "glimepiride", "diamicron",
                  "diamezid", "gliclazide", "daonil", "diabenil", "glibenclamide", "sucrazide", "glipizide",
                  "glurenor", "gliquidone"],
    "glinide": ["novonorm", "repaglinide"],
    "metformine": ["metformine", "glucophage", "metforal", "diaformine", "formidiab", "mefor", "diabiphage", "stagid"],
    "gliptine": ["januvia", "galvus", "onglyza", "trajenta", "sitagliptine", "vildagliptine", "saxagliptine",
                 "linagliptine"],
    "glp1": ["byetta", "victoza", "exenatide", "liraglutide"],
    "sglt2": ["jardiance", "forxiga", "empagliflozine", "dapagliflozine"],
    "acarbose": ["glucor", "glufix", "acarbose"],
    "metformine+sulfamide": ["glucovance"],
    "metformine+gliptine": ["janumet", "galvumet", "vildamet"],
}
INDEX = {nom: classe for classe, noms in NOMS.items() for nom in noms}


def _normaliser(texte: str) -> list[str]:
    t = unicodedata.normalize("NFKD", texte).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"\d+([.,]\d+)?\s*(mg|ui|u|g|ml|%|mcg)?", " ", t)          # doses : ignorées
    return [x for x in re.split(r"[^a-z]+", t) if len(x) >= 3]


def classer(nom: str):
    """Retourne la classe (clé de CLASSES) ou None. Un mot du nom doit correspondre EXACTEMENT à un nom connu."""
    for mot in _normaliser(nom):
        if mot in INDEX:
            return INDEX[mot]
    return None


def profil_depuis_noms(noms):
    """-> (traitements du profil, reconnus [(nom, libellé)], inconnus [nom]). À faire confirmer par le patient."""
    traitements, reconnus, inconnus = set(), [], []
    for nom in noms:
        classe = classer(nom)
        if classe is None:
            inconnus.append(nom)
        else:
            libelle, flags = CLASSES[classe]
            traitements |= flags
            reconnus.append((nom, libelle))
    return traitements, reconnus, inconnus

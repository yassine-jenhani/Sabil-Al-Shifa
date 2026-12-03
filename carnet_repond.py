"""« Le carnet qui répond » : le médecin pose une question, l'IA la COMPREND, Python CALCULE, un modèle de phrase RÉPOND.
L'IA ne voit jamais les mesures et n'écrit jamais la réponse."""
import logging
import re
import unicodedata
from datetime import datetime, timedelta
from statistics import mean
from typing import Literal, Optional

from pydantic import BaseModel, Field

from regles import niveau_hypo

Moment = Literal["a_jeun", "avant_repas", "apres_repas", "coucher", "nuit"]
LIBELLE = {"a_jeun": "à jeun", "avant_repas": "avant les repas", "apres_repas": "après les repas",
           "coucher": "au coucher", "nuit": "la nuit"}
HORS_PERIMETRE = ("Je ne peux répondre qu'à des questions chiffrées sur le carnet "
                  "(moyenne, minimum, maximum, nombre de valeurs basses, liste de mesures, comparaison de deux semaines). "
                  "Pour toute interprétation ou décision, c'est à vous, médecin, d'en juger.")


class Question(BaseModel):
    """Schéma que le modèle doit remplir. Il ne peut rien produire d'autre."""
    intention: Literal["moyenne", "minimum", "maximum", "compter_hypos", "compter_hors_cible",
                       "lister", "comparer_semaines", "hors_perimetre"] = Field(
        description="Ce que la personne veut calculer. 'hors_perimetre' pour toute question qui demande un avis, "
                    "une cause, une dose, un diagnostic, une prédiction ou un conseil.")
    moment: Optional[Moment] = Field(None, description="Moment de la journée visé, seulement s'il est cité.")
    jours: int = Field(14, ge=1, le=90, description="Nombre de jours en arrière ; 14 si non précisé.")
    contexte: Optional[Literal["repas_saute", "activite", "malade", "jeune"]] = Field(
        None, description="Contexte noté, seulement s'il est cité.")


# Filet de sécurité en Python : ne dépend pas du modèle. Ces mots coupent court avant tout appel à l'IA.
INTERDITS = re.compile(r"\b(dose|doses|unite|unites d insuline|augmenter|diminuer|baisser|arreter|diagnostic|diagnostiquer|"
                       r"grave|dangereux|pourquoi|dois je|faut il|devrait|medicament|ordonnance|traitement|predire|"
                       r"prevoir|demain|risque|cause|maladie)\b")


def normaliser(t):
    t = unicodedata.normalize("NFD", t.lower())
    t = "".join(c for c in t if unicodedata.category(c) != "Mn")
    return re.sub(r"[^a-z0-9 ]", " ", t).replace("  ", " ")


def comprendre(texte, appeler_modele):
    """appeler_modele(texte) -> Question (sortie structurée du modèle). Toute erreur → hors périmètre."""
    if INTERDITS.search(normaliser(texte)):
        return Question(intention="hors_perimetre")
    try:
        q = appeler_modele(texte)
        return q if isinstance(q, Question) else Question.model_validate(q)
    except Exception:
        logging.getLogger("daftari").exception("Compréhension de la question échouée")
        return Question(intention="hors_perimetre")


def _sel(q, mesures, maintenant):
    debut = maintenant - timedelta(days=q.jours)
    sel = [m for m in mesures if debut <= m["date"] <= maintenant]
    if q.moment:
        sel = [m for m in sel if m["moment"] == q.moment]
    if q.contexte:
        sel = [m for m in sel if q.contexte in set(m.get("contexte", ()))]
    return sel


def _g(mg):
    return f"{mg / 100:.2f}".replace(".", ",")


def repondre(q: Question, mesures, cible_max=130, maintenant=None):
    """Retourne (texte, ids des mesures sources)."""
    maintenant = maintenant or datetime.now()
    if q.intention == "hors_perimetre":
        return HORS_PERIMETRE, []
    cadre = f"sur {q.jours} jours" + (f", {LIBELLE[q.moment]}" if q.moment else "") + \
            (f", jours « {q.contexte.replace('_', ' ')} »" if q.contexte else "")

    if q.intention == "comparer_semaines":
        r = [m for m in _sel(q.model_copy(update={"jours": 7}), mesures, maintenant)]
        a = [m for m in mesures if maintenant - timedelta(days=14) <= m["date"] <= maintenant - timedelta(days=7)
             and (not q.moment or m["moment"] == q.moment)]
        if not r or not a:
            return "Pas assez de mesures pour comparer les deux semaines.", []
        return (f"Semaine récente : moyenne {_g(mean(m['mg'] for m in r))} g/L ({len(r)} mesures). "
                f"Semaine précédente : {_g(mean(m['mg'] for m in a))} g/L ({len(a)} mesures)."), [m["id"] for m in r + a]

    sel = _sel(q, mesures, maintenant)
    if not sel:
        return f"Aucune mesure {cadre}.", []
    ids = [m["id"] for m in sel]
    vals = [m["mg"] for m in sel]
    if q.intention == "moyenne":
        return f"Moyenne {cadre} : {_g(mean(vals))} g/L ({len(vals)} mesures).", ids
    if q.intention == "minimum":
        m = min(sel, key=lambda x: x["mg"])
        return f"Minimum {cadre} : {_g(m['mg'])} g/L le {m['date']:%d/%m à %H:%M}.", [m["id"]]
    if q.intention == "maximum":
        m = max(sel, key=lambda x: x["mg"])
        return f"Maximum {cadre} : {_g(m['mg'])} g/L le {m['date']:%d/%m à %H:%M}.", [m["id"]]
    if q.intention == "compter_hypos":
        h = [m for m in sel if niveau_hypo(m["mg"]) > 0]
        return f"Valeurs sous 0,70 g/L {cadre} : {len(h)} sur {len(sel)} mesures.", [m["id"] for m in h]
    if q.intention == "compter_hors_cible":
        h = [m for m in sel if m["mg"] > cible_max]
        return f"Valeurs au-dessus de {_g(cible_max)} g/L {cadre} : {len(h)} sur {len(sel)} mesures.", [m["id"] for m in h]
    if q.intention == "lister":
        lignes = [f"{m['date']:%d/%m %H:%M} : {_g(m['mg'])} g/L" for m in sorted(sel, key=lambda x: x["date"])]
        return f"Mesures {cadre} :\n" + "\n".join(lignes), ids
    return HORS_PERIMETRE, []

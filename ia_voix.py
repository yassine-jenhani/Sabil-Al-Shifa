"""Idée 2 : parler au lieu d'écrire, en tunisien ou en français.
L'IA écoute un court message vocal et remplit un schéma imposé : transcription, traduction française, cases de contexte
(les mêmes que les boutons), « ne se sent pas bien », question pour le médecin. Elle ne répond jamais elle-même sur la
santé. Le patient confirme ce qui a été compris. Les signes de gravité sont repérés par une règle Python sur la
traduction, qui affiche un texte FIXE (jamais un texte de l'IA)."""
import logging
import re
import unicodedata
from typing import Literal, Optional

from pydantic import BaseModel, Field

import lecture as lect
from messages_fixes import SAMU

journal = logging.getLogger("daftari")
CodeContexte = Literal["repas_copieux", "repas_saute", "activite", "malade", "stress", "oubli",
                       "tremblements_sueurs", "jeune", "alcool"]
LIBELLES_CONTEXTE = {"repas_copieux": "Repas copieux", "repas_saute": "Repas sauté", "activite": "Effort, sport",
                     "malade": "Malade", "stress": "Stress", "oubli": "Médicament oublié",
                     "tremblements_sueurs": "Tremblements, sueurs, malaise", "jeune": "Jeûne", "alcool": "Alcool"}


class VoixComprise(BaseModel):
    audible: bool = Field(description="false si le message est inaudible ou vide.")
    transcription: str = Field("", description="Ce que dit la personne, recopié dans sa langue (tunisien en lettres arabes, ou français).")
    traduction_fr: str = Field("", description="Traduction fidèle en français, sans rien ajouter ni interpréter.")
    contexte: list[CodeContexte] = Field(default_factory=list,
                                         description="Seulement les situations que la personne dit explicitement.")
    ne_se_sent_pas_bien: bool = Field(False, description="true seulement si la personne dit qu'elle ne se sent pas bien.")
    question_pour_medecin: Optional[str] = Field(None, description="Si la personne pose une question ou veut dire quelque chose "
                                                                   "à son médecin : la phrase en français, fidèle. Sinon null.")


CONSIGNE = ("Message vocal d'un patient diabétique, souvent âgé, en tunisien ou en français. Remplis le schéma. "
            "Ne donne aucun conseil, aucune interprétation médicale. Si tu n'as pas bien entendu, mets audible = false.")
INAUDIBLE = VoixComprise(audible=False)

# Règle de sécurité en Python, sur la traduction : quelques signes qui ne doivent pas attendre.
SIGNES_GRAVES = re.compile(r"(respir|souffle|etouff|poitrine|perd\w* connaissance|evanoui|inconscient|convuls|"
                           r"ne (peu[tx]|arrive) (pas|plus) (a )?(parler|avaler|bouger)|vomi)")
TEXTE_SIGNES_GRAVES = ("Vous décrivez des signes qui peuvent être graves. Si vous respirez mal, avez mal à la poitrine, "
                       "vomissez, ou si quelqu'un perd connaissance : n'attendez pas, " + SAMU + ".")


def _norm(t):
    t = unicodedata.normalize("NFD", (t or "").lower())
    return "".join(c for c in t if unicodedata.category(c) != "Mn")


def ecouter_modele(audio: bytes, mime: str = "audio/webm") -> VoixComprise:
    """Envoie l'audio au modèle. Toute erreur donne « inaudible »."""
    try:
        from google.genai import types
        rep = lect.client().models.generate_content(
            model=lect.MODELE, contents=[types.Part.from_bytes(data=audio, mime_type=mime), CONSIGNE],
            config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=VoixComprise))
        return VoixComprise.model_validate_json(rep.text)
    except Exception:
        journal.exception("Compréhension du message vocal échouée")
        return INAUDIBLE


def interpreter(v: VoixComprise):
    """Ce qui est montré au patient pour confirmation. Aucun enregistrement ici."""
    if not v.audible or not (v.transcription or v.traduction_fr):
        return {"audible": False, "message": "Je n'ai pas bien entendu. Réessayez, ou utilisez les boutons.", "alertes": []}
    contexte = list(dict.fromkeys(v.contexte))
    if v.ne_se_sent_pas_bien and "tremblements_sueurs" not in contexte and "malade" not in contexte:
        contexte.append("tremblements_sueurs")
    alertes = [TEXTE_SIGNES_GRAVES] if SIGNES_GRAVES.search(_norm(v.traduction_fr)) else []
    return {"audible": True, "transcription": v.transcription, "traduction_fr": v.traduction_fr,
            "contexte": [{"code": c, "libelle": LIBELLES_CONTEXTE[c]} for c in contexte],
            "ne_se_sent_pas_bien": v.ne_se_sent_pas_bien,
            "question_pour_medecin": (v.question_pour_medecin or "").strip()[:300] or None,
            "alertes": alertes,
            "a_confirmer": "Vérifiez ce que Shifa AI a compris avant de l'enregistrer."}

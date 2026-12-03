"""Lecture de l'écran d'un lecteur de glycémie par un modèle de vision.
Le modèle remplit un schéma imposé ; en cas de doute ou d'erreur, la lecture est « illisible » : jamais de chiffre inventé."""
import logging
import os
from typing import Literal, Optional

from dotenv import load_dotenv
from pydantic import BaseModel, Field

load_dotenv()
# Modèle par défaut : un identifiant listé sur la page des tarifs Gemini. Change-le dans .env si Google AI Studio en propose un plus récent.
MODELE = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash")
_client = None
journal = logging.getLogger("daftari")


def client():
    """Client Gemini créé à la demande (les tests n'en ont pas besoin)."""
    global _client
    if _client is None:
        from google import genai
        _client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    return _client


class Lecture(BaseModel):
    lisible: bool = Field(description="false si l'écran n'est pas lisible avec certitude (reflet, flou, coupé, éteint).")
    valeur: Optional[float] = Field(None, description="Nombre affiché tel quel, avec sa virgule. null si illisible, 'LO' ou 'HI'. Ne jamais deviner.")
    unite: Optional[Literal["g/L", "mg/dL", "mmol/L"]] = Field(None, description="Unité affichée à l'écran. null si elle n'est pas visible.")
    hors_plage: Optional[Literal["LO", "HI"]] = Field(None, description="'LO' ou 'HI' si le lecteur affiche ces mots à la place d'un chiffre.")
    confiance: Literal["haute", "moyenne", "basse"] = Field("basse", description="Ta confiance dans la lecture.")
    probleme: Optional[str] = Field(None, description="Une courte phrase si lisible = false (par ex. 'reflet sur le chiffre').")
    date_heure_brute: Optional[str] = Field(None, description="Date et heure affichées, recopiées telles quelles (ex. '11/10 07:42'). null si absentes ou illisibles. Ne jamais deviner.")


CONSIGNE = ("Tu lis l'écran d'un lecteur de glycémie sur la photo. Remplis le schéma. "
            "Si tu n'es pas certain d'un chiffre, mets lisible = false et valeur = null. N'invente jamais de valeur.")

ILLISIBLE = Lecture(lisible=False, confiance="basse", probleme="Lecture impossible, reprenez la photo.")


def lire_photo(image: bytes, mime_type: str = "image/jpeg") -> Lecture:
    """Envoie l'image au modèle. Toute erreur (réseau, quota, sortie invalide) donne « illisible »."""
    try:
        from google.genai import types
        rep = client().models.generate_content(
            model=MODELE,
            contents=[types.Part.from_bytes(data=image, mime_type=mime_type), CONSIGNE],
            config=types.GenerateContentConfig(response_mime_type="application/json", response_schema=Lecture),
        )
        lecture = Lecture.model_validate_json(rep.text)
    except Exception:
        journal.exception("Lecture IA échouée (clé, nom du modèle, réseau ou sortie invalide ?)")   # visible dans le terminal
        return ILLISIBLE
    if not lecture.lisible or (lecture.valeur is None and lecture.hors_plage is None):
        return Lecture(lisible=False, confiance="basse", probleme=lecture.probleme or "Écran illisible.")
    return lecture

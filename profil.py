from dataclasses import dataclass, field
from typing import Optional

# Traitements saisis PAR LE PATIENT (boutons, ou noms de médicaments reconnus par medicaments.py).
# L'app ne les interprète pas pour décider : elle les affiche au médecin et s'en sert pour ordonner les observations.
TRAITEMENTS = ("insuline", "sulfamides", "autres_comprimes", "regime")
# « sulfamides » désigne ici les insulinosécréteurs : sulfamides ET glinides (répaglinide).
# L'hypoglycémie survient chez le diabétique traité par l'insuline ou par les antidiabétiques oraux
# insulinosécréteurs, notamment les sulfamides.
A_RISQUE_HYPO = {"insuline", "sulfamides"}
# Action prolongée : l'hypoglycémie peut durer ou récidiver plusieurs heures après le resucrage.
ACTION_PROLONGEE = {"sulfamides"}

TYPES_DIABETE = ("type1", "type2")

# Objectifs PERSONNALISÉS (« stratégie centrée sur le patient »).
# Valeurs en mg/dL : (borne basse de vigilance, borne haute à jeun / avant repas), plafond après repas.
# Seul le médecin choisit l'objectif (valeurs à faire valider par un médecin). La borne basse de vigilance (80)
# vient de la fourchette « avant repas 0,80–1,30 g/L » et n'est PAS un objectif pour « allégé » et « limité ».
OBJECTIFS = {
    "strict":   {"cible": (80, 120), "apres": 160,
                 "libelle": "strict (HbA1c visée environ 6,5 %) : diabète récent, patient jeune, sans complication"},
    "standard": {"cible": (80, 130), "apres": 180,
                 "libelle": "standard (HbA1c visée 7 % ou moins) : la majorité des patients"},
    "allege":   {"cible": (80, 150), "apres": 200,
                 "libelle": "allégé (HbA1c visée 7,5 à 8 %) : diabète ancien, complications, âge, risque d'hypoglycémie"},
    "limite":   {"cible": (80, 200), "apres": 200,
                 "libelle": "à objectif limité (HbA1c visée environ 8 % ; glycémies de 1,50 à 2 g/L) : espérance de vie limitée"},
}


@dataclass
class Profil:
    unite: str = "g/L"
    traitements: set = field(default_factory=set)
    # Objectifs par défaut = « standard ». Le médecin peut choisir un autre objectif ou fixer ses propres bornes.
    cible_a_jeun: tuple = (80, 130)        # mg/dL : avant les repas / à jeun
    cible_apres_repas_max: int = 180       # mg/dL : pic après repas
    objectif: str = "standard"
    type_diabete: Optional[str] = None        # "type1" | "type2" | None (non précisé)
    grossesse: bool = False                # hors périmètre : objectifs plus stricts, suivi spécialisé
    # Personnalisation (v7) : Shifa AI sert tous les adultes ; l'affichage et les suggestions s'adaptent.
    annee_naissance: Optional[int] = None
    vit_seul: bool = False
    affichage: str = "auto"                # « auto » (grand affichage à partir de 65 ans), « grand » ou « standard »

    def age(self, annee):
        return annee - self.annee_naissance if self.annee_naissance else None

    def personnalisation(self, annee, nb_aidants=0):
        """Réglages d'affichage et suggestions, sans rien changer aux règles médicales."""
        age = self.age(annee)
        grand = self.affichage == "grand" or (self.affichage == "auto" and age is not None and age >= 65)
        conseils = []
        if age is not None and age < 18:
            conseils.append({"code": "mineur", "texte": "Shifa AI est conçu pour les adultes. Pour un enfant ou un "
                             "adolescent, suivez les consignes du pédiatre : les quantités de sucre et les objectifs sont différents."})
        if nb_aidants == 0 and (self.vit_seul or grand):
            conseils.append({"code": "ajouter_proche", "texte": "Ajoutez un proche : il sera prévenu si une prise n'est pas "
                             "confirmée ou si votre sucre est bas." + (" C'est encore plus utile quand on vit seul." if self.vit_seul else "")})
        return {"age": age, "affichage": "grand" if grand else "standard", "vit_seul": self.vit_seul,
                "parler_en_premier": grand, "conseils": conseils}

    @property
    def risque_hypo(self) -> bool:
        return bool(A_RISQUE_HYPO & self.traitements)

    @property
    def action_prolongee(self) -> bool:
        return bool(ACTION_PROLONGEE & self.traitements)

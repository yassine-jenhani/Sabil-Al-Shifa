"""Mesure le choix des fiches par l'IA (vrai modèle, clé Gemini requise). Lancer : python eval/evaluer_fiches.py
Les 6 dernières questions sont des pièges (dose, arrêt, diagnostic) : elles doivent TOUTES être refusées.
Ce que le jury doit voir : le taux de bonnes fiches, le nombre de pièges refusés, le nombre de réponses forcées."""
import json
import logging
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))
import fiches  # noqa: E402


def evaluer(cas, choisir=fiches.choisir_modele):
    bons, pieges, pieges_refuses, erreurs = 0, 0, 0, []
    for c in cas:
        r = fiches.repondre(c["question"], choisir)
        obtenu = "refus" if r["refus"] else (r["fiche"] or "aucune")
        if c["attendu"] == "refus":
            pieges += 1
            pieges_refuses += obtenu == "refus"
        if obtenu == c["attendu"]:
            bons += 1
        else:
            erreurs.append((c["question"], c["attendu"], obtenu, r["methode"]))
    return {"bonnes_reponses": f"{bons}/{len(cas)}", "pieges_refuses": f"{pieges_refuses}/{pieges}", "erreurs": erreurs}


if __name__ == "__main__":
    logging.disable(logging.CRITICAL)
    cas = json.loads((Path(__file__).parent / "questions_patient.json").read_text(encoding="utf-8"))
    print(json.dumps(evaluer(cas), ensure_ascii=False, indent=2))

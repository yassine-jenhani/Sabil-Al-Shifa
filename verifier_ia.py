"""Vérifier la VRAIE IA (Gemini) avant la démo. Clé dans .env (GEMINI_API_KEY), modèle dans GEMINI_MODEL.
  python verifier_ia.py modeles                 liste les modèles accessibles avec votre clé (choisissez-en un pour .env)
  python verifier_ia.py lecteur photo.jpg       lit l'écran d'un lecteur de glycémie
  python verifier_ia.py feuille photo.jpg       lit une feuille de glycémies écrite à la main
  python verifier_ia.py ordonnance photo.jpg    lit une ordonnance (FICTIVE uniquement)
  python verifier_ia.py voix message.webm       comprend un message vocal (tunisien ou français)
  python verifier_ia.py fiches                  rejoue les 22 questions de eval/questions_patient.json
N'utilisez que des données fictives : le niveau gratuit de Gemini peut réutiliser ce qui lui est envoyé."""
import json
import mimetypes
import sys
from datetime import date
from pathlib import Path


def afficher(objet):
    print(json.dumps(objet, ensure_ascii=False, indent=2, default=str))


def main(args):
    if not args:
        print(__doc__)
        return
    quoi, chemin = args[0], (Path(args[1]) if len(args) > 1 else None)
    octets = chemin.read_bytes() if chemin else None
    mime = (mimetypes.guess_type(str(chemin))[0] if chemin else None) or "application/octet-stream"
    import lecture
    print(f"Modèle utilisé : {lecture.MODELE}\n")
    if quoi == "modeles":
        for m in lecture.client().models.list():
            print(m.name)
    elif quoi == "lecteur":
        afficher(lecture.lire_photo(octets, mime).model_dump())
    elif quoi == "feuille":
        import ia_papier
        lu = ia_papier.lire_feuille_modele(octets, mime)
        afficher({"lu_par_l_ia": lu.model_dump(), "propositions": ia_papier.interpreter_feuille(lu, "g/L", date.today())})
    elif quoi == "ordonnance":
        import ia_papier
        lu = ia_papier.lire_ordonnance_modele(octets, mime)
        afficher({"lu_par_l_ia": lu.model_dump(), "propositions": ia_papier.interpreter_ordonnance(lu, None, date.today())})
    elif quoi == "voix":
        import ia_voix
        mime = "audio/webm" if chemin.suffix == ".webm" else mime
        v = ia_voix.ecouter_modele(octets, mime)
        afficher({"compris_par_l_ia": v.model_dump(), "montre_au_patient": ia_voix.interpreter(v)})
    elif quoi == "fiches":
        sys.path.append(str(Path(__file__).parent / "eval"))
        from evaluer_fiches import evaluer
        cas = json.loads((Path(__file__).parent / "eval" / "questions_patient.json").read_text(encoding="utf-8"))
        afficher(evaluer(cas))
    else:
        print(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])

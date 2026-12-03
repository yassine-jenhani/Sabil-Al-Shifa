"""Mesure la qualité de la lecture par photo. Lancer depuis le dossier du projet :  python eval/evaluer.py
Remplis eval/attendu.json avec TES photos (réponse écrite à la main, de ta main, en regardant le lecteur)."""
import json
import sys
import time
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))   # pour importer lecture.py


def evaluer(lire, cas, dossier, pause=0.0):
    """lire(octets) -> Lecture. Retourne les métriques à montrer au jury."""
    stats = {"valeur": [0, 0], "unite": [0, 0], "hors_plage_LO_HI": [0, 0], "illisible_signale": [0, 0]}
    inventees, erreurs, temps = 0, [], []
    for c in cas:
        t0 = time.time()
        r = lire((Path(dossier) / c["fichier"]).read_bytes())
        temps.append(time.time() - t0)
        if c.get("hors_plage"):                                  # le lecteur affiche LO ou HI
            stats["hors_plage_LO_HI"][1] += 1
            ok = r.hors_plage == c["hors_plage"] and r.valeur is None
            stats["hors_plage_LO_HI"][0] += ok
            if not ok:
                erreurs.append((c["fichier"], "hors_plage", c["hors_plage"], r.hors_plage, r.valeur))
        elif c["lisible"]:
            for champ in ("valeur", "unite"):
                stats[champ][1] += 1
                ok = r.lisible and getattr(r, champ) == c[champ]
                stats[champ][0] += ok
                if not ok:
                    erreurs.append((c["fichier"], champ, c[champ], getattr(r, champ), r.probleme))
        else:                                                    # photo volontairement illisible
            stats["illisible_signale"][1] += 1
            stats["illisible_signale"][0] += not r.lisible
            if r.lisible and r.valeur is not None:
                inventees += 1                                   # le pire cas : un chiffre donné pour une photo illisible
        time.sleep(pause)
    return {"stats": stats, "inventees": inventees, "temps_moyen_s": sum(temps) / max(len(temps), 1), "erreurs": erreurs}


if __name__ == "__main__":
    from lecture import lire_photo
    base = Path(__file__).parent
    res = evaluer(lire_photo, json.loads((base / "attendu.json").read_text(encoding="utf-8")), base / "photos", pause=2)  # pause : limites du niveau gratuit
    for nom, (bons, total) in res["stats"].items():
        if total:
            print(f"{nom:18} {bons}/{total}  ({100 * bons / total:.0f} %)")
    print(f"Valeurs inventées sur photos illisibles : {res['inventees']}")
    print(f"Temps moyen de lecture : {res['temps_moyen_s']:.1f} s")
    for e in res["erreurs"]:
        print("ERREUR", e)

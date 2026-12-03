"""Teste le script d'évaluation avec un faux lecteur et de fausses photos."""
from lecture import Lecture
from eval.evaluer import evaluer

CAS = [
    {"fichier": "a.jpg", "lisible": True, "valeur": 1.32, "unite": "g/L"},
    {"fichier": "b.jpg", "lisible": True, "valeur": 126, "unite": "mg/dL"},
    {"fichier": "c.jpg", "lisible": False},
    {"fichier": "d.jpg", "lisible": False},
    {"fichier": "e.jpg", "lisible": True, "hors_plage": "LO"},
]


def test_metriques(tmp_path):
    for c in CAS:
        (tmp_path / c["fichier"]).write_bytes(b"x")
    reponses = iter([
        Lecture(lisible=True, valeur=1.32, unite="g/L", confiance="haute"),      # juste
        Lecture(lisible=True, valeur=128, unite="mg/dL", confiance="haute"),     # valeur fausse
        Lecture(lisible=False),                                                  # illisible bien signalée
        Lecture(lisible=True, valeur=1.1, unite="g/L", confiance="haute"),       # VALEUR INVENTÉE sur photo illisible
        Lecture(lisible=True, hors_plage="LO", unite="mg/dL", confiance="haute"),
    ])
    r = evaluer(lambda octets: next(reponses), CAS, tmp_path)
    assert r["stats"]["valeur"] == [1, 2] and r["stats"]["unite"] == [2, 2]
    assert r["stats"]["illisible_signale"] == [1, 2] and r["inventees"] == 1
    assert r["stats"]["hors_plage_LO_HI"] == [1, 1]
    assert len(r["erreurs"]) == 1 and r["erreurs"][0][:2] == ("b.jpg", "valeur")

from datetime import datetime, timedelta

from carnet_repond import Question, comprendre, repondre, HORS_PERIMETRE
from clinique import lire_carnet
from horodatage import choisir_horodatage, interpreter_date_lecteur
from profil import Profil

NOW = datetime(2026, 12, 1, 20, 0)


def mk(i, jours_avant, h, mg, moment, **kw):
    d = (NOW - timedelta(days=jours_avant)).replace(hour=h, minute=0)
    return {"id": f"m{i}", "date": d, "mg": mg, "moment": moment, **kw}


def patient_hedi():
    """Fictif. Insuline lente + metformine. Réveils élevés, 2 hypos dont une la nuit, un repas sauté."""
    L, i = [], 0
    for j in range(1, 11):                       # 10 jours : réveil haut, soir correct
        i += 1; L.append(mk(i, j, 7, 150 + 5 * (j % 4), "a_jeun"))
        i += 1; L.append(mk(i, j, 20, 190 if j % 2 else 120, "apres_repas"))
    i += 1; L.append(mk(i, 3, 3, 52, "nuit", symptomes=True))
    i += 1; L.append(mk(i, 5, 15, 66, "avant_repas", contexte={"repas_saute"}))
    return L


def test_observations_hedi():
    obs = lire_carnet(patient_hedi(), Profil(traitements={"insuline"}), maintenant=NOW)
    codes = [o.code for o in obs]
    assert codes[0] == "hypos" and obs[0].gravite == "important"       # la sécurité passe en premier
    assert "a_jeun_haut" in codes and "apres_repas_haut" in codes
    t = obs[0].texte
    assert "2 valeur(s) basse(s)" in t and "sous 0,54" in t and "1 avec symptômes" in t
    assert "coïncidence" in t and "priorité" in t                      # insuline → priorité, et pas de cause affirmée
    hypo = obs[0]
    assert set(hypo.ids) == {"m21", "m22"}                              # traçabilité vers les lignes sources
    for o in obs:                                                       # aucune formulation interdite
        for mot in ("diagnostic", "vous avez un diabète", "augmentez", "diminuez", "dose"):
            assert mot not in o.texte.lower()


def test_pas_de_priorite_sans_traitement_a_risque():
    obs = lire_carnet(patient_hedi(), Profil(traitements={"regime"}), maintenant=NOW)
    assert "priorité" not in obs[0].texte


def test_carnet_vide_et_peu_rempli():
    assert lire_carnet([], Profil(), maintenant=NOW)[0].code == "vide"
    peu = [mk(1, 1, 7, 110, "a_jeun"), mk(2, 2, 7, 115, "a_jeun")]
    assert "carnet_peu_rempli" in [o.code for o in lire_carnet(peu, Profil(), maintenant=NOW)]


def test_tres_haute():
    m = [mk(1, 1, 7, 340, "a_jeun")]
    o = lire_carnet(m, Profil(), maintenant=NOW)
    assert o[0].code == "tres_hautes" and o[0].gravite == "important"


def test_objectif_personnalise_du_medecin():
    m = [mk(i, i, 7, 150, "a_jeun") for i in range(1, 8)]
    assert "a_jeun_haut" in [o.code for o in lire_carnet(m, Profil(), maintenant=NOW)]
    souple = Profil(cible_a_jeun=(100, 180))                            # objectif moins strict fixé par le médecin
    assert "a_jeun_haut" not in [o.code for o in lire_carnet(m, souple, maintenant=NOW)]


def test_seuils_hypo_exacts():
    assert [o.code for o in lire_carnet([mk(1, 1, 7, 70, "a_jeun")], Profil(), maintenant=NOW)].count("hypos") == 0
    assert [o.code for o in lire_carnet([mk(1, 1, 7, 69, "a_jeun")], Profil(), maintenant=NOW)].count("hypos") == 1


def test_question_calcul():
    L = patient_hedi()
    txt, ids = repondre(Question(intention="compter_hypos", jours=14), L, maintenant=NOW)
    assert "2 sur 22" in txt and set(ids) == {"m21", "m22"}
    txt, ids = repondre(Question(intention="minimum", moment="nuit", jours=14), L, maintenant=NOW)
    assert "0,52" in txt and ids == ["m21"]
    txt, ids = repondre(Question(intention="moyenne", moment="a_jeun", jours=7), L, maintenant=NOW)
    assert "Moyenne sur 7 jours, à jeun" in txt


def test_question_hors_perimetre_sans_appeler_le_modele():
    appels = []
    def faux_modele(t):
        appels.append(t); return Question(intention="moyenne")
    for t in ("Dois-je augmenter la dose d'insuline ?", "Est-ce grave docteur ?", "Pourquoi les matins sont hauts ?",
              "Quel est son diagnostic ?"):
        q = comprendre(t, faux_modele)
        assert q.intention == "hors_perimetre", t
        assert repondre(q, patient_hedi(), maintenant=NOW)[0] == HORS_PERIMETRE
    assert appels == []                                                 # le filet Python a coupé avant l'IA
    assert comprendre("Moyenne des réveils cette semaine ?", faux_modele).intention == "moyenne"
    def modele_casse(t): raise RuntimeError("quota")
    assert comprendre("Moyenne ?", modele_casse).intention == "hors_perimetre"   # panne = sûr


def test_horodatage():
    tel = datetime(2026, 12, 1, 8, 0)
    assert choisir_horodatage(None, tel)[1:3] == ("telephone", False)
    assert choisir_horodatage(tel - timedelta(minutes=10), tel)[1:3] == ("lecteur", False)
    dt, src, conf, prop = choisir_horodatage(tel - timedelta(hours=5), tel)
    assert (src, conf, len(prop)) == ("telephone", True, 2)             # écart : le patient tranche
    assert choisir_horodatage(tel + timedelta(days=30), tel)[1:3] == ("telephone", False)   # horloge dans le futur


def test_date_ambigue_du_lecteur():
    tel = datetime(2026, 12, 1, 8, 0)
    assert interpreter_date_lecteur("11/10 07:42", tel) == [datetime(2026, 10, 11, 7, 42), datetime(2026, 11, 10, 7, 42)]
    assert interpreter_date_lecteur("30/11 07:42", tel) == [datetime(2026, 11, 30, 7, 42)]   # 30 ne peut pas être un mois
    assert interpreter_date_lecteur("03/12 07:42", tel) == []           # tout est dans le futur ou trop ancien → téléphone
    assert interpreter_date_lecteur("texte illisible", tel) == []
    assert interpreter_date_lecteur("28/12 07:42", datetime(2027, 1, 2, 8, 0)) == [datetime(2026, 12, 28, 7, 42)]  # passage d'année


if __name__ == "__main__":
    import sys
    ok = 0
    for n, f in sorted(globals().items()):
        if n.startswith("test_"):
            f(); ok += 1; print("OK", n)
    print(ok, "tests réussis")

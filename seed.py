"""Données de démo FICTIVES : le patient Hédi (insuline le soir), 14 jours.  Lancer : python seed.py"""
import random
from datetime import datetime, timedelta

import db as base


def semer(db, maintenant=None):
    maintenant = maintenant or datetime.now()
    rnd = random.Random(7)                                  # mêmes données à chaque fois
    pid = base.creer_patient(db, "Hédi (fictif)", "g/L", {"insuline", "autres_comprimes"})
    for j in range(1, 15):
        jour = (maintenant - timedelta(days=j)).replace(second=0, microsecond=0)
        base.ajouter_mesure(db, pid, jour.replace(hour=7, minute=15), 145 + rnd.randint(0, 25), "a_jeun")
        base.ajouter_mesure(db, pid, jour.replace(hour=14, minute=10), 105 + rnd.randint(0, 30), "avant_repas")
        base.ajouter_mesure(db, pid, jour.replace(hour=21, minute=20), 150 + rnd.randint(0, 55), "apres_repas")
    base.ajouter_mesure(db, pid, (maintenant - timedelta(days=3)).replace(hour=3, minute=0), 52, "nuit", [], symptomes=True)
    base.ajouter_mesure(db, pid, (maintenant - timedelta(days=5)).replace(hour=16, minute=30), 66, "avant_repas", ["repas_saute"])
    base.mettre_a_jour_profil(db, pid, type_diabete="type2", objectif="standard")
    base.noter_suivi(db, pid, "hba1c", (maintenant - timedelta(days=150)).date())      # à prévoir (plus de 4 mois)
    base.noter_suivi(db, pid, "fond_oeil", (maintenant - timedelta(days=240)).date())  # à jour
    return pid


def semer_controle(db, maintenant=None):
    """Démo v4 FICTIVE : Am Hédi, 70 ans, insuline le soir + metformine le matin, contrôle demain.
    Cycle de 3 jours en cours (presque complet), cycle du contrôle précédent (il y a 3 mois), prises déclarées,
    un malaise, des réponses d'avant contrôle et une aidante (sa fille). Retourne (id patient, code aidant)."""
    from aidant import empreinte, nouveau_code
    from plan import Plan, Prise, cle_prise
    maintenant = (maintenant or datetime.now()).replace(second=0, microsecond=0)
    rnd = random.Random(11)
    aujourdhui = maintenant.date()
    controle, precedent = aujourdhui + timedelta(days=1), aujourdhui + timedelta(days=1) - timedelta(days=91)
    pid = base.creer_patient(db, "Am Hédi (fictif)", "g/L", {"insuline", "autres_comprimes"})
    base.mettre_a_jour_profil(db, pid, type_diabete="type2", objectif="allege", annee_naissance=maintenant.year - 70, vit_seul=True)
    plan = Plan(prises=[Prise("metformine_matin", "Metformine 850", ["08:00"], "1 comprimé au petit-déjeuner"),
                        Prise("insuline_soir", "Insuline lente", ["21:00"], "1 injection le soir, dose écrite par le médecin")],
                controles=[precedent, controle], depuis=precedent - timedelta(days=1), ramadan="deconseille_par_medecin")
    base.enregistrer_plan(db, pid, plan)
    moments = ((7, 15, "a_jeun", None), (12, 40, "avant_repas", "dejeuner"), (15, 10, "apres_repas", "dejeuner"),
               (19, 35, "avant_repas", "diner"), (22, 5, "apres_repas", "diner"))
    def cycle(fin, base_mg, sauter=()):
        for k in (3, 2, 1):
            j = fin - timedelta(days=k)
            for idx, (h, mi, moment, repas) in enumerate(moments):
                quand = datetime.combine(j, datetime.min.time()).replace(hour=h, minute=mi)
                if (k, idx) in sauter or quand > maintenant:
                    continue
                mg = base_mg[idx] + rnd.randint(-12, 12)
                base.ajouter_mesure(db, pid, quand, mg, moment, repas=repas)
    cycle(precedent, (205, 150, 245, 160, 235))                       # il y a 3 mois : plus haut
    cycle(controle, (165, 128, 196, 132, 188), sauter={(2, 2)})        # maintenant : une case oubliée
    base.ajouter_mesure(db, pid, maintenant - timedelta(days=20, hours=3), 61, "autre", ["tremblements_sueurs", "repas_saute"],
                        symptomes=True)
    j = precedent
    while j <= aujourdhui:
        for pr in plan.prises:
            h = pr.heures[0]
            if datetime.combine(j, datetime.strptime(h, "%H:%M").time()) <= maintenant and rnd.random() > 0.12:
                base.noter_prise(db, pid, cle_prise(pr.code, j, h), "pris", "patient", maintenant)
        j += timedelta(days=1)
    base.noter_reponses(db, pid, controle, {"malaise": "oui", "aide_proche": "non", "pieds": "oui", "vue": "non",
                                            "souffle": "non", "urgences": "non", "nouveau_medicament": "non",
                                            "oublis": "ne_sait_pas", "jeune": "non"})
    base.noter_suivi(db, pid, "hba1c", precedent)
    base.noter_suivi(db, pid, "fond_oeil", aujourdhui - timedelta(days=420))
    code = nouveau_code()
    base.ajouter_aidant(db, pid, "Sonia (fille, fictive)", empreinte(code), maintenant)
    return pid, code


def semer_adulte(db, maintenant=None):
    """Démo FICTIVE d'un adulte actif : Sarra, 34 ans, diabète de type 1 sous insuline, affichage standard,
    mesures tous les jours (rythme « quotidien »), contrôle dans 10 jours. Même application, réglages différents."""
    from plan import Plan, Prise
    maintenant = (maintenant or datetime.now()).replace(second=0, microsecond=0)
    rnd = random.Random(5)
    pid = base.creer_patient(db, "Sarra (fictive)", "g/L", {"insuline"})
    base.mettre_a_jour_profil(db, pid, type_diabete="type1", objectif="standard", annee_naissance=maintenant.year - 34)
    base.enregistrer_plan(db, pid, Plan(
        prises=[Prise("insuline_rapide_matin", "Insuline rapide", ["07:30"], "avant le petit-déjeuner, selon l'ordonnance"),
                Prise("insuline_rapide_midi", "Insuline rapide", ["12:45"], "avant le déjeuner, selon l'ordonnance"),
                Prise("insuline_rapide_soir", "Insuline rapide", ["19:45"], "avant le dîner, selon l'ordonnance"),
                Prise("insuline_lente", "Insuline lente", ["22:00"], "au coucher, selon l'ordonnance")],
        controles=[maintenant.date() + timedelta(days=10)], depuis=maintenant.date() - timedelta(days=14),
        rythme_mesures="quotidien", ramadan="non_discute"))
    for j in range(1, 8):
        jour = maintenant - timedelta(days=j)
        for h, moment, repas, mg in ((7, "a_jeun", None, 125), (12, "avant_repas", "dejeuner", 110), (19, "avant_repas", "diner", 140),
                                     (22, "coucher", None, 150)):
            base.ajouter_mesure(db, pid, jour.replace(hour=h, minute=rnd.randint(0, 40)), mg + rnd.randint(-25, 35), moment, repas=repas)
    from plan import cle_prise
    for j in range(0, 8):
        jour = (maintenant - timedelta(days=j)).date()
        for pr in base.plan_de(db, pid).prises:
            h = pr.heures[0]
            if datetime.combine(jour, datetime.strptime(h, "%H:%M").time()) <= maintenant and rnd.random() > 0.1:
                base.noter_prise(db, pid, cle_prise(pr.code, jour, h), "pris", "patient", maintenant)
    return pid


if __name__ == "__main__":
    db = base.connexion()
    print("Patient de démo créé, id =", semer(db))
    pid, code = semer_controle(db)
    print(f"Patient « contrôle » créé, id = {pid} ; page patient : /app/{pid} ; rapport : /rapport/{pid} ; "
          f"code aidant (démo) : {code}")
    print(f"Adulte actif créé, id = {semer_adulte(db)} ; page : /app/3 (affichage standard)")
    from datetime import timedelta as _td
    from aidant import empreinte, nouveau_code
    code_med = nouveau_code()
    base.ajouter_aidant(db, pid, "Médecin (démo)", empreinte(code_med), datetime.now(), role="medecin",
                        expire=datetime.now() + _td(days=30))
    print(f"Code médecin (démo) pour Am Hédi : {code_med} ; à entrer sur /medecin")
    # Comptes de démo FICTIFS (v10) : connexion patient et médecin
    import auth
    maintenant = datetime.now()
    base.creer_compte_patient(db, pid, "20000001", auth.hacher("482913"), maintenant)
    base.creer_compte_patient(db, 3, "20000002", auth.hacher("736251"), maintenant)
    mid = base.creer_medecin(db, "Dr Démo", "medecin@demo.invalid", auth.hacher("demo-shifa-2026"), "Médecine générale", maintenant)
    for p in (pid, 3):
        c = nouveau_code()
        cid = base.ajouter_aidant(db, p, "Dr Démo", empreinte(c), maintenant, role="medecin", expire=maintenant + _td(days=30))
        base.lier_medecin(db, mid, p, cid, maintenant)
    print("Comptes de démo : Am Hédi 20000001 / 482913 ; Sarra 20000002 / 736251 ; "
          "médecin medecin@demo.invalid / demo-shifa-2026")

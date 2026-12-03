"""L'aidant (un enfant, un voisin) est relié au compte du patient par un code que le patient lui donne.
Le code n'est montré qu'une fois ; seule son empreinte (SHA-256) est gardée ; le patient peut le révoquer.
L'aidant n'est prévenu que lorsque c'est utile. Textes fixes, aucun conseil de dose."""
import hashlib
import secrets
from datetime import date, datetime, timedelta

from messages_fixes import texte_hypo_aidant
from plan import LIBELLES, Plan, cle_prise, colonne_de, heures_cycle, jours_du_cycle
from regles import niveau_hypo


def nouveau_code():
    """Code à 10 caractères, lisible (sans 0/O ni 1/l), tiré au hasard de façon sûre."""
    alphabet = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
    return "".join(secrets.choice(alphabet) for _ in range(10))


def empreinte(code: str):
    return hashlib.sha256(code.strip().upper().encode()).hexdigest()


def alertes_aidant(plan: Plan, prenom: str, mesures, prises_faites: dict, maintenant: datetime):
    """Alertes pour l'aidant, de la plus urgente à la moins urgente."""
    jour = maintenant.date()
    out = []
    for m in mesures:
        if m["date"].date() == jour and niveau_hypo(m["mg"]) > 0:
            out.append({"type": "valeur_basse", "gravite": "importante", "id": m["id"],
                        "texte": texte_hypo_aidant(prenom, m["date"].strftime("%H:%M"), m["mg"] / 100)})
    if not plan.depuis or jour >= plan.depuis:
        for p in plan.prises:
            for h in p.heures:
                prevu = datetime.combine(jour, datetime.strptime(h, "%H:%M").time())
                if maintenant >= prevu + timedelta(minutes=plan.delai_aidant_min) and \
                        prises_faites.get(cle_prise(p.code, jour, h)) != "pris":
                    out.append({"type": "prise_non_confirmee", "gravite": "a_verifier",
                                "texte": f"{prenom} n'a pas confirmé sa prise de {p.medicament} prévue à {h}. "
                                         "Appelez-le pour vérifier. Ne lui conseillez pas de doubler la prise : en cas de "
                                         "doute, demandez au médecin ou au pharmacien."})
    controle = plan.prochain_controle(jour)
    hier = jour - timedelta(days=1)
    if hier in jours_du_cycle(plan, controle):
        faites = {colonne_de(m) for m in mesures if m["date"].date() == hier}
        manquantes = [LIBELLES[c] for c in heures_cycle(plan) if c not in faites]
        if manquantes:
            out.append({"type": "cycle_incomplet", "gravite": "info",
                        "texte": f"Mesures du contrôle manquantes hier pour {prenom} : " + ", ".join(manquantes).lower()
                                 + ". Vous pouvez l'aider à faire celles d'aujourd'hui."})
    if controle is not None and (controle - jour).days == 1:
        out.append({"type": "controle_demain", "gravite": "info",
                    "texte": f"Demain, {prenom} a son contrôle. Pensez au lecteur, au téléphone et au transport si besoin."})
    return out

"""Notifications du téléphone (Web Push), pour le patient et pour son proche.
- Le patient reçoit ses rappels à l'heure : prise, mesure du cycle, contrôle.
- Le proche reçoit les alertes : valeur basse, prise non confirmée une heure après, mesures du cycle manquantes, contrôle.
Chaque notification n'est envoyée qu'une fois (table « envoi »). Les textes sont ceux des rappels et des alertes fixes ;
aucun texte n'est écrit par l'IA. L'envoi passe par le service de notification du navigateur (il faut Internet)."""
import hashlib
import json
import logging
import os
from base64 import urlsafe_b64encode
from datetime import datetime, timedelta
from pathlib import Path

from aidant import alertes_aidant
from plan import Plan, rappels_du_jour

journal = logging.getLogger("daftari")
FENETRE = timedelta(hours=3)          # à l'activation, on n'envoie pas les rappels de plus de 3 h
CONTACT = os.environ.get("SHIFA_VAPID_CONTACT", "mailto:equipe@shifa-ai.invalid")   # à remplacer par une vraie adresse


# ---------- Clés VAPID (identifient notre serveur auprès du service de notification) ----------
def cles_vapid(dossier: Path):
    """Crée la paire de clés au premier lancement, puis la relit. La clé privée ne quitte jamais le serveur."""
    from cryptography.hazmat.primitives import serialization
    from py_vapid import Vapid
    prive = dossier / "vapid_prive.pem"
    if not prive.exists():
        v = Vapid()
        v.generate_keys()
        v.save_key(str(prive))
    v = Vapid.from_file(str(prive))
    brut = v.public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return str(prive), urlsafe_b64encode(brut).decode().rstrip("=")


def envoyeur_webpush(chemin_cle_privee):
    """Fonction d'envoi réelle. Retourne False si l'abonnement n'existe plus (à supprimer)."""
    from pywebpush import WebPushException, webpush

    def envoyer(abonnement: dict, charge: dict):
        try:
            webpush(abonnement, json.dumps(charge, ensure_ascii=False), vapid_private_key=chemin_cle_privee,
                    vapid_claims={"sub": CONTACT}, ttl=3600)
            return True
        except WebPushException as e:
            code = getattr(e.response, "status_code", None)
            if code in (404, 410):
                return False                      # abonnement expiré : on le supprime
            journal.warning("Notification non envoyée : %s", e)
            return True
        except Exception as e:                    # pas de réseau, service indisponible : on réessaiera au prochain rappel
            journal.warning("Notification non envoyée (réseau ?) : %s", e)
            return True
    return envoyer


# ---------- Ce qu'il faut envoyer (règles pures, testables) ----------
def _cle(*parts):
    return hashlib.sha256("|".join(parts).encode()).hexdigest()[:24]


def a_envoyer(plan: Plan, prenom: str, mesures, faites: dict, maintenant: datetime, roles=("patient", "aidant")):
    """-> liste de (rôle, clé, charge). Le patient : rappels arrivés à échéance (dans les 3 dernières heures) et non faits.
    Le proche : les alertes du moment."""
    out = []
    if "patient" in roles:
        for r in rappels_du_jour(plan, maintenant.date(), mesures, faites, (), maintenant):
            heure = datetime.combine(maintenant.date(), datetime.strptime(r["heure"], "%H:%M").time())
            if r["fait"] or not heure <= maintenant < heure + FENETRE:
                continue
            out.append(("patient", r["cle"], {"titre": f"{r['heure']} · {r['titre']}", "corps": r["texte"], "cle": r["cle"],
                                              "url": None}))
    if "aidant" in roles:
        for a in alertes_aidant(plan, prenom, mesures, faites, maintenant):
            cle = _cle(maintenant.date().isoformat(), a["type"], a["texte"])
            titre = {"valeur_basse": f"{prenom} : sucre bas", "prise_non_confirmee": f"{prenom} : prise non confirmée",
                     "cycle_incomplet": f"{prenom} : mesures manquantes", "controle_demain": f"{prenom} : contrôle demain"}[a["type"]]
            out.append(("aidant", cle, {"titre": titre, "corps": a["texte"], "cle": cle, "url": "/aidant"}))
    return out


def tour(db, maintenant: datetime, envoyer, pid=None):
    """Un passage : pour chaque patient abonné, envoie ce qui est dû et ne l'a pas encore été. Retourne le nombre envoyé."""
    import db as base
    patients = [pid] if pid else base.patients_abonnes(db)
    total = 0
    for p in patients:
        plan = base.plan_de(db, p) or Plan()
        prenom = (base.prenom_de(db, p) or "Votre proche").replace(" (fictif)", "").replace(" (fictive)", "")
        mesures, faites = base.mesures_de(db, p), base.prises_de(db, p)
        for role, cle, charge in a_envoyer(plan, prenom, mesures, faites, maintenant):
            if base.deja_envoye(db, p, role, cle):
                continue
            abonnements = base.abonnements_de(db, p, role)
            if not abonnements:
                continue
            for ab in abonnements:
                charge = dict(charge, url=charge["url"] or f"/app/{p}")
                if not envoyer(json.loads(ab["json"]), charge):
                    base.supprimer_abonnement(db, ab["id"])
            base.noter_envoi(db, p, role, cle, maintenant)
            total += 1
    return total

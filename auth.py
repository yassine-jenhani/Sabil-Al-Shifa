"""Comptes et connexion.
- Patient : numéro de téléphone + code secret à 6 chiffres (plus simple qu'un mot de passe pour une personne âgée).
- Médecin : e-mail + mot de passe (10 caractères au moins). Se déclarer médecin ne donne accès à AUCUN patient :
  le médecin ne voit que les patients qui lui ont donné un code (créé dans l'application, révocable, 30 jours).
Les secrets sont hachés avec scrypt et un sel ; la session est un jeton aléatoire dont seule l'empreinte est gardée,
envoyé dans un cookie HttpOnly. Après 5 échecs, l'identifiant est bloqué 15 minutes."""
import hashlib
import hmac
import re
import secrets
from datetime import datetime, timedelta

COOKIE = "shifa_session"
DUREE_SESSION = timedelta(days=30)
ESSAIS_MAX, BLOCAGE = 5, timedelta(minutes=15)
_echecs = {}          # identifiant -> (nombre, début) ; en mémoire, suffisant pour une démo


def hacher(secret: str) -> str:
    sel = secrets.token_bytes(16)
    h = hashlib.scrypt(secret.encode(), salt=sel, n=2 ** 14, r=8, p=1, dklen=32)
    return f"scrypt${sel.hex()}${h.hex()}"


def verifier(secret: str, stocke: str) -> bool:
    try:
        _, sel, h = stocke.split("$")
        calc = hashlib.scrypt(secret.encode(), salt=bytes.fromhex(sel), n=2 ** 14, r=8, p=1, dklen=32)
        return hmac.compare_digest(calc.hex(), h)
    except (ValueError, AttributeError):
        return False


def telephone_normalise(t: str):
    chiffres = re.sub(r"\D", "", t or "")
    if chiffres.startswith("216") and len(chiffres) == 11:
        chiffres = chiffres[3:]
    return chiffres if 8 <= len(chiffres) <= 15 else None


def pin_valide(pin: str) -> bool:
    return bool(re.fullmatch(r"\d{6}", pin or "")) and len(set(pin)) > 1 and pin not in ("123456", "654321")


def mot_de_passe_valide(m: str) -> bool:
    return len(m or "") >= 10


def bloque(identifiant: str, maintenant: datetime) -> bool:
    n, debut = _echecs.get(identifiant, (0, maintenant))
    if n >= ESSAIS_MAX and maintenant - debut < BLOCAGE:
        return True
    if maintenant - debut >= BLOCAGE:
        _echecs.pop(identifiant, None)
    return False


def noter_echec(identifiant: str, maintenant: datetime):
    n, debut = _echecs.get(identifiant, (0, maintenant))
    _echecs[identifiant] = (n + 1, debut if n else maintenant)


def noter_succes(identifiant: str):
    _echecs.pop(identifiant, None)


def nouveau_jeton():
    jeton = secrets.token_urlsafe(32)
    return jeton, hashlib.sha256(jeton.encode()).hexdigest()


def empreinte_jeton(jeton: str):
    return hashlib.sha256((jeton or "").encode()).hexdigest()

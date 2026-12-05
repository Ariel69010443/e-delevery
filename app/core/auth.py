
import os
import hashlib
import hmac
import secrets
from datetime import datetime, timedelta, timezone

import jwt
from dotenv import load_dotenv

load_dotenv()

SECRET_KEY = os.getenv("JWT_SECRET_KEY")
ALGORITHM = "HS256"
DUREE_JETON_MINUTES = 30
LONGUEUR_CODE_RECEPTION = 6


def creer_jeton(donnees: dict) -> str:
    maintenant = datetime.now(timezone.utc)

    contenu = donnees.copy()
    contenu.update({
        "iat": maintenant,
        "exp": maintenant + timedelta(
            minutes=DUREE_JETON_MINUTES
        ),
    })

    return jwt.encode(
        contenu,
        SECRET_KEY,
        algorithm=ALGORITHM,
    )


def decoder_jeton(jeton: str) -> dict:
    return jwt.decode(
        jeton,
        SECRET_KEY,
        algorithms=[ALGORITHM],
    )


def creer_code_reception() -> str:
    return f"{secrets.randbelow(10**LONGUEUR_CODE_RECEPTION):0{LONGUEUR_CODE_RECEPTION}d}"


def hacher_code_reception(mission_id: int, code: str) -> str:
    if not SECRET_KEY:
        raise RuntimeError("JWT_SECRET_KEY doit être configurée.")
    message = f"{mission_id}:{code}".encode("utf-8")
    return hmac.new(
        SECRET_KEY.encode("utf-8"),
        message,
        hashlib.sha256,
    ).hexdigest()


def verifier_code_reception(mission_id: int, code: str, empreinte: str) -> bool:
    return hmac.compare_digest(
        hacher_code_reception(mission_id, code),
        empreinte,
    )

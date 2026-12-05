import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.auth import decoder_jeton
from app.database import SessionLocal
from app.models.utilisateur import Utilisateur

bearer = HTTPBearer()


def obtenir_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def obtenir_utilisateur_connecte(
    identifiants: HTTPAuthorizationCredentials = Depends(bearer),
    db: Session = Depends(obtenir_db),
) -> Utilisateur:
    try:
        contenu = decoder_jeton(identifiants.credentials)
        utilisateur_id = int(contenu["sub"])
    except (jwt.InvalidTokenError, KeyError, TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token invalide ou expiré.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    utilisateur = db.get(Utilisateur, utilisateur_id)
    if utilisateur is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Utilisateur introuvable.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return utilisateur


def exiger_role(role_attendu: str):
    def verifier_role(
        utilisateur: Utilisateur = Depends(obtenir_utilisateur_connecte),
    ) -> Utilisateur:
        if utilisateur.role != role_attendu:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Cette action n'est pas autorisée pour votre profil.",
            )
        return utilisateur

    return verifier_role

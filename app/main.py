import os

from fastapi import (
    FastAPI,
    Depends,
    HTTPException,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.utilisateur import Utilisateur
from app.schemas.utilisateur import (
    UtilisateurCreate,
    UtilisateurConnexion,
    UtilisateurPublic,
)
from app.crud.utilisateur import (
    creer_utilisateur,
    obtenir_utilisateur_par_email,
)
from app.core.security import verifier_mot_de_passe
from app.core.auth import creer_jeton
from app.routes.dependencies import (
    obtenir_db,
    obtenir_utilisateur_connecte,
)
from app.routes.missions import router as missions_router


app = FastAPI(
    title="e-delevery API",
    description="Backend de l'application e-delevery",
    version="1.0.0",
)
origines_autorisees = [
    origine.strip()
    for origine in os.getenv(
        "CORS_ORIGINS",
        "http://localhost:3000,http://localhost:5000,"
        "http://localhost:8080,http://127.0.0.1:5000",
    ).split(",")
    if origine.strip()
]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origines_autorisees,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type"],
)
app.include_router(missions_router)

@app.get("/")
def accueil():
    return {"message": "Bienvenue sur l'API e-delevery"}


@app.post(
    "/utilisateurs/",
    status_code=status.HTTP_201_CREATED,
)
def inscription(
    donnees: UtilisateurCreate,
    db: Session = Depends(obtenir_db),
):
    utilisateur_existant = obtenir_utilisateur_par_email(
        db, str(donnees.email)
    )

    if utilisateur_existant:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cette adresse e-mail est déjà utilisée.",
        )

    try:
        utilisateur = creer_utilisateur(db, donnees)
    except IntegrityError:
        db.rollback()
        if obtenir_utilisateur_par_email(db, str(donnees.email)):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cette adresse e-mail est déjà utilisée.",
            )
        raise

    return {
        "id": utilisateur.id,
        "nom": utilisateur.nom,
        "email": utilisateur.email,
        "telephone": utilisateur.telephone,
        "role": utilisateur.role,
    }


@app.post("/connexion/")
def connexion(
    donnees: UtilisateurConnexion,
    db: Session = Depends(obtenir_db),
):
    utilisateur = obtenir_utilisateur_par_email(
        db, str(donnees.email)
    )

    if not utilisateur or not verifier_mot_de_passe(
        donnees.mot_de_passe,
        utilisateur.mot_de_passe,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="E-mail ou mot de passe incorrect.",
        )

    jeton = creer_jeton({
        "sub": str(utilisateur.id)
    })

    return {
        "access_token": jeton,
        "token_type": "bearer",
        "expires_in": 1800,
        "utilisateur": UtilisateurPublic.model_validate(
            utilisateur, from_attributes=True
        ).model_dump(),
    }
@app.get("/mon-compte/")
def mon_compte(
    utilisateur: Utilisateur = Depends(obtenir_utilisateur_connecte),
):
    return {
        "id": utilisateur.id,
        "nom": utilisateur.nom,
        "email": utilisateur.email,
        "telephone": utilisateur.telephone,
        "role": utilisateur.role,
    }
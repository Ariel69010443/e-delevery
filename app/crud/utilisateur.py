
from sqlalchemy.orm import Session

from app.core.security import hacher_mot_de_passe
from app.models.utilisateur import Utilisateur
from app.schemas.utilisateur import UtilisateurCreate


def obtenir_utilisateur_par_email(
    db: Session,
    email: str
):
    return db.query(Utilisateur).filter(
        Utilisateur.email == email
    ).first()


def creer_utilisateur(
    db: Session,
    donnees: UtilisateurCreate
):
    utilisateur = Utilisateur(
        nom=donnees.nom,
        telephone=donnees.telephone,
        email=str(donnees.email),
        mot_de_passe=hacher_mot_de_passe(
            donnees.mot_de_passe
        ),
        role=donnees.role,
    )

    db.add(utilisateur)
    db.commit()
    db.refresh(utilisateur)

    return utilisateur

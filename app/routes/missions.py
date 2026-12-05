from datetime import date

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import func, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.auth import (
    creer_code_reception,
    hacher_code_reception,
    verifier_code_reception,
)
from app.models.mission import Evaluation, Mission
from app.models.utilisateur import Utilisateur
from app.routes.dependencies import (
    exiger_role,
    obtenir_db,
    obtenir_utilisateur_connecte,
)
from app.schemas.mission import (
    AnnulationCreate,
    CodeReception,
    EvaluationCreate,
    MissionCreate,
)

router = APIRouter()


def _vue_mission(
    mission: Mission,
    db: Session,
    utilisateur_connecte: Utilisateur,
) -> dict:
    client = db.get(Utilisateur, mission.client_id)
    livreur = db.get(Utilisateur, mission.livreur_id) if mission.livreur_id else None
    participants = (
        livreur is not None
        and mission.statut in ("acceptee", "en_cours", "livree", "terminee")
        and utilisateur_connecte.id in (client.id, livreur.id)
    )
    return {
        "id": mission.id,
        "depart": mission.depart,
        "destination": mission.destination,
        "description": mission.description,
        "creneau": mission.creneau,
        "montant": mission.montant,
        "devise": "XOF",
        "jour": mission.jour,
        "statut": mission.statut,
        "motif_annulation": mission.motif_annulation,
        "client": {
            "id": client.id,
            "nom": client.nom,
            "telephone": (
                client.telephone
                if utilisateur_connecte.id == client.id or participants
                else None
            ),
        },
        "livreur": (
            {
                "id": livreur.id,
                "nom": livreur.nom,
                "telephone": (
                    livreur.telephone
                    if utilisateur_connecte.id == livreur.id or participants
                    else None
                ),
            }
            if livreur
            else None
        ),
        "note": db.query(Evaluation.note).filter(
            Evaluation.mission_id == mission.id
        ).scalar(),
    }


@router.post("/missions/", status_code=status.HTTP_201_CREATED)
def publier_mission(
    donnees: MissionCreate,
    db: Session = Depends(obtenir_db),
    client: Utilisateur = Depends(exiger_role("client")),
):
    mission = Mission(
        client_id=client.id,
        depart=donnees.depart.strip(),
        destination=donnees.destination.strip(),
        description=donnees.description.strip(),
        creneau=donnees.creneau.strip(),
        montant=donnees.montant,
        jour=date.today(),
    )
    db.add(mission)
    db.flush()
    code = creer_code_reception()
    mission.otp_hash = hacher_code_reception(mission.id, code)
    db.commit()
    db.refresh(mission)
    resultat = _vue_mission(mission, db, client)
    resultat["code_reception"] = code
    return resultat


@router.get("/missions/ouvertes/")
def missions_ouvertes(
    db: Session = Depends(obtenir_db),
    livreur: Utilisateur = Depends(exiger_role("livreur")),
):
    missions = (
        db.query(Mission)
        .filter(Mission.statut == "ouverte", Mission.jour == date.today())
        .order_by(Mission.cree_le.desc())
        .all()
    )
    return [_vue_mission(mission, db, livreur) for mission in missions]


@router.get("/missions/mes-missions/")
def mes_missions(
    db: Session = Depends(obtenir_db),
    client: Utilisateur = Depends(exiger_role("client")),
):
    missions = (
        db.query(Mission)
        .filter(Mission.client_id == client.id)
        .order_by(Mission.cree_le.desc())
        .all()
    )
    return [_vue_mission(mission, db, client) for mission in missions]


@router.get("/missions/mes-livraisons/")
def mes_livraisons(
    db: Session = Depends(obtenir_db),
    livreur: Utilisateur = Depends(exiger_role("livreur")),
):
    missions = (
        db.query(Mission)
        .filter(Mission.livreur_id == livreur.id)
        .order_by(Mission.cree_le.desc())
        .all()
    )
    return [_vue_mission(mission, db, livreur) for mission in missions]


@router.post("/missions/{mission_id}/postuler/")
def postuler(
    mission_id: int,
    db: Session = Depends(obtenir_db),
    livreur: Utilisateur = Depends(exiger_role("livreur")),
):
    mission = db.get(Mission, mission_id)
    if mission is None or mission.jour != date.today():
        raise HTTPException(status_code=404, detail="Mission introuvable.")
    if mission.client_id == livreur.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Vous ne pouvez pas postuler à votre propre mission.",
        )

    resultat = db.execute(
        update(Mission)
        .where(Mission.id == mission_id, Mission.statut == "ouverte")
        .values(livreur_id=livreur.id, statut="acceptee")
    )
    if resultat.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cette mission a déjà été prise par un autre livreur.",
        )
    db.commit()
    db.refresh(mission)
    return _vue_mission(mission, db, livreur)


@router.post("/missions/{mission_id}/commencer/")
def commencer_livraison(
    mission_id: int,
    db: Session = Depends(obtenir_db),
    livreur: Utilisateur = Depends(exiger_role("livreur")),
):
    resultat = db.execute(
        update(Mission)
        .where(
            Mission.id == mission_id,
            Mission.livreur_id == livreur.id,
            Mission.statut == "acceptee",
        )
        .values(statut="en_cours")
    )
    if resultat.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cette mission ne peut plus être commencée.",
        )
    db.commit()
    mission = db.get(Mission, mission_id)
    return _vue_mission(mission, db, livreur)


@router.post("/missions/{mission_id}/annuler/")
def annuler_mission(
    mission_id: int,
    donnees: AnnulationCreate,
    db: Session = Depends(obtenir_db),
    utilisateur: Utilisateur = Depends(obtenir_utilisateur_connecte),
):
    mission = db.get(Mission, mission_id)
    if mission is None:
        raise HTTPException(status_code=404, detail="Mission introuvable.")

    if utilisateur.role == "client" and mission.client_id == utilisateur.id:
        if mission.statut not in ("ouverte", "acceptee"):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Un service commencé ne peut plus être annulé.",
            )
        nouveau_statut = "annulee"
        motif = donnees.motif or "Annulée par le client."
        resultat = db.execute(
            update(Mission)
            .where(
                Mission.id == mission_id,
                Mission.client_id == utilisateur.id,
                Mission.statut.in_(("ouverte", "acceptee")),
            )
            .values(statut=nouveau_statut, motif_annulation=motif)
        )
    elif utilisateur.role == "livreur" and mission.livreur_id == utilisateur.id:
        if mission.statut != "acceptee":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Le livreur ne peut annuler qu'avant le début de la mission.",
            )
        if not donnees.motif or len(donnees.motif) < 3:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Un motif d'au moins 3 caractères est obligatoire.",
            )
        nouveau_statut = "ouverte"
        motif = donnees.motif
        resultat = db.execute(
            update(Mission)
            .where(
                Mission.id == mission_id,
                Mission.livreur_id == utilisateur.id,
                Mission.statut == "acceptee",
            )
            .values(
                statut=nouveau_statut,
                livreur_id=None,
                motif_annulation=motif,
            )
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Vous n'êtes pas autorisé à annuler ce service.",
        )

    if resultat.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Le statut du service a changé. Actualisez la liste.",
        )
    db.commit()
    mission = db.get(Mission, mission_id)
    return _vue_mission(mission, db, utilisateur)


@router.post("/missions/{mission_id}/livree/")
def marquer_livree(
    mission_id: int,
    db: Session = Depends(obtenir_db),
    livreur: Utilisateur = Depends(exiger_role("livreur")),
):
    mission = db.get(Mission, mission_id)
    if mission is None or mission.livreur_id != livreur.id:
        raise HTTPException(status_code=404, detail="Livraison introuvable.")
    if mission.statut != "en_cours":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cette livraison ne peut pas être marquée comme livrée.",
        )
    mission.statut = "livree"
    db.commit()
    db.refresh(mission)
    return _vue_mission(mission, db, livreur)


@router.post("/missions/{mission_id}/code-reception/")
def generer_code_reception(
    mission_id: int,
    db: Session = Depends(obtenir_db),
    client: Utilisateur = Depends(exiger_role("client")),
):
    mission = db.get(Mission, mission_id)
    if mission is None or mission.client_id != client.id:
        raise HTTPException(status_code=404, detail="Mission introuvable.")
    if mission.statut not in ("acceptee", "en_cours", "livree"):
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Le code est disponible quand un livreur a accepté le service.",
        )
    code = creer_code_reception()
    mission.otp_hash = hacher_code_reception(mission.id, code)
    mission.tentatives_otp = 0
    db.commit()
    db.refresh(mission)
    return {"code_reception": code}


@router.post("/missions/{mission_id}/confirmer-reception/")
def confirmer_reception(
    mission_id: int,
    donnees: CodeReception,
    db: Session = Depends(obtenir_db),
    livreur: Utilisateur = Depends(exiger_role("livreur")),
):
    mission = db.get(Mission, mission_id)
    if mission is None or mission.livreur_id != livreur.id:
        raise HTTPException(status_code=404, detail="Livraison introuvable.")
    if mission.statut != "livree" or mission.otp_hash is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Le code ne peut être vérifié qu'après le signalement de livraison.",
        )
    if mission.tentatives_otp >= Mission.MAX_TENTATIVES_OTP:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Trop de codes incorrects. Demandez un nouveau code au client.",
        )

    empreinte = mission.otp_hash
    if not verifier_code_reception(mission_id, donnees.code, empreinte):
        resultat = db.execute(
            update(Mission)
            .where(
                Mission.id == mission_id,
                Mission.livreur_id == livreur.id,
                Mission.statut == "livree",
                Mission.otp_hash == empreinte,
                Mission.tentatives_otp < Mission.MAX_TENTATIVES_OTP,
            )
            .values(tentatives_otp=Mission.tentatives_otp + 1)
        )
        db.commit()
        if resultat.rowcount != 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Le code a été renouvelé ou la livraison a déjà été confirmée.",
            )
        mission = db.get(Mission, mission_id)
        if mission.tentatives_otp >= Mission.MAX_TENTATIVES_OTP:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Trop de codes incorrects. Demandez un nouveau code au client.",
            )
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Code de réception incorrect.",
        )

    resultat = db.execute(
        update(Mission)
        .where(
            Mission.id == mission_id,
            Mission.livreur_id == livreur.id,
            Mission.statut == "livree",
            Mission.otp_hash == empreinte,
            Mission.tentatives_otp < Mission.MAX_TENTATIVES_OTP,
        )
        .values(statut="terminee", otp_hash=None)
    )
    if resultat.rowcount != 1:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Le code a été renouvelé ou la livraison a déjà été confirmée.",
        )
    db.commit()
    mission = db.get(Mission, mission_id)
    return _vue_mission(mission, db, livreur)


@router.post("/missions/{mission_id}/noter/")
def noter_livreur(
    mission_id: int,
    donnees: EvaluationCreate,
    db: Session = Depends(obtenir_db),
    client: Utilisateur = Depends(exiger_role("client")),
):
    mission = db.get(Mission, mission_id)
    if mission is None or mission.client_id != client.id:
        raise HTTPException(status_code=404, detail="Mission introuvable.")
    if mission.statut != "terminee" or mission.livreur_id is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Vous pourrez noter le livreur après confirmation.",
        )
    if db.query(Evaluation.id).filter(
        Evaluation.mission_id == mission_id
    ).first():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Cette livraison a déjà été notée.",
        )

    evaluation = Evaluation(
        mission_id=mission.id,
        client_id=client.id,
        livreur_id=mission.livreur_id,
        note=donnees.note,
    )
    db.add(evaluation)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        if db.query(Evaluation.id).filter(
            Evaluation.mission_id == mission_id
        ).first():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Cette livraison a déjà été notée.",
            )
        raise
    return {"message": "Merci pour votre évaluation.", "note": evaluation.note}


@router.get("/livreurs/{livreur_id}/profil/")
def profil_livreur(
    livreur_id: int,
    db: Session = Depends(obtenir_db),
    utilisateur_connecte: Utilisateur = Depends(obtenir_utilisateur_connecte),
):
    if utilisateur_connecte.role != "client" and utilisateur_connecte.id != livreur_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Seuls les clients peuvent consulter un profil de livreur.",
        )
    livreur = db.get(Utilisateur, livreur_id)
    if livreur is None or livreur.role != "livreur":
        raise HTTPException(status_code=404, detail="Livreur introuvable.")

    nombre_livraisons = (
        db.query(func.count(Mission.id))
        .filter(Mission.livreur_id == livreur_id, Mission.statut == "terminee")
        .scalar()
    )
    moyenne, nombre_avis = (
        db.query(func.avg(Evaluation.note), func.count(Evaluation.id))
        .filter(Evaluation.livreur_id == livreur_id)
        .one()
    )
    avis = (
        db.query(Evaluation.note, Evaluation.cree_le)
        .filter(Evaluation.livreur_id == livreur_id)
        .order_by(Evaluation.cree_le.desc())
        .all()
    )
    telephone_visible = utilisateur_connecte.id == livreur.id or (
        utilisateur_connecte.role == "client"
        and db.query(Mission.id)
        .filter(
            Mission.client_id == utilisateur_connecte.id,
            Mission.livreur_id == livreur_id,
            Mission.statut.in_(("acceptee", "en_cours", "livree", "terminee")),
        )
        .first()
        is not None
    )
    return {
        "id": livreur.id,
        "nom": livreur.nom,
        "telephone": livreur.telephone if telephone_visible else None,
        "livraisons_terminees": nombre_livraisons or 0,
        "note_moyenne": round(float(moyenne), 2) if moyenne is not None else None,
        "nombre_avis": nombre_avis,
        "avis": [{"note": note, "cree_le": cree_le} for note, cree_le in avis],
    }

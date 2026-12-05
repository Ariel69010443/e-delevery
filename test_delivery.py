import unittest
from decimal import Decimal

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.main import connexion, inscription
from app.models.mission import Base, Mission
from app.models.utilisateur import Utilisateur
from app.routes.missions import (
    annuler_mission,
    commencer_livraison,
    confirmer_reception,
    generer_code_reception,
    marquer_livree,
    mes_missions,
    mes_livraisons,
    noter_livreur,
    postuler,
    profil_livreur,
    publier_mission,
)
from app.schemas.mission import (
    AnnulationCreate,
    CodeReception,
    EvaluationCreate,
    MissionCreate,
)
from app.schemas.utilisateur import UtilisateurConnexion, UtilisateurCreate


class MissionsTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(bind=self.engine)
        self.session = sessionmaker(bind=self.engine)()
        self.client = Utilisateur(
            nom="Client test",
            telephone="+33123456789",
            email="client@example.com",
            mot_de_passe="hachage",
            role="client",
        )
        self.livreur = Utilisateur(
            nom="Livreur test",
            telephone="+33987654321",
            email="livreur@example.com",
            mot_de_passe="hachage",
            role="livreur",
        )
        self.autre_livreur = Utilisateur(
            nom="Autre livreur",
            telephone="+33000000000",
            email="autre@example.com",
            mot_de_passe="hachage",
            role="livreur",
        )
        self.session.add_all([self.client, self.livreur, self.autre_livreur])
        self.session.commit()

    def tearDown(self):
        self.session.close()
        self.engine.dispose()

    def test_creation_de_compte_et_connexion_avec_role(self):
        donnees = UtilisateurCreate(
            nom="  Nouveau client  ",
            telephone=" +33123456789 ",
            email="nouveau@example.com",
            mot_de_passe="motdepasse123",
            role="client",
        )
        compte = inscription(donnees, db=self.session)
        self.assertEqual(compte["nom"], "Nouveau client")
        self.assertEqual(compte["telephone"], "+33123456789")
        self.assertEqual(compte["role"], "client")

        session = connexion(
            UtilisateurConnexion(
                email="nouveau@example.com",
                mot_de_passe="motdepasse123",
            ),
            db=self.session,
        )
        self.assertEqual(session["token_type"], "bearer")
        self.assertEqual(session["utilisateur"]["role"], "client")

    def test_premier_candidat_livre_et_client_note_une_fois(self):
        with self.assertRaises(ValidationError):
            MissionCreate(
                depart="   ",
                destination="Destination",
                description="Petit colis",
                creneau="09:00 - 12:00",
                montant=Decimal("2500"),
            )

        mission = publier_mission(
            MissionCreate(
                depart="Départ",
                destination="Destination",
                description="Petit colis",
                creneau="09:00 - 12:00",
                montant=Decimal("2500"),
            ),
            db=self.session,
            client=self.client,
        )
        code = mission["code_reception"]
        self.assertRegex(code, r"^\d{6}$")
        self.assertNotIn("otp_hash", mission)
        missions_client = mes_missions(db=self.session, client=self.client)
        self.assertNotIn("code_reception", missions_client[0])

        attribuee = postuler(
            mission["id"], db=self.session, livreur=self.livreur
        )
        self.assertEqual(attribuee["statut"], "acceptee")
        self.assertEqual(attribuee["livreur"]["id"], self.livreur.id)
        self.assertNotIn("code_reception", attribuee)
        mission_client = mes_missions(db=self.session, client=self.client)[0]
        mission_livreur = mes_livraisons(
            db=self.session, livreur=self.livreur
        )[0]
        self.assertEqual(
            mission_client["livreur"]["telephone"], self.livreur.telephone
        )
        self.assertEqual(
            mission_livreur["client"]["telephone"], self.client.telephone
        )

        with self.assertRaises(HTTPException) as erreur:
            postuler(
                mission["id"], db=self.session, livreur=self.autre_livreur
            )
        self.assertEqual(erreur.exception.status_code, 409)

        with self.assertRaises(HTTPException) as erreur:
            noter_livreur(
                mission["id"],
                EvaluationCreate(note=5),
                db=self.session,
                client=self.client,
            )
        self.assertEqual(erreur.exception.status_code, 409)

        with self.assertRaises(HTTPException) as erreur:
            marquer_livree(
                mission["id"], db=self.session, livreur=self.livreur
            )
        self.assertEqual(erreur.exception.status_code, 409)

        commencee = commencer_livraison(
            mission["id"], db=self.session, livreur=self.livreur
        )
        self.assertEqual(commencee["statut"], "en_cours")
        livree = marquer_livree(
            mission["id"], db=self.session, livreur=self.livreur
        )
        self.assertEqual(livree["statut"], "livree")

        code_renouvele = generer_code_reception(
            mission["id"], db=self.session, client=self.client
        )["code_reception"]
        self.assertNotEqual(code, code_renouvele)
        code = code_renouvele

        code_incorrect = f"{(int(code) + 1) % 1_000_000:06d}"
        for tentative in range(1, Mission.MAX_TENTATIVES_OTP + 1):
            with self.assertRaises(HTTPException) as erreur:
                confirmer_reception(
                    mission["id"],
                    CodeReception(code=code_incorrect),
                    db=self.session,
                    livreur=self.livreur,
                )
            expected_status = (
                429
                if tentative == Mission.MAX_TENTATIVES_OTP
                else 400
            )
            self.assertEqual(erreur.exception.status_code, expected_status)

        ancien_code = code
        code = generer_code_reception(
            mission["id"], db=self.session, client=self.client
        )["code_reception"]
        self.assertNotEqual(code, ancien_code)

        terminee = confirmer_reception(
            mission["id"],
            CodeReception(code=code),
            db=self.session,
            livreur=self.livreur,
        )
        self.assertEqual(terminee["statut"], "terminee")

        with self.assertRaises(HTTPException) as erreur:
            confirmer_reception(
                mission["id"],
                CodeReception(code=code),
                db=self.session,
                livreur=self.livreur,
            )
        self.assertEqual(erreur.exception.status_code, 409)

        resultat = noter_livreur(
            mission["id"],
            EvaluationCreate(note=5),
            db=self.session,
            client=self.client,
        )
        self.assertEqual(resultat["note"], 5)

        profil = profil_livreur(
            self.livreur.id,
            db=self.session,
            utilisateur_connecte=self.livreur,
        )
        self.assertEqual(profil["livraisons_terminees"], 1)
        self.assertEqual(profil["note_moyenne"], 5.0)
        self.assertEqual(profil["nombre_avis"], 1)
        self.assertEqual(profil["avis"][0]["note"], 5)
        self.assertEqual(profil["telephone"], self.livreur.telephone)

        with self.assertRaises(HTTPException) as erreur:
            noter_livreur(
                mission["id"],
                EvaluationCreate(note=4),
                db=self.session,
                client=self.client,
            )
        self.assertEqual(erreur.exception.status_code, 409)

    def test_annulations_client_et_livreur_et_reprise_service(self):
        mission = publier_mission(
            MissionCreate(
                depart="Départ",
                destination="Destination",
                description="Colis",
                creneau="Après-midi",
                montant=Decimal("1000"),
            ),
            db=self.session,
            client=self.client,
        )
        mission_id = mission["id"]
        postuler(mission_id, db=self.session, livreur=self.livreur)

        liberee = annuler_mission(
            mission_id,
            AnnulationCreate(motif="Indisponible"),
            db=self.session,
            utilisateur=self.livreur,
        )
        self.assertEqual(liberee["statut"], "ouverte")
        self.assertIsNone(liberee["livreur"])
        self.assertEqual(liberee["motif_annulation"], "Indisponible")

        postuler(mission_id, db=self.session, livreur=self.autre_livreur)
        annulee = annuler_mission(
            mission_id,
            AnnulationCreate(),
            db=self.session,
            utilisateur=self.client,
        )
        self.assertEqual(annulee["statut"], "annulee")
        self.assertEqual(annulee["motif_annulation"], "Annulée par le client.")

        with self.assertRaises(HTTPException) as erreur:
            annuler_mission(
                mission_id,
                AnnulationCreate(),
                db=self.session,
                utilisateur=self.autre_livreur,
            )
        self.assertEqual(erreur.exception.status_code, 409)

    def test_annulation_livreur_refuse_apres_debut(self):
        mission = publier_mission(
            MissionCreate(
                depart="Départ",
                destination="Destination",
                description="Colis",
                creneau="Après-midi",
                montant=Decimal("1000"),
            ),
            db=self.session,
            client=self.client,
        )
        postuler(
            mission["id"], db=self.session, livreur=self.livreur
        )
        commencer_livraison(
            mission["id"], db=self.session, livreur=self.livreur
        )

        with self.assertRaises(HTTPException) as erreur:
            annuler_mission(
                mission["id"],
                AnnulationCreate(motif="Trop tard"),
                db=self.session,
                utilisateur=self.livreur,
            )
        self.assertEqual(erreur.exception.status_code, 409)

        with self.assertRaises(HTTPException) as erreur:
            annuler_mission(
                mission["id"],
                AnnulationCreate(),
                db=self.session,
                utilisateur=self.client,
            )
        self.assertEqual(erreur.exception.status_code, 409)

    def test_client_ne_peut_pas_generer_le_code_dune_autre_mission(self):
        autre_client = Utilisateur(
            nom="Autre client",
            telephone="+33111111111",
            email="autre-client@example.com",
            mot_de_passe="hachage",
            role="client",
        )
        self.session.add(autre_client)
        self.session.commit()
        mission = publier_mission(
            MissionCreate(
                depart="Départ",
                destination="Destination",
                description="Colis",
                creneau="Après-midi",
                montant=Decimal("1000"),
            ),
            db=self.session,
            client=self.client,
        )

        profil_public = profil_livreur(
            self.livreur.id,
            db=self.session,
            utilisateur_connecte=autre_client,
        )
        self.assertIsNone(profil_public["telephone"])

        postuler(
            mission["id"], db=self.session, livreur=self.livreur
        )
        profil_partage = profil_livreur(
            self.livreur.id,
            db=self.session,
            utilisateur_connecte=self.client,
        )
        self.assertEqual(profil_partage["telephone"], self.livreur.telephone)

        with self.assertRaises(HTTPException) as erreur:
            generer_code_reception(
                mission["id"],
                db=self.session,
                client=autre_client,
            )
        self.assertEqual(erreur.exception.status_code, 404)


if __name__ == "__main__":
    unittest.main()

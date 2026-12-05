import unittest

from sqlalchemy import create_engine, inspect, text

from app.database import migrer_missions, migrer_utilisateurs


class MigrationUtilisateurTests(unittest.TestCase):
    def test_ajoute_les_champs_sans_perdre_les_comptes_existants(self):
        engine = create_engine("sqlite:///:memory:")
        with engine.begin() as connexion:
            connexion.execute(
                text(
                    "CREATE TABLE utilisateurs ("
                    "id INTEGER PRIMARY KEY, "
                    "nom VARCHAR(100) NOT NULL, "
                    "email VARCHAR(255) NOT NULL, "
                    "mot_de_passe VARCHAR(255) NOT NULL)"
                )
            )
            connexion.execute(
                text(
                    "INSERT INTO utilisateurs "
                    "(id, nom, email, mot_de_passe) "
                    "VALUES (1, 'Compte existant', 'ancien@example.com', 'hash')"
                )
            )

        migrer_utilisateurs(engine)

        colonnes = {
            colonne["name"] for colonne in inspect(engine).get_columns("utilisateurs")
        }
        self.assertIn("telephone", colonnes)
        self.assertIn("role", colonnes)
        with engine.connect() as connexion:
            compte = connexion.execute(
                text("SELECT nom, role, telephone FROM utilisateurs WHERE id = 1")
            ).one()
        self.assertEqual(compte.nom, "Compte existant")
        self.assertEqual(compte.role, "client")
        self.assertIsNone(compte.telephone)
        engine.dispose()

    def test_ajoute_les_champs_otp_et_annulation_aux_missions_existantes(self):
        engine = create_engine("sqlite:///:memory:")
        with engine.begin() as connexion:
            connexion.execute(
                text("CREATE TABLE missions (id INTEGER PRIMARY KEY)")
            )

        migrer_missions(engine)

        colonnes = {
            colonne["name"] for colonne in inspect(engine).get_columns("missions")
        }
        self.assertIn("otp_hash", colonnes)
        self.assertIn("tentatives_otp", colonnes)
        self.assertIn("motif_annulation", colonnes)
        migrer_missions(engine)
        engine.dispose()


if __name__ == "__main__":
    unittest.main()


import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from app.models.mission import Evaluation, Mission
from app.models.utilisateur import Base

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError(
        "DATABASE_URL is not set. Configure it with your Supabase connection string."
    )

database_url = make_url(DATABASE_URL)
if database_url.drivername == "postgresql":
    database_url = database_url.set(drivername="postgresql+psycopg2")

engine = create_engine(database_url, pool_pre_ping=True, pool_recycle=300)

SessionLocal = sessionmaker(
    bind=engine,
    autoflush=False,
    autocommit=False
)

def tester_connexion():
    with engine.connect() as connexion:
        resultat = connexion.execute(text("SELECT 1"))
        return resultat.scalar()

def creer_tables():
    Base.metadata.create_all(bind=engine)

    migrer_utilisateurs(engine)
    migrer_missions(engine)


def migrer_utilisateurs(base_de_donnees=engine):
    colonnes = {
        colonne["name"]
        for colonne in inspect(base_de_donnees).get_columns("utilisateurs")
    }

    with base_de_donnees.begin() as connexion:
        if "telephone" not in colonnes:
            connexion.execute(
                text("ALTER TABLE utilisateurs ADD COLUMN telephone VARCHAR(30)")
            )
        if "role" not in colonnes:
            connexion.execute(
                text(
                    "ALTER TABLE utilisateurs ADD COLUMN role "
                    "VARCHAR(20) NOT NULL DEFAULT 'client'"
                )
            )


def migrer_missions(base_de_donnees=engine):
    if not inspect(base_de_donnees).has_table("missions"):
        return

    colonnes = {
        colonne["name"]
        for colonne in inspect(base_de_donnees).get_columns("missions")
    }
    with base_de_donnees.begin() as connexion:
        if "otp_hash" not in colonnes:
            connexion.execute(
                text("ALTER TABLE missions ADD COLUMN otp_hash VARCHAR(64)")
            )
        if "tentatives_otp" not in colonnes:
            connexion.execute(
                text(
                    "ALTER TABLE missions ADD COLUMN tentatives_otp "
                    "INTEGER NOT NULL DEFAULT 0"
                )
            )
        if "motif_annulation" not in colonnes:
            connexion.execute(
                text("ALTER TABLE missions ADD COLUMN motif_annulation TEXT")
            )

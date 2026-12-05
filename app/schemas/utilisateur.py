
from typing import Any, Literal

from pydantic import BaseModel, EmailStr, Field, field_validator


class UtilisateurCreate(BaseModel):
    nom: str = Field(min_length=2, max_length=100)
    telephone: str = Field(min_length=5, max_length=30)
    email: EmailStr
    mot_de_passe: str = Field(min_length=8, max_length=128)
    role: Literal["client", "livreur"]

    @field_validator("nom", "telephone", mode="before")
    @classmethod
    def nettoyer_texte(cls, valeur: Any) -> Any:
        return valeur.strip() if isinstance(valeur, str) else valeur


class UtilisateurConnexion(BaseModel):
    email: EmailStr
    mot_de_passe: str = Field(min_length=1, max_length=128)


class UtilisateurPublic(BaseModel):
    id: int
    nom: str
    telephone: str | None
    email: EmailStr
    role: Literal["client", "livreur"]

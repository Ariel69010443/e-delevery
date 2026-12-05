from decimal import Decimal
from typing import Any

from pydantic import BaseModel, Field, field_validator


class MissionCreate(BaseModel):
    depart: str = Field(min_length=2, max_length=200)
    destination: str = Field(min_length=2, max_length=200)
    description: str = Field(min_length=2, max_length=2000)
    creneau: str = Field(min_length=2, max_length=50)
    montant: Decimal = Field(ge=0, max_digits=10, decimal_places=2)

    @field_validator("depart", "destination", "description", "creneau", mode="before")
    @classmethod
    def nettoyer_texte(cls, valeur: Any) -> Any:
        return valeur.strip() if isinstance(valeur, str) else valeur


class EvaluationCreate(BaseModel):
    note: int = Field(ge=1, le=5)


class CodeReception(BaseModel):
    code: str = Field(pattern=r"^\d{6}$")


class AnnulationCreate(BaseModel):
    motif: str | None = Field(default=None, max_length=500)

    @field_validator("motif", mode="before")
    @classmethod
    def nettoyer_motif(cls, valeur: Any) -> Any:
        return valeur.strip() if isinstance(valeur, str) else valeur

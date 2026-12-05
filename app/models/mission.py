from datetime import date, datetime, timezone
from decimal import Decimal
from typing import ClassVar

from sqlalchemy import (
    Date,
    DateTime,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.models.utilisateur import Base


class Mission(Base):
    __tablename__ = "missions"
    MAX_TENTATIVES_OTP: ClassVar[int] = 5

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    client_id: Mapped[int] = mapped_column(
        ForeignKey("utilisateurs.id"), nullable=False, index=True
    )
    livreur_id: Mapped[int | None] = mapped_column(
        ForeignKey("utilisateurs.id"), nullable=True, index=True
    )
    depart: Mapped[str] = mapped_column(String(200), nullable=False)
    destination: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    creneau: Mapped[str] = mapped_column(String(50), nullable=False)
    montant: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    jour: Mapped[date] = mapped_column(Date, nullable=False, default=date.today)
    statut: Mapped[str] = mapped_column(String(20), nullable=False, default="ouverte")
    otp_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    tentatives_otp: Mapped[int] = mapped_column(nullable=False, default=0)
    motif_annulation: Mapped[str | None] = mapped_column(Text, nullable=True)
    cree_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )


class Evaluation(Base):
    __tablename__ = "evaluations"
    __table_args__ = (
        UniqueConstraint("mission_id", name="uq_evaluation_mission"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, index=True)
    mission_id: Mapped[int] = mapped_column(
        ForeignKey("missions.id"), nullable=False, index=True
    )
    client_id: Mapped[int] = mapped_column(
        ForeignKey("utilisateurs.id"), nullable=False
    )
    livreur_id: Mapped[int] = mapped_column(
        ForeignKey("utilisateurs.id"), nullable=False, index=True
    )
    note: Mapped[int] = mapped_column(nullable=False)
    cree_le: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc)
    )

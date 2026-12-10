from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


class Dossier(Base):
    __tablename__ = "dossiers"

    id: Mapped[int] = mapped_column(primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    raison_sociale: Mapped[str] = mapped_column(String(200))
    devise: Mapped[str] = mapped_column(String(8), default="XOF")
    taux_tva_defaut: Mapped[Decimal] = mapped_column(Numeric(5, 2), default=18)
    tva_automatique: Mapped[bool] = mapped_column(Boolean, default=False)
    exercice_courant: Mapped[int | None] = mapped_column(Integer, nullable=True)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    exercices: Mapped[list[Exercice]] = relationship(back_populates="dossier", cascade="all, delete-orphan")
    journaux: Mapped[list[Journal]] = relationship(back_populates="dossier", cascade="all, delete-orphan")


class Exercice(Base):
    __tablename__ = "exercices"
    __table_args__ = (UniqueConstraint("dossier_id", "date_debut", name="uq_exercice_debut"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    dossier_id: Mapped[int] = mapped_column(ForeignKey("dossiers.id", ondelete="CASCADE"), index=True)
    date_debut: Mapped[date] = mapped_column(Date)
    date_fin: Mapped[date] = mapped_column(Date)
    libelle: Mapped[str] = mapped_column(String(100), default="")
    statut: Mapped[str] = mapped_column(String(20), default="ouvert")

    dossier: Mapped[Dossier] = relationship(back_populates="exercices")


class PlanCompte(Base):
    __tablename__ = "plan_comptable"

    id: Mapped[int] = mapped_column(primary_key=True)
    numero: Mapped[str] = mapped_column(String(10), unique=True, index=True)
    intitule: Mapped[str] = mapped_column(String(300))
    classe: Mapped[int] = mapped_column(Integer, index=True)
    numero_parent: Mapped[str | None] = mapped_column(String(10), nullable=True)
    sens_normal: Mapped[str] = mapped_column(String(10), default="debit")
    mouvementable: Mapped[bool] = mapped_column(Boolean, default=True)
    nature: Mapped[str] = mapped_column(String(20), default="bilan")
    referentiel: Mapped[str] = mapped_column(String(40), default="syscohada-2018")

    __table_args__ = (
        Index("ix_plan_comptable_intitule_trgm", "intitule", postgresql_using="gin", postgresql_ops={"intitule": "gin_trgm_ops"}),
    )


class Journal(Base):
    __tablename__ = "journaux"
    __table_args__ = (UniqueConstraint("dossier_id", "code", name="uq_journal_dossier_code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    dossier_id: Mapped[int] = mapped_column(ForeignKey("dossiers.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(10))
    libelle: Mapped[str] = mapped_column(String(100))

    dossier: Mapped[Dossier] = relationship(back_populates="journaux")


class RegleImputation(Base):
    __tablename__ = "regles_imputation"

    id: Mapped[int] = mapped_column(primary_key=True)
    code_type: Mapped[str] = mapped_column(String(60), unique=True, index=True)
    journal_code: Mapped[str] = mapped_column(String(10))
    # Ces colonnes peuvent contenir des jetons de règle (PAIEMENT, PAIEMENT_OU_CLIENT…)
    # résolus vers un compte réel au moment de l'imputation.
    compte_debit: Mapped[str] = mapped_column(String(60))
    compte_credit: Mapped[str] = mapped_column(String(60))
    compte_tva_debit: Mapped[str | None] = mapped_column(String(60), nullable=True)
    compte_tva_credit: Mapped[str | None] = mapped_column(String(60), nullable=True)
    libelle_pedagogique: Mapped[str] = mapped_column(Text)
    priorite: Mapped[int] = mapped_column(Integer, default=100)
    actif: Mapped[bool] = mapped_column(Boolean, default=True)


class HistoriqueFournisseur(Base):
    __tablename__ = "historique_fournisseurs"
    __table_args__ = (UniqueConstraint("dossier_id", "tiers_normalise", name="uq_hist_tiers"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    dossier_id: Mapped[int] = mapped_column(ForeignKey("dossiers.id", ondelete="CASCADE"), index=True)
    tiers_normalise: Mapped[str] = mapped_column(String(120))
    compte_numero: Mapped[str] = mapped_column(String(10))
    occurrences: Mapped[int] = mapped_column(Integer, default=0)
    derniere_utilisation: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class Suggestion(Base):
    __tablename__ = "suggestions"

    id: Mapped[int] = mapped_column(primary_key=True)
    dossier_id: Mapped[int] = mapped_column(ForeignKey("dossiers.id", ondelete="CASCADE"), index=True)
    exercice_id: Mapped[int] = mapped_column(ForeignKey("exercices.id", ondelete="CASCADE"), index=True)
    statut: Mapped[str] = mapped_column(String(20), default="proposee", index=True)
    type_operation: Mapped[str] = mapped_column(String(60))
    date_operation: Mapped[date] = mapped_column(Date)
    libelle: Mapped[str] = mapped_column(String(400))
    reference_piece: Mapped[str | None] = mapped_column(String(80), nullable=True)
    journal_code: Mapped[str] = mapped_column(String(10), default="OD")
    tiers: Mapped[str | None] = mapped_column(String(200), nullable=True)
    score: Mapped[Decimal] = mapped_column(Numeric(4, 3), default=0)
    justification: Mapped[str] = mapped_column(Text, default="")
    question: Mapped[str | None] = mapped_column(Text, nullable=True)
    regle_id: Mapped[int | None] = mapped_column(ForeignKey("regles_imputation.id"), nullable=True)
    total_debit: Mapped[Decimal] = mapped_column(Numeric(20, 0), default=0)
    total_credit: Mapped[Decimal] = mapped_column(Numeric(20, 0), default=0)
    cree_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    lignes: Mapped[list[SuggestionLigne]] = relationship(
        back_populates="suggestion", cascade="all, delete-orphan", order_by="SuggestionLigne.ordre"
    )


class SuggestionLigne(Base):
    __tablename__ = "suggestion_lignes"

    id: Mapped[int] = mapped_column(primary_key=True)
    suggestion_id: Mapped[int] = mapped_column(ForeignKey("suggestions.id", ondelete="CASCADE"), index=True)
    compte_numero: Mapped[str] = mapped_column(ForeignKey("plan_comptable.numero"), index=True)
    libelle: Mapped[str] = mapped_column(String(300))
    debit: Mapped[Decimal] = mapped_column(Numeric(20, 0), default=0)
    credit: Mapped[Decimal] = mapped_column(Numeric(20, 0), default=0)
    sens: Mapped[str] = mapped_column(String(10), default="debit")
    ordre: Mapped[int] = mapped_column(Integer, default=0)

    suggestion: Mapped[Suggestion] = relationship(back_populates="lignes")


class EcritureValidee(Base):
    __tablename__ = "ecritures_validees"

    id: Mapped[int] = mapped_column(primary_key=True)
    dossier_id: Mapped[int] = mapped_column(ForeignKey("dossiers.id", ondelete="CASCADE"), index=True)
    exercice_id: Mapped[int] = mapped_column(ForeignKey("exercices.id", ondelete="CASCADE"), index=True)
    suggestion_id: Mapped[int] = mapped_column(ForeignKey("suggestions.id", ondelete="CASCADE"), unique=True)
    type_operation: Mapped[str] = mapped_column(String(60))
    date_operation: Mapped[date] = mapped_column(Date, index=True)
    libelle: Mapped[str] = mapped_column(String(400))
    reference_piece: Mapped[str | None] = mapped_column(String(80), nullable=True)
    journal_code: Mapped[str] = mapped_column(String(10), index=True)
    tiers: Mapped[str | None] = mapped_column(String(200), nullable=True)
    total_debit: Mapped[Decimal] = mapped_column(Numeric(20, 0), default=0)
    total_credit: Mapped[Decimal] = mapped_column(Numeric(20, 0), default=0)
    validee_le: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    validee_par: Mapped[str] = mapped_column(String(120), default="comptable")

    lignes: Mapped[list[EcritureLigne]] = relationship(
        back_populates="ecriture", cascade="all, delete-orphan", order_by="EcritureLigne.ordre"
    )


class EcritureLigne(Base):
    __tablename__ = "ecriture_lignes"

    id: Mapped[int] = mapped_column(primary_key=True)
    ecriture_id: Mapped[int] = mapped_column(ForeignKey("ecritures_validees.id", ondelete="CASCADE"), index=True)
    compte_numero: Mapped[str] = mapped_column(ForeignKey("plan_comptable.numero"), index=True)
    libelle: Mapped[str] = mapped_column(String(300))
    debit: Mapped[Decimal] = mapped_column(Numeric(20, 0), default=0)
    credit: Mapped[Decimal] = mapped_column(Numeric(20, 0), default=0)
    sens: Mapped[str] = mapped_column(String(10), default="debit")
    ordre: Mapped[int] = mapped_column(Integer, default=0)

    ecriture: Mapped[EcritureValidee] = relationship(back_populates="lignes")


class MaquetteBilan(Base):
    __tablename__ = "maquette_bilan"
    __table_args__ = (UniqueConstraint("version", "code_ligne", "prefixe_compte", name="uq_maquette_ligne_prefixe"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    version: Mapped[str] = mapped_column(String(40), default="syscohada-2018-simplifie")
    code_ligne: Mapped[str] = mapped_column(String(10))
    libelle: Mapped[str] = mapped_column(String(160))
    cote: Mapped[str] = mapped_column(String(10))  # actif | passif
    rang: Mapped[int] = mapped_column(Integer, default=0)
    prefixe_compte: Mapped[str | None] = mapped_column(String(10), nullable=True)
    colonne: Mapped[str] = mapped_column(String(20), default="brut")  # brut | amortissement | total
    niveau: Mapped[str] = mapped_column(String(20), default="detail")  # detail | total

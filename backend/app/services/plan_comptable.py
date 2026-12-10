from __future__ import annotations

import re
import unicodedata

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from ..models import PlanCompte


class CompteIntrouvable(ValueError):
    pass


class CompteNonMouvementable(ValueError):
    pass


def normaliser_tiers(tiers: str | None) -> str:
    if not tiers:
        return ""
    texte = unicodedata.normalize("NFKD", tiers)
    texte = "".join(c for c in texte if not unicodedata.combining(c))
    texte = texte.upper()
    texte = re.sub(r"[^A-Z0-9]+", " ", texte)
    return re.sub(r"\s+", " ", texte).strip()


def rechercher(db: Session, q: str, classe: int | None = None, limit: int = 40) -> list[PlanCompte]:
    q = (q or "").strip()
    stmt = select(PlanCompte)
    if classe is not None:
        stmt = stmt.where(PlanCompte.classe == classe)
    if q:
        if q.isdigit():
            stmt = stmt.where(
                or_(PlanCompte.numero.like(f"{q}%"), PlanCompte.intitule.ilike(f"%{q}%"))
            )
        else:
            stmt = stmt.where(PlanCompte.intitule.ilike(f"%{q}%"))
        stmt = stmt.order_by(
            func.similarity(PlanCompte.intitule, q).desc(),
            func.length(PlanCompte.numero),
            PlanCompte.numero,
        )
    else:
        stmt = stmt.order_by(func.length(PlanCompte.numero), PlanCompte.numero)
    return list(db.scalars(stmt.limit(limit)))


def obtenir(db: Session, numero: str) -> PlanCompte | None:
    return db.scalar(select(PlanCompte).where(PlanCompte.numero == str(numero)))


def exiger_compte(db: Session, numero: str) -> PlanCompte:
    compte = obtenir(db, numero)
    if compte is None:
        raise CompteIntrouvable(f"Le compte {numero} n'existe pas dans le plan comptable.")
    if not compte.mouvementable:
        raise CompteNonMouvementable(
            f"Le compte {numero} est un compte de regroupement et ne peut pas être mouvementé."
        )
    return compte


def lister_classe(db: Session, classe: int, limit: int = 500) -> list[PlanCompte]:
    stmt = (
        select(PlanCompte)
        .where(PlanCompte.classe == classe)
        .order_by(func.length(PlanCompte.numero), PlanCompte.numero)
        .limit(limit)
    )
    return list(db.scalars(stmt))

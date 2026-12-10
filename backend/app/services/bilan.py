from __future__ import annotations

from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..models import Dossier, EcritureLigne, EcritureValidee, Exercice, MaquetteBilan, PlanCompte
from ..schemas import BilanLigne, BilanOut, DossierOut, ExerciceOut
from .maquette import VERSION_MAQUETTE


def _soldes(db: Session, dossier_id: int, exercice_id: int) -> dict[str, Decimal]:
    stmt = (
        select(
            EcritureLigne.compte_numero,
            func.sum(EcritureLigne.debit - EcritureLigne.credit),
        )
        .join(EcritureValidee, EcritureValidee.id == EcritureLigne.ecriture_id)
        .where(EcritureValidee.dossier_id == dossier_id, EcritureValidee.exercice_id == exercice_id)
        .group_by(EcritureLigne.compte_numero)
    )
    return {numero: Decimal(solde or 0) for numero, solde in db.execute(stmt)}


def _resultat(db: Session, dossier_id: int, exercice_id: int) -> Decimal:
    stmt = (
        select(func.sum(EcritureLigne.credit - EcritureLigne.debit))
        .join(EcritureValidee, EcritureValidee.id == EcritureLigne.ecriture_id)
        .join(PlanCompte, PlanCompte.numero == EcritureLigne.compte_numero)
        .where(
            EcritureValidee.dossier_id == dossier_id,
            EcritureValidee.exercice_id == exercice_id,
            PlanCompte.classe.in_([6, 7, 8]),
        )
    )
    return Decimal(db.scalar(stmt) or 0)


def generer_bilan(db: Session, dossier: Dossier, exercice: Exercice) -> BilanOut:
    rows = list(
        db.scalars(
            select(MaquetteBilan)
            .where(MaquetteBilan.version == VERSION_MAQUETTE)
            .order_by(MaquetteBilan.cote, MaquetteBilan.rang)
        )
    )
    details = [r for r in rows if r.niveau == "detail" and r.prefixe_compte]
    # Le préfixe le plus long gagne (409 avant 40, 443 avant 44, etc.).
    details.sort(key=lambda r: len(r.prefixe_compte or ""), reverse=True)

    soldes = _soldes(db, dossier.id, exercice.id)
    resultat = _resultat(db, dossier.id, exercice.id)

    agregat: dict[str, dict[str, Decimal]] = {}
    for numero, solde in soldes.items():
        row = next((r for r in details if numero.startswith(r.prefixe_compte or "")), None)
        if row is None:
            continue
        bucket = agregat.setdefault(row.code_ligne, {"brut": Decimal(0), "amortissement": Decimal(0)})
        if row.cote == "actif":
            valeur = solde if row.colonne == "brut" else -solde
        else:
            valeur = -solde
        bucket[row.colonne] += valeur

    # Le résultat de l'exercice est ajouté aux capitaux propres (ligne CD).
    agregat.setdefault("CD", {"brut": Decimal(0), "amortissement": Decimal(0)})
    agregat["CD"]["brut"] += resultat

    totals: dict[str, dict[str, Decimal]] = {}
    for cote in ("actif", "passif"):
        since = {"brut": Decimal(0), "amortissement": Decimal(0)}
        tous = {"brut": Decimal(0), "amortissement": Decimal(0)}
        for row in sorted([r for r in rows if r.cote == cote], key=lambda r: r.rang):
            if row.niveau == "detail":
                valeurs = agregat.get(row.code_ligne, {"brut": Decimal(0), "amortissement": Decimal(0)})
                # Une ligne de détail peut regrouper plusieurs préfixes : on ne
                # l'ajoute qu'une fois par code, lors de la première occurrence.
                if row.rang == min(r.rang for r in details if r.cote == cote and r.code_ligne == row.code_ligne):
                    since["brut"] += valeurs["brut"]
                    since["amortissement"] += valeurs["amortissement"]
                    tous["brut"] += valeurs["brut"]
                    tous["amortissement"] += valeurs["amortissement"]
            else:
                if row.code_ligne in ("BZ", "DP"):
                    totals[row.code_ligne] = dict(tous)
                else:
                    totals[row.code_ligne] = dict(since)
                since = {"brut": Decimal(0), "amortissement": Decimal(0)}

    def ligne_out(row: MaquetteBilan) -> BilanLigne:
        if row.niveau == "total":
            valeurs = totals.get(row.code_ligne, {"brut": Decimal(0), "amortissement": Decimal(0)})
            net = valeurs["brut"] - valeurs["amortissement"]
            return BilanLigne(
                code_ligne=row.code_ligne,
                libelle=row.libelle,
                niveau="total",
                brut=net,
                amortissement=Decimal(0),
                net=net,
            )
        valeurs = agregat.get(row.code_ligne, {"brut": Decimal(0), "amortissement": Decimal(0)})
        brut = valeurs["brut"]
        amort = valeurs["amortissement"]
        return BilanLigne(
            code_ligne=row.code_ligne,
            libelle=row.libelle,
            niveau="detail",
            brut=brut,
            amortissement=amort,
            net=brut - amort,
        )

    def lignes_cote(cote: str) -> list[BilanLigne]:
        resultat_lignes: list[BilanLigne] = []
        vus: set[str] = set()
        for row in sorted([r for r in rows if r.cote == cote], key=lambda r: r.rang):
            if row.niveau == "detail":
                if row.code_ligne in vus:
                    continue
                vus.add(row.code_ligne)
            resultat_lignes.append(ligne_out(row))
        return resultat_lignes

    actif = lignes_cote("actif")
    passif = lignes_cote("passif")

    total_actif_net = totals.get("BZ", {"brut": Decimal(0), "amortissement": Decimal(0)})["brut"]
    total_actif_net -= totals.get("BZ", {"brut": Decimal(0), "amortissement": Decimal(0)})["amortissement"]
    total_passif = totals.get("DP", {"brut": Decimal(0), "amortissement": Decimal(0)})["brut"]
    total_passif -= totals.get("DP", {"brut": Decimal(0), "amortissement": Decimal(0)})["amortissement"]
    ecart = total_actif_net - total_passif

    return BilanOut(
        dossier=DossierOut.model_validate(dossier),
        exercice=ExerciceOut.model_validate(exercice),
        actif=actif,
        passif=passif,
        total_actif_net=total_actif_net,
        total_passif=total_passif,
        resultat=resultat,
        ecart=ecart,
        equilibre=ecart == 0,
        version_maquette=VERSION_MAQUETTE,
        referentiel_incomplet=False,
    )

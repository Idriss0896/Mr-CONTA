from __future__ import annotations

import csv
from datetime import date
from decimal import Decimal

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from .config import DATA_DIR
from .db import Base, SessionLocal, engine
from .models import Dossier, Exercice, Journal, MaquetteBilan, PlanCompte, RegleImputation
from .services.maquette import MAQUETTE_ROWS, VERSION_MAQUETTE
from .services.regles import REGLES_DEFAUT


def sens_normal(numero: str) -> str:
    classe = int(numero[0])
    if numero.startswith(("28", "29", "39", "49", "59")):
        return "credit"
    if classe == 1:
        return "credit"
    if classe == 2:
        return "debit"
    if classe == 3:
        return "debit"
    if classe == 4:
        if numero.startswith("41"):
            return "debit"
        if numero.startswith("40"):
            return "credit"
        if numero.startswith(("445", "449")):
            return "debit"
        return "credit"
    if classe == 5:
        return "debit"
    if classe == 6:
        return "debit"
    if classe == 7:
        return "credit"
    if classe == 8:
        return "debit" if numero.startswith(("81", "83", "85", "87", "89")) else "credit"
    return "debit"


def importer_plan(db: Session) -> int:
    chemin = DATA_DIR / "plan_comptable.csv"
    with chemin.open("r", encoding="utf-8", newline="") as f:
        lecteur = csv.DictReader(f, delimiter=";")
        lignes = [(r["numero"].strip(), r["intitule"].strip()) for r in lecteur if r.get("numero")]
    numeros = {n for n, _ in lignes}
    existants = {c.numero: c for c in db.scalars(select(PlanCompte))}
    for numero, intitule in lignes:
        parent = None
        for taille in range(len(numero) - 1, 0, -1):
            candidat = numero[:taille]
            if candidat in numeros:
                parent = candidat
                break
        champs = dict(
            intitule=intitule[:300],
            classe=int(numero[0]),
            numero_parent=parent,
            sens_normal=sens_normal(numero),
            mouvementable=len(numero) >= 3,
            nature="bilan" if int(numero[0]) <= 5 else ("gestion" if int(numero[0]) <= 8 else "analytique"),
            referentiel="syscohada-2018",
        )
        if numero in existants:
            for k, v in champs.items():
                setattr(existants[numero], k, v)
        else:
            db.add(PlanCompte(numero=numero, **champs))
    db.commit()
    return len(lignes)


def importer_maquette(db: Session) -> int:
    existants = {
        (m.code_ligne, m.prefixe_compte or ""): m
        for m in db.scalars(select(MaquetteBilan).where(MaquetteBilan.version == VERSION_MAQUETTE))
    }
    for row in MAQUETTE_ROWS:
        cle = (row["code_ligne"], row["prefixe_compte"] or "")
        champs = dict(
            libelle=row["libelle"],
            cote=row["cote"],
            rang=row["rang"],
            colonne=row["colonne"],
            niveau=row["niveau"],
        )
        if cle in existants:
            for k, v in champs.items():
                setattr(existants[cle], k, v)
        else:
            db.add(
                MaquetteBilan(
                    version=VERSION_MAQUETTE,
                    code_ligne=row["code_ligne"],
                    prefixe_compte=row["prefixe_compte"] or None,
                    **champs,
                )
            )
    db.commit()
    return len(MAQUETTE_ROWS)


def importer_regles(db: Session) -> int:
    existants = {r.code_type: r for r in db.scalars(select(RegleImputation))}
    comptes = {c.numero for c in db.scalars(select(PlanCompte))}
    for regle in REGLES_DEFAUT:
        comptes_fixes = [
            v
            for v in (
                regle["compte_debit"],
                regle["compte_credit"],
                regle["compte_tva_debit"],
                regle["compte_tva_credit"],
            )
            if v and not v.startswith("PAIEMENT")
        ]
        actif = all(c in comptes for c in comptes_fixes)
        champs = dict(
            journal_code=regle["journal_code"],
            compte_debit=regle["compte_debit"],
            compte_credit=regle["compte_credit"],
            compte_tva_debit=regle["compte_tva_debit"],
            compte_tva_credit=regle["compte_tva_credit"],
            libelle_pedagogique=regle["libelle_pedagogique"],
            priorite=regle["priorite"],
            actif=actif,
        )
        if regle["code_type"] in existants:
            for k, v in champs.items():
                setattr(existants[regle["code_type"]], k, v)
        else:
            db.add(RegleImputation(code_type=regle["code_type"], **champs))
    db.commit()
    return len(REGLES_DEFAUT)


def importer_dossier_demo(db: Session) -> Dossier:
    dossier = db.scalar(select(Dossier).where(Dossier.code == "SAHEL"))
    if dossier is None:
        dossier = Dossier(
            code="SAHEL",
            raison_sociale="Sahel Distribution SARL",
            devise="XOF",
            taux_tva_defaut=Decimal("18"),
            tva_automatique=False,
            exercice_courant=2026,
        )
        db.add(dossier)
        db.flush()
    exercice = db.scalar(
        select(Exercice).where(
            Exercice.dossier_id == dossier.id,
            Exercice.date_debut == date(2026, 1, 1),
        )
    )
    if exercice is None:
        db.add(
            Exercice(
                dossier_id=dossier.id,
                date_debut=date(2026, 1, 1),
                date_fin=date(2026, 12, 31),
                libelle="Exercice 2026",
                statut="ouvert",
            )
        )
    journaux = {
        "ACH": "Journal des achats",
        "VTE": "Journal des ventes",
        "BQ": "Journal de banque",
        "CAI": "Journal de caisse",
        "OD": "Opérations diverses",
    }
    existants = {j.code for j in db.scalars(select(Journal).where(Journal.dossier_id == dossier.id))}
    for code, libelle in journaux.items():
        if code not in existants:
            db.add(Journal(dossier_id=dossier.id, code=code, libelle=libelle))
    db.commit()
    db.refresh(dossier)
    return dossier


def seed(db: Session) -> dict:
    db.execute(text("CREATE EXTENSION IF NOT EXISTS pg_trgm"))
    db.commit()
    nb_plan = importer_plan(db)
    nb_maquette = importer_maquette(db)
    nb_regles = importer_regles(db)
    dossier = importer_dossier_demo(db)
    return {
        "plan_comptable": nb_plan,
        "maquette_bilan": nb_maquette,
        "regles_imputation": nb_regles,
        "dossier_demo": dossier.code,
    }


def main() -> None:
    Base.metadata.create_all(bind=engine)
    with SessionLocal() as db:
        resultat = seed(db)
    print("Seed terminé :", resultat)


if __name__ == "__main__":
    main()

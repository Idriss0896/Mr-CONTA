from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import (
    Dossier,
    EcritureLigne,
    EcritureValidee,
    HistoriqueFournisseur,
    PlanCompte,
    Suggestion,
    SuggestionLigne,
)
from .plan_comptable import normaliser_tiers


class ValidationRefusee(ValueError):
    pass


def valider_suggestion(
    db: Session, suggestion_id: int, confirme: bool, validee_par: str = "comptable"
) -> EcritureValidee:
    if not confirme:
        raise ValidationRefusee("La validation exige une confirmation explicite (confirme=true).")
    suggestion = db.get(Suggestion, suggestion_id)
    if suggestion is None:
        raise ValidationRefusee("Suggestion introuvable.")
    existante = db.scalar(select(EcritureValidee).where(EcritureValidee.suggestion_id == suggestion_id))
    if existante:
        return existante
    if suggestion.statut not in ("proposee", "ambigue"):
        raise ValidationRefusee("Cette suggestion n'est plus validable.")
    if not suggestion.lignes:
        raise ValidationRefusee("Une suggestion sans ligne comptable ne peut pas être validée.")

    total_debit = sum((l.debit for l in suggestion.lignes), Decimal(0))
    total_credit = sum((l.credit for l in suggestion.lignes), Decimal(0))
    if total_debit != total_credit:
        raise ValidationRefusee(
            f"Écriture déséquilibrée : débit {total_debit} ≠ crédit {total_credit}."
        )
    for ligne in suggestion.lignes:
        compte = db.scalar(select(PlanCompte).where(PlanCompte.numero == ligne.compte_numero))
        if compte is None or not compte.mouvementable:
            raise ValidationRefusee(f"Compte invalide dans la suggestion : {ligne.compte_numero}.")

    ecriture = EcritureValidee(
        dossier_id=suggestion.dossier_id,
        exercice_id=suggestion.exercice_id,
        suggestion_id=suggestion.id,
        type_operation=suggestion.type_operation,
        date_operation=suggestion.date_operation,
        libelle=suggestion.libelle,
        reference_piece=suggestion.reference_piece,
        journal_code=suggestion.journal_code,
        tiers=suggestion.tiers,
        total_debit=total_debit,
        total_credit=total_credit,
        validee_par=validee_par,
    )
    db.add(ecriture)
    db.flush()
    for ligne in suggestion.lignes:
        db.add(
            EcritureLigne(
                ecriture_id=ecriture.id,
                compte_numero=ligne.compte_numero,
                libelle=ligne.libelle,
                debit=ligne.debit,
                credit=ligne.credit,
                sens=ligne.sens,
                ordre=ligne.ordre,
            )
        )
    suggestion.statut = "validee"

    # Mémoire fournisseur : mise à jour uniquement après validation humaine.
    if suggestion.tiers:
        compte_tiers = next(
            (
                l.compte_numero
                for l in suggestion.lignes
                if l.compte_numero.startswith(("401", "404", "411"))
            ),
            None,
        )
        if compte_tiers:
            hist = db.scalar(
                select(HistoriqueFournisseur).where(
                    HistoriqueFournisseur.dossier_id == suggestion.dossier_id,
                    HistoriqueFournisseur.tiers_normalise == normaliser_tiers(suggestion.tiers),
                )
            )
            if hist is None:
                hist = HistoriqueFournisseur(
                    dossier_id=suggestion.dossier_id,
                    tiers_normalise=normaliser_tiers(suggestion.tiers),
                    compte_numero=compte_tiers,
                    occurrences=0,
                )
                db.add(hist)
            hist.occurrences += 1
            hist.derniere_utilisation = datetime.now()

    db.commit()
    db.refresh(ecriture)
    return ecriture


def rejeter_suggestion(db: Session, suggestion_id: int) -> Suggestion:
    suggestion = db.get(Suggestion, suggestion_id)
    if suggestion is None:
        raise ValidationRefusee("Suggestion introuvable.")
    if suggestion.statut == "validee":
        raise ValidationRefusee("Une suggestion déjà validée ne peut pas être rejetée.")
    suggestion.statut = "rejetee"
    db.commit()
    db.refresh(suggestion)
    return suggestion

from __future__ import annotations

from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import Dossier, Exercice, HistoriqueFournisseur, PlanCompte, RegleImputation, Suggestion, SuggestionLigne
from ..schemas import OperationIn
from . import nlp
from .plan_comptable import exiger_compte, normaliser_tiers
from .regles import REGLES_PAR_TYPE, TYPES_LIBELLES

CENT = Decimal("1")
COMPTE_PAIEMENT = {"caisse": "571", "banque": "521", "mobile": "552"}


def _fmt(montant: Decimal) -> str:
    return f"{int(montant):,}".replace(",", " ")


def _regle(db: Session, code_type: str) -> dict:
    ligne = db.scalar(select(RegleImputation).where(RegleImputation.code_type == code_type, RegleImputation.actif.is_(True)))
    if ligne:
        return {
            "code_type": ligne.code_type,
            "journal_code": ligne.journal_code,
            "compte_debit": ligne.compte_debit,
            "compte_credit": ligne.compte_credit,
            "compte_tva_debit": ligne.compte_tva_debit,
            "compte_tva_credit": ligne.compte_tva_credit,
            "libelle_pedagogique": ligne.libelle_pedagogique,
            "id": ligne.id,
        }
    return dict(REGLES_PAR_TYPE[code_type])


def _journal(code_type: str, moyen: str | None, defaut: str) -> str:
    if code_type.startswith("achat") or code_type == "charge_diverse":
        if moyen == "credit":
            return "ACH"
        if moyen == "caisse":
            return "CAI"
        if moyen in ("banque", "mobile"):
            return "BQ"
    if code_type.startswith("vente") or code_type == "produit_divers":
        if moyen == "credit":
            return "VTE"
        if moyen == "caisse":
            return "CAI"
        if moyen in ("banque", "mobile"):
            return "BQ"
    if code_type in (
        "reglement_fournisseur",
        "reglement_immobilisation",
        "encaissement_client",
        "paiement_loyer",
        "paiement_salaire",
        "emprunt_recu",
        "remboursement_emprunt",
    ):
        return "CAI" if moyen == "caisse" else "BQ"
    if code_type == "virement_banque_caisse":
        return "BQ"
    return defaut


def _resoudre(token: str, moyen: str | None) -> str:
    paiement = COMPTE_PAIEMENT.get(moyen or "")
    if token == "PAIEMENT":
        if not paiement:
            raise ValueError("Le moyen de règlement est requis pour cette opération.")
        return paiement
    if token == "PAIEMENT_OU_FOURNISSEUR":
        return paiement or "401"
    if token == "PAIEMENT_OU_FOURNISSEUR_IMMO":
        return paiement or "404"
    if token == "PAIEMENT_OU_CLIENT":
        return paiement or "411"
    return token


def _compte_tiers(db: Session, dossier_id: int, tiers: str | None, code_type: str, defaut: str) -> str:
    if not tiers:
        return defaut
    hist = db.scalar(
        select(HistoriqueFournisseur).where(
            HistoriqueFournisseur.dossier_id == dossier_id,
            HistoriqueFournisseur.tiers_normalise == normaliser_tiers(tiers),
        )
    )
    if hist:
        if code_type == "reglement_fournisseur" and hist.compte_numero.startswith(("401", "404")):
            return hist.compte_numero
        if code_type == "encaissement_client" and hist.compte_numero.startswith("411"):
            return hist.compte_numero
    return defaut


def _ligne(db: Session, numero: str, libelle: str, debit: Decimal, credit: Decimal, ordre: int, notes: list[str]) -> tuple[dict, PlanCompte]:
    compte = exiger_compte(db, numero)
    sens = "debit" if debit > 0 else "credit"
    if numero == "244" and debit > 0:
        notes.append("Sous-compte possible : 2442 Matériel informatique.")
    return (
        {
            "compte_numero": compte.numero,
            "libelle": libelle or compte.intitule,
            "debit": debit.quantize(CENT, rounding=ROUND_HALF_UP),
            "credit": credit.quantize(CENT, rounding=ROUND_HALF_UP),
            "sens": sens,
            "ordre": ordre,
        },
        compte,
    )


def _enregistrer_suggestion(
    db: Session,
    dossier: Dossier,
    exercice: Exercice,
    *,
    type_operation: str,
    date_operation: date,
    libelle: str,
    journal_code: str,
    tiers: str | None,
    score: float,
    justification: str,
    question: str | None,
    lignes: list[dict],
    regle_id: int | None,
    statut: str = "proposee",
) -> Suggestion:
    total_debit = sum((l["debit"] for l in lignes), Decimal(0))
    total_credit = sum((l["credit"] for l in lignes), Decimal(0))
    s = Suggestion(
        dossier_id=dossier.id,
        exercice_id=exercice.id,
        statut=statut,
        type_operation=type_operation,
        date_operation=date_operation,
        libelle=libelle[:400],
        journal_code=journal_code,
        tiers=tiers,
        score=Decimal(str(score)),
        justification=justification,
        question=question,
        regle_id=regle_id,
        total_debit=total_debit,
        total_credit=total_credit,
    )
    db.add(s)
    db.flush()
    s.reference_piece = f"SUG-{s.id:05d}"
    for ligne in lignes:
        db.add(SuggestionLigne(suggestion_id=s.id, **ligne))
    db.commit()
    db.refresh(s)
    return s


def generer_suggestion(db: Session, dossier: Dossier, exercice: Exercice, payload: OperationIn) -> Suggestion:
    texte = payload.texte or ""
    a = nlp.analyser(texte)

    # Les champs structurés envoyés par l'écran priment sur l'analyse du texte.
    if payload.type_operation:
        a.type_operation = payload.type_operation
        a.question = None
    if payload.tiers:
        a.tiers = payload.tiers
    if payload.montant is not None:
        a.montant = Decimal(payload.montant)
    if payload.moyen_paiement:
        a.moyen_paiement = payload.moyen_paiement
    if payload.date_operation:
        a.date_operation = payload.date_operation

    date_op = payload.date_operation or a.date_operation or date.today()
    libelle = texte or (TYPES_LIBELLES.get(a.type_operation or "", "Opération comptable"))
    score = a.score

    if a.type_operation is None or a.type_operation not in TYPES_LIBELLES:
        question = a.question or (
            "Je ne parviens pas à qualifier cette opération. Précisez la nature : achat, vente, "
            "règlement ou encaissement."
        )
        return _enregistrer_suggestion(
            db, dossier, exercice,
            type_operation="a_qualifier", date_operation=date_op, libelle=libelle,
            journal_code="OD", tiers=a.tiers, score=0.2, justification=question,
            question=question, lignes=[], regle_id=None, statut="ambigue",
        )

    if a.montant is None or a.montant <= 0:
        question = "Quel est le montant de l'opération en FCFA ?"
        return _enregistrer_suggestion(
            db, dossier, exercice,
            type_operation=a.type_operation, date_operation=date_op, libelle=libelle,
            journal_code="OD", tiers=a.tiers, score=min(score, 0.45),
            justification=question, question=question, lignes=[], regle_id=None, statut="ambigue",
        )

    if a.type_operation in ("reglement_fournisseur", "reglement_immobilisation", "encaissement_client") and a.moyen_paiement not in ("caisse", "banque", "mobile"):
        question = "Par quel moyen ce règlement a-t-il été effectué : caisse, banque ou mobile money ?"
        return _enregistrer_suggestion(
            db, dossier, exercice,
            type_operation=a.type_operation, date_operation=date_op, libelle=libelle,
            journal_code="OD", tiers=a.tiers, score=min(score, 0.5),
            justification=question, question=question, lignes=[], regle_id=None, statut="ambigue",
        )

    if a.question and a.type_operation in ("achat_marchandises", "achat_fournitures", "achat_immobilisation", "vente_marchandises"):
        return _enregistrer_suggestion(
            db, dossier, exercice,
            type_operation=a.type_operation, date_operation=date_op, libelle=libelle,
            journal_code="OD", tiers=a.tiers, score=min(score, 0.45),
            justification=a.question, question=a.question, lignes=[], regle_id=None, statut="ambigue",
        )

    regle = _regle(db, a.type_operation)
    moyen = a.moyen_paiement
    journal = _journal(a.type_operation, moyen, regle["journal_code"])

    # Détermination des comptes de contrepartie.
    debit_token = a.compte_debit or regle["compte_debit"]
    credit_token = a.compte_credit or regle["compte_credit"]
    if debit_token.startswith("PAIEMENT_OU_CLIENT") and not COMPTE_PAIEMENT.get(moyen or ""):
        debit_token = _compte_tiers(db, dossier.id, a.tiers, a.type_operation, "411")
    if credit_token.startswith("PAIEMENT_OU_FOURNISSEUR_IMMO") and not COMPTE_PAIEMENT.get(moyen or ""):
        credit_token = _compte_tiers(db, dossier.id, a.tiers, a.type_operation, "404")
    elif credit_token.startswith("PAIEMENT_OU_FOURNISSEUR") and not COMPTE_PAIEMENT.get(moyen or ""):
        credit_token = _compte_tiers(db, dossier.id, a.tiers, a.type_operation, "401")
    if debit_token == "401" and a.type_operation == "reglement_fournisseur":
        debit_token = _compte_tiers(db, dossier.id, a.tiers, a.type_operation, "401")

    compte_debit = _resoudre(debit_token, moyen)
    compte_credit = _resoudre(credit_token, moyen)

    # Montant HT / TVA / TTC. Une remise explicite est retirée du montant principal.
    lignes: list[dict] = []
    notes: list[str] = []
    montant = Decimal(a.montant).quantize(CENT, rounding=ROUND_HALF_UP)
    if a.remise and a.remise > 0 and a.remise < montant:
        montant = (montant - a.remise).quantize(CENT, rounding=ROUND_HALF_UP)
        notes.append(f"Remise de {_fmt(a.remise)} FCFA déduite du montant.")
    appliquer_tva = payload.appliquer_tva if payload.appliquer_tva is not None else dossier.tva_automatique
    if a.type_operation not in (
        "achat_marchandises",
        "achat_matieres",
        "achat_fournitures",
        "achat_services",
        "achat_immobilisation",
        "charge_diverse",
        "vente_marchandises",
        "vente_services",
        "produit_divers",
    ):
        appliquer_tva = False
    taux = Decimal(payload.taux_tva if payload.taux_tva is not None else dossier.taux_tva_defaut)
    tva = Decimal(0)
    ht = montant
    if appliquer_tva and taux > 0:
        if a.mode_tva == "ttc":
            ht = (montant / (Decimal(1) + taux / Decimal(100))).quantize(CENT, rounding=ROUND_HALF_UP)
            tva = montant - ht
        else:
            tva = (montant * taux / Decimal(100)).quantize(CENT, rounding=ROUND_HALF_UP)
            ht = montant

    total = ht + tva
    ordre = 0
    # Pour une vente, la contrepartie (trésorerie/client) est débitée du TTC et le
    # produit est crédité du HT. Pour un achat, c'est l'inverse.
    est_vente = a.type_operation.startswith("vente") or a.type_operation == "produit_divers"
    montant_premiere_ligne = total if est_vente else ht
    montant_derniere_ligne = ht if est_vente else total
    l, c_debit = _ligne(db, compte_debit, "", montant_premiere_ligne, Decimal(0), ordre, notes)
    lignes.append(l)
    ordre += 1
    if tva > 0:
        if est_vente:
            num_tva = regle.get("compte_tva_credit") or "443"
            l, _ = _ligne(db, num_tva, "TVA facturée", Decimal(0), tva, ordre, notes)
        else:
            num_tva = regle.get("compte_tva_debit") or "445"
            l, _ = _ligne(db, num_tva, "TVA récupérable", tva, Decimal(0), ordre, notes)
        lignes.append(l)
        ordre += 1
    l, c_credit = _ligne(db, compte_credit, "", Decimal(0), montant_derniere_ligne, ordre, notes)
    lignes.append(l)

    total_debit = sum((x["debit"] for x in lignes), Decimal(0))
    total_credit = sum((x["credit"] for x in lignes), Decimal(0))
    if total_debit != total_credit:
        raise ValueError(f"Écriture déséquilibrée : débit {total_debit} ≠ crédit {total_credit}.")

    justification = _justification(
        regle, lignes, journal, a.type_operation, a.tiers, score, notes, appliquer_tva, taux
    )
    return _enregistrer_suggestion(
        db, dossier, exercice,
        type_operation=a.type_operation, date_operation=date_op, libelle=libelle,
        journal_code=journal, tiers=a.tiers, score=score,
        justification=justification, question=None, lignes=lignes,
        regle_id=regle.get("id"),
    )


def _justification(
    regle: dict,
    lignes: list[dict],
    journal: str,
    code_type: str,
    tiers: str | None,
    score: float,
    notes: list[str],
    tva_appliquee: bool,
    taux: Decimal,
) -> str:
    morceaux = [regle["libelle_pedagogique"]]
    for ligne in lignes:
        sens = "Débit" if ligne["debit"] > 0 else "Crédit"
        montant = ligne["debit"] if ligne["debit"] > 0 else ligne["credit"]
        morceaux.append(
            f"{sens} {ligne['compte_numero']} – {ligne['libelle']} : {_fmt(montant)} FCFA."
        )
    if tva_appliquee and taux > 0:
        morceaux.append(f"TVA appliquée au taux de {taux} %.")
    if tiers:
        morceaux.append(f"Tiers mémorisé : {tiers}.")
    if notes:
        morceaux.extend(notes)
    morceaux.append(f"Journal conseillé : {journal}. Score de confiance : {score:.2f}.")
    return " ".join(morceaux)

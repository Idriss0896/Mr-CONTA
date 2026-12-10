from __future__ import annotations

import csv
import io
import re
from datetime import date
from decimal import Decimal

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import (
    Dossier,
    EcritureLigne,
    EcritureValidee,
    Exercice,
    HistoriqueFournisseur,
    PlanCompte,
    Suggestion,
    SuggestionLigne,
)
from ..schemas import (
    AssistantIn,
    AssistantOut,
    BilanOut,
    CompteExplication,
    CompteOut,
    DossierOut,
    EcritureOut,
    ExerciceIn,
    ExerciceOut,
    ExplicationOut,
    ImportOperation,
    ImportOut,
    ImportTexteIn,
    LigneOut,
    MouvementComptaOut,
    OperationBatchIn,
    OperationIn,
    PisteEcritureOut,
    RapprochementIn,
    RapprochementMatchOut,
    RapprochementOut,
    ReleveLigneOut,
    StatsOut,
    SuggestionOut,
    ValidationIn,
    ValidationToutIn,
)
from ..services.bilan import generer_bilan
from ..services.export import (
    expliquer_exercice,
    exporter_excel,
    exporter_pdf,
    exporter_word,
)
from ..services.extraction import ExtractionErreur, decouper_operations, extraire_texte
from ..services.imputation import generer_suggestion
from ..services.plan_comptable import (
    CompteIntrouvable,
    CompteNonMouvementable,
    lister_classe,
    obtenir,
    rechercher,
)
from ..services.rapprochement import RapprochementErreur, rapprocher
from ..services.regles import PEDAGOGIE, PRINCIPES_SYSCOHADA
from ..services.validation import ValidationRefusee, rejeter_suggestion, valider_suggestion

router = APIRouter(prefix="/api")

TEXTES_DEMO = [
    "02/01/2026 : Achat de marchandises au comptant pour 150 000 FCFA, réglé par caisse.",
    "03/01/2026 : Achat de marchandises à crédit auprès du fournisseur SOTRAM pour 250 000 FCFA.",
    "05/01/2026 : Vente de marchandises au comptant pour 180 000 FCFA, encaissée en espèces.",
    "06/01/2026 : Vente de marchandises à crédit au client DIARRA pour 300 000 FCFA.",
    "08/01/2026 : Règlement par banque de 150 000 FCFA au fournisseur SOTRAM.",
    "09/01/2026 : Le client DIARRA règle 200 000 FCFA par banque en paiement partiel de sa facture.",
    "11/01/2026 : Achat de fournitures de bureau pour 50 000 FCFA, réglé par caisse.",
    "13/01/2026 : Achat d'un ordinateur pour les besoins de l'entreprise à crédit, pour 400 000 FCFA.",
    "15/01/2026 : Règlement par banque de 200 000 FCFA au fournisseur de l'ordinateur.",
    "17/01/2026 : Vente de marchandises à crédit au client TRAORÉ pour 400 000 FCFA.",
    "20/01/2026 : Le client TRAORÉ règle 250 000 FCFA par caisse en paiement partiel de sa facture.",
    "22/01/2026 : Retrait de 100 000 FCFA du compte bancaire pour alimenter la caisse de l'entreprise.",
]


def _dossier(db: Session, dossier_id: int | None) -> Dossier:
    if dossier_id is not None:
        dossier = db.get(Dossier, dossier_id)
    else:
        dossier = db.scalar(select(Dossier).order_by(Dossier.id).limit(1))
    if dossier is None:
        raise HTTPException(404, "Dossier introuvable.")
    return dossier


def _exercice(db: Session, dossier: Dossier, exercice_id: int | None) -> Exercice:
    if exercice_id is not None:
        exercice = db.get(Exercice, exercice_id)
    else:
        exercice = db.scalar(
            select(Exercice).where(Exercice.dossier_id == dossier.id).order_by(Exercice.date_debut.desc()).limit(1)
        )
    if exercice is None or exercice.dossier_id != dossier.id:
        raise HTTPException(404, "Exercice introuvable pour ce dossier.")
    return exercice


def _comptes(db: Session, numeros: set[str]) -> dict[str, PlanCompte]:
    if not numeros:
        return {}
    return {c.numero: c for c in db.scalars(select(PlanCompte).where(PlanCompte.numero.in_(numeros)))}


def _lignes_out(db: Session, lignes) -> list[LigneOut]:
    comptes = _comptes(db, {l.compte_numero for l in lignes})
    resultat = []
    for ligne in lignes:
        compte = comptes.get(ligne.compte_numero)
        resultat.append(
            LigneOut(
                compte_numero=ligne.compte_numero,
                intitule=compte.intitule if compte else ligne.libelle,
                classe=compte.classe if compte else int(ligne.compte_numero[0]),
                libelle=ligne.libelle,
                debit=ligne.debit,
                credit=ligne.credit,
                sens=ligne.sens,
            )
        )
    return resultat


def _explication(db: Session, s: Suggestion) -> ExplicationOut | None:
    pedagogie = PEDAGOGIE.get(s.type_operation)
    if pedagogie is None:
        return None
    comptes = _comptes(db, {l.compte_numero for l in s.lignes})
    definitions: list[CompteExplication] = []
    for ligne in s.lignes:
        compte = comptes.get(ligne.compte_numero)
        definitions.append(
            CompteExplication(
                numero=ligne.compte_numero,
                intitule=compte.intitule if compte else ligne.libelle,
                classe=compte.classe if compte else int(ligne.compte_numero[0]),
                sens_normal=compte.sens_normal if compte else "debit",
                role="Compte débité" if ligne.debit > 0 else "Compte crédité",
            )
        )
    return ExplicationOut(
        principe=pedagogie["principe"],
        etapes=list(pedagogie["etapes"]),
        regle_debit_credit=pedagogie["regle"],
        definitions=definitions,
    )


def _suggestion_out(db: Session, s: Suggestion) -> SuggestionOut:
    return SuggestionOut(
        id=s.id,
        dossier_id=s.dossier_id,
        exercice_id=s.exercice_id,
        statut=s.statut,
        type_operation=s.type_operation,
        date_operation=s.date_operation,
        libelle=s.libelle,
        reference_piece=s.reference_piece,
        journal_code=s.journal_code,
        tiers=s.tiers,
        score=float(s.score),
        justification=s.justification,
        question=s.question,
        total_debit=s.total_debit,
        total_credit=s.total_credit,
        equilibre=s.total_debit == s.total_credit and bool(s.lignes),
        cree_le=s.cree_le,
        lignes=_lignes_out(db, s.lignes),
        explication=_explication(db, s),
    )


def _ecriture_out(db: Session, e: EcritureValidee) -> EcritureOut:
    return EcritureOut(
        id=e.id,
        dossier_id=e.dossier_id,
        exercice_id=e.exercice_id,
        suggestion_id=e.suggestion_id,
        type_operation=e.type_operation,
        date_operation=e.date_operation,
        libelle=e.libelle,
        reference_piece=e.reference_piece,
        journal_code=e.journal_code,
        tiers=e.tiers,
        total_debit=e.total_debit,
        total_credit=e.total_credit,
        validee_le=e.validee_le,
        validee_par=e.validee_par,
        lignes=_lignes_out(db, e.lignes),
    )


def _releve_out(ligne) -> ReleveLigneOut:
    return ReleveLigneOut(
        date_operation=ligne.date_operation,
        libelle=ligne.libelle,
        montant=ligne.montant,
        sens=ligne.sens,
        debit=ligne.debit,
        credit=ligne.credit,
    )


def _mouvement_out(mouvement) -> MouvementComptaOut:
    return MouvementComptaOut(
        ecriture_id=mouvement.ecriture_id,
        date_operation=mouvement.date_operation,
        libelle=mouvement.libelle,
        reference_piece=mouvement.reference_piece,
        montant=mouvement.montant,
        debit=mouvement.debit,
        credit=mouvement.credit,
    )


def _rapprochement_out(data: dict) -> RapprochementOut:
    return RapprochementOut(
        compte_banque=data["compte_banque"],
        intitule_compte=data["intitule_compte"],
        solde_comptable=data["solde_comptable"],
        solde_releve=data["solde_releve"],
        ecart=data["ecart"],
        lignes_releve=[_releve_out(l) for l in data["lignes_releve"]],
        rapprochees=[
            RapprochementMatchOut(
                releve=_releve_out(m["releve"]),
                compta=_mouvement_out(m["compta"]),
                ecart_jours=m["ecart_jours"],
            )
            for m in data["rapprochees"]
        ],
        releve_non_rapproche=[_releve_out(l) for l in data["releve_non_rapproche"]],
        compta_non_rapproche=[_mouvement_out(m) for m in data["compta_non_rapproche"]],
        pistes=[PisteEcritureOut(**p) for p in data["pistes"]],
        resume=data["resume"],
        avertissements=data["avertissements"],
    )


@router.get("/health")
def health() -> dict:
    return {"statut": "ok", "referentiel": "SYSCOHADA révisé 2018"}


@router.get("/dossiers", response_model=list[DossierOut])
def dossiers(db: Session = Depends(get_db)) -> list[Dossier]:
    return list(db.scalars(select(Dossier).order_by(Dossier.id)))


@router.get("/dossiers/{dossier_id}", response_model=DossierOut)
def dossier_detail(dossier_id: int, db: Session = Depends(get_db)) -> Dossier:
    return _dossier(db, dossier_id)


@router.patch("/dossiers/{dossier_id}", response_model=DossierOut)
def dossier_maj(
    dossier_id: int,
    taux_tva_defaut: Decimal | None = None,
    tva_automatique: bool | None = None,
    db: Session = Depends(get_db),
) -> Dossier:
    dossier = _dossier(db, dossier_id)
    if taux_tva_defaut is not None:
        dossier.taux_tva_defaut = taux_tva_defaut
    if tva_automatique is not None:
        dossier.tva_automatique = tva_automatique
    db.commit()
    db.refresh(dossier)
    return dossier


@router.get("/exercices", response_model=list[ExerciceOut])
def exercices(dossier_id: int | None = None, db: Session = Depends(get_db)) -> list[Exercice]:
    dossier = _dossier(db, dossier_id)
    return list(db.scalars(select(Exercice).where(Exercice.dossier_id == dossier.id).order_by(Exercice.date_debut)))


@router.post("/exercices", response_model=ExerciceOut, status_code=201)
def creer_exercice(payload: ExerciceIn, db: Session = Depends(get_db)) -> Exercice:
    """Crée un nouvel exercice comptable pour le dossier."""
    dossier = _dossier(db, payload.dossier_id)
    if payload.date_fin <= payload.date_debut:
        raise HTTPException(422, "La date de fin doit être postérieure à la date de début.")
    doublon = db.scalar(
        select(Exercice).where(
            Exercice.dossier_id == dossier.id,
            Exercice.date_debut == payload.date_debut,
        )
    )
    if doublon is not None:
        raise HTTPException(409, "Un exercice commençant à cette date existe déjà.")

    exercice = Exercice(
        dossier_id=dossier.id,
        date_debut=payload.date_debut,
        date_fin=payload.date_fin,
        libelle=payload.libelle.strip() or f"Exercice {payload.date_debut.year}",
        statut=payload.statut or "ouvert",
    )
    db.add(exercice)
    db.commit()
    db.refresh(exercice)
    return exercice


def _supprimer_donnees_exercice(db: Session, exercice: Exercice) -> None:
    """Supprime écritures, suggestions et lignes liées à un exercice."""
    ecritures = select(EcritureValidee.id).where(EcritureValidee.exercice_id == exercice.id)
    suggestions = select(Suggestion.id).where(Suggestion.exercice_id == exercice.id)
    db.execute(delete(EcritureLigne).where(EcritureLigne.ecriture_id.in_(ecritures)))
    db.execute(delete(EcritureValidee).where(EcritureValidee.exercice_id == exercice.id))
    db.execute(delete(SuggestionLigne).where(SuggestionLigne.suggestion_id.in_(suggestions)))
    db.execute(delete(Suggestion).where(Suggestion.exercice_id == exercice.id))


@router.delete("/exercices/{exercice_id}")
def supprimer_exercice(exercice_id: int, db: Session = Depends(get_db)) -> dict:
    """Supprime un exercice et toutes ses écritures. Le dernier exercice est protégé."""
    exercice = db.get(Exercice, exercice_id)
    if exercice is None:
        raise HTTPException(404, "Exercice introuvable.")
    total = db.scalar(
        select(func.count()).select_from(Exercice).where(Exercice.dossier_id == exercice.dossier_id)
    ) or 0
    if total <= 1:
        raise HTTPException(
            409, "Impossible de supprimer le dernier exercice. Créez-en un autre d'abord."
        )
    _supprimer_donnees_exercice(db, exercice)
    db.delete(exercice)
    db.commit()
    return {"statut": "supprime", "exercice_id": exercice_id}


@router.delete("/exercices")
def effacer_historique(
    dossier_id: int | None = None,
    conserver_id: int | None = None,
    db: Session = Depends(get_db),
) -> dict:
    """Efface les anciens exercices du dossier en conservant l'exercice indiqué."""
    dossier = _dossier(db, dossier_id)
    exercices = list(db.scalars(select(Exercice).where(Exercice.dossier_id == dossier.id)))
    if len(exercices) <= 1:
        return {"statut": "historique_efface", "supprimes": 0}
    supprimes = 0
    for exercice in exercices:
        if conserver_id is not None and exercice.id == conserver_id:
            continue
        _supprimer_donnees_exercice(db, exercice)
        db.delete(exercice)
        supprimes += 1
    db.commit()
    return {"statut": "historique_efface", "supprimes": supprimes}


@router.get("/plan-comptable", response_model=list[CompteOut])
def plan_comptable(
    q: str = "",
    classe: int | None = Query(default=None, ge=1, le=9),
    limit: int = Query(default=60, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[PlanCompte]:
    return rechercher(db, q, classe, limit)


@router.get("/plan-comptable/classe/{classe}", response_model=list[CompteOut])
def plan_classe(classe: int, limit: int = Query(default=500, ge=1, le=1500), db: Session = Depends(get_db)) -> list[PlanCompte]:
    return lister_classe(db, classe, limit)


@router.get("/plan-comptable/{numero}", response_model=CompteOut)
def plan_detail(numero: str, db: Session = Depends(get_db)) -> PlanCompte:
    compte = obtenir(db, numero)
    if compte is None:
        raise HTTPException(404, f"Le compte {numero} n'existe pas.")
    return compte


@router.post("/suggestions", response_model=SuggestionOut, status_code=201)
def creer_suggestion(payload: OperationIn, db: Session = Depends(get_db)) -> SuggestionOut:
    dossier = _dossier(db, payload.dossier_id)
    exercice = _exercice(db, dossier, payload.exercice_id)
    try:
        suggestion = generer_suggestion(db, dossier, exercice, payload)
    except CompteIntrouvable as exc:
        raise HTTPException(422, str(exc)) from exc
    except CompteNonMouvementable as exc:
        raise HTTPException(422, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return _suggestion_out(db, suggestion)


@router.post("/suggestions/batch", response_model=list[SuggestionOut], status_code=201)
def creer_suggestions_batch(payload: OperationBatchIn, db: Session = Depends(get_db)) -> list[SuggestionOut]:
    dossier = _dossier(db, payload.dossier_id)
    exercice = _exercice(db, dossier, payload.exercice_id)
    resultat = []
    for texte in payload.textes:
        if not texte.strip():
            continue
        try:
            s = generer_suggestion(db, dossier, exercice, OperationIn(texte=texte))
        except (CompteIntrouvable, CompteNonMouvementable, ValueError) as exc:
            raise HTTPException(422, f"{texte[:60]}… : {exc}") from exc
        resultat.append(_suggestion_out(db, s))
    return resultat


def _traiter_operations(
    db: Session,
    dossier: Dossier,
    exercice: Exercice,
    operations: list[str],
    *,
    nom_fichier: str,
    methode: str,
    texte_extrait: str,
    avertissements: list[str],
) -> ImportOut:
    suggestions: list[SuggestionOut] = []
    details: list[ImportOperation] = []
    erreurs: list[str] = []
    ecritures_creees = 0
    for texte in operations:
        try:
            s = generer_suggestion(db, dossier, exercice, OperationIn(texte=texte))
        except (CompteIntrouvable, CompteNonMouvementable, ValueError) as exc:
            message = str(exc)
            erreurs.append(f"{texte[:80]}… : {message}")
            details.append(ImportOperation(texte=texte, message=message))
            continue
        # MR CONTA enregistre directement l'écriture : le comptable senior n'attend
        # pas une validation pour tenir le journal. Les propositions déséquilibrées
        # ou incomplètes restent visibles avec leur question.
        try:
            valider_suggestion(db, s.id, True, "MR CONTA")
            ecritures_creees += 1
            db.refresh(s)
        except ValidationRefusee:
            pass
        suggestions.append(_suggestion_out(db, s))
        details.append(
            ImportOperation(
                texte=texte,
                suggestion_id=s.id,
                message=s.question,
            )
        )
    return ImportOut(
        nom_fichier=nom_fichier,
        methode=methode,
        texte_extrait=texte_extrait[:20000],
        operations_detectees=len(operations),
        ecritures_creees=ecritures_creees,
        suggestions=suggestions,
        operations=details,
        erreurs=erreurs,
        avertissements=avertissements,
    )


@router.post("/importer", response_model=ImportOut, status_code=201)
async def importer_fichier(
    fichier: UploadFile = File(...),
    dossier_id: int | None = Form(default=None),
    exercice_id: int | None = Form(default=None),
    db: Session = Depends(get_db),
) -> ImportOut:
    dossier = _dossier(db, dossier_id)
    exercice = _exercice(db, dossier, exercice_id)
    data = await fichier.read()
    try:
        extraction = extraire_texte(fichier.filename or "fichier", data)
    except ExtractionErreur as exc:
        raise HTTPException(422, str(exc)) from exc

    operations, avertissements = decouper_operations(extraction.texte)
    avertissements = extraction.avertissements + avertissements
    if not operations:
        raise HTTPException(422, " ".join(avertissements) or "Aucune opération détectée.")

    return _traiter_operations(
        db,
        dossier,
        exercice,
        operations,
        nom_fichier=fichier.filename or "fichier",
        methode=extraction.methode,
        texte_extrait=extraction.texte,
        avertissements=avertissements,
    )


@router.post("/importer/texte", response_model=ImportOut, status_code=201)
def importer_texte(payload: ImportTexteIn, db: Session = Depends(get_db)) -> ImportOut:
    dossier = _dossier(db, payload.dossier_id)
    exercice = _exercice(db, dossier, payload.exercice_id)
    operations, avertissements = decouper_operations(payload.texte)
    if not operations:
        raise HTTPException(422, " ".join(avertissements) or "Aucune opération détectée.")
    return _traiter_operations(
        db,
        dossier,
        exercice,
        operations,
        nom_fichier=payload.nom,
        methode="texte",
        texte_extrait=payload.texte,
        avertissements=avertissements,
    )


@router.get("/rapprochement/banques", response_model=list[CompteOut])
def rapprochement_banques(db: Session = Depends(get_db)) -> list[PlanCompte]:
    return list(
        db.scalars(
            select(PlanCompte)
            .where(PlanCompte.numero.like("52%"), PlanCompte.mouvementable.is_(True))
            .order_by(PlanCompte.numero)
        )
    )


@router.post("/rapprochement", response_model=RapprochementOut)
def rapprochement_bancaire(payload: RapprochementIn, db: Session = Depends(get_db)) -> RapprochementOut:
    dossier = _dossier(db, payload.dossier_id)
    exercice = _exercice(db, dossier, payload.exercice_id)
    try:
        data = rapprocher(
            db,
            dossier.id,
            exercice.id,
            payload.compte_banque,
            payload.texte,
            payload.solde_releve,
            payload.tolerance_jours,
        )
    except RapprochementErreur as exc:
        raise HTTPException(422, str(exc)) from exc
    return _rapprochement_out(data)


@router.post("/rapprochement/fichier", response_model=RapprochementOut)
async def rapprochement_fichier(
    fichier: UploadFile = File(...),
    dossier_id: int | None = Form(default=None),
    exercice_id: int | None = Form(default=None),
    compte_banque: str = Form(default="521"),
    solde_releve: str | None = Form(default=None),
    tolerance_jours: int = Form(default=5),
    db: Session = Depends(get_db),
) -> RapprochementOut:
    dossier = _dossier(db, dossier_id)
    exercice = _exercice(db, dossier, exercice_id)
    data_fichier = await fichier.read()
    try:
        extraction = extraire_texte(fichier.filename or "releve", data_fichier)
    except ExtractionErreur as exc:
        raise HTTPException(422, str(exc)) from exc
    solde: Decimal | None = None
    if solde_releve:
        try:
            solde = Decimal(solde_releve.replace(" ", "").replace(",", "."))
        except Exception as exc:
            raise HTTPException(422, "Le solde du relevé est invalide.") from exc
    try:
        data = rapprocher(
            db,
            dossier.id,
            exercice.id,
            compte_banque,
            extraction.texte,
            solde,
            tolerance_jours,
        )
    except RapprochementErreur as exc:
        raise HTTPException(422, str(exc)) from exc
    if extraction.avertissements:
        data["avertissements"] = extraction.avertissements + data["avertissements"]
    return _rapprochement_out(data)


@router.get("/principes")
def principes() -> dict:
    return {
        "referentiel": "SYSCOHADA révisé 2018",
        "principes": PRINCIPES_SYSCOHADA,
    }


@router.post("/assistant", response_model=AssistantOut)
def assistant(payload: AssistantIn, db: Session = Depends(get_db)) -> AssistantOut:
    """Répond aux questions SYSCOHADA et oriente vers les travaux comptables.

    Le frontend envoie la question de l'utilisateur ; MR CONTA identifie
    l'intention, cherche le compte demandé et propose l'action adaptée.
    """
    dossier = _dossier(db, payload.dossier_id)
    exercice = _exercice(db, dossier, payload.exercice_id)
    message = payload.message.strip()
    bas = message.lower()

    nb_ecritures = db.scalar(
        select(func.count()).select_from(EcritureValidee).where(
            EcritureValidee.dossier_id == dossier.id,
            EcritureValidee.exercice_id == exercice.id,
        )
    ) or 0

    def avec_ecritures(action: str) -> str | None:
        if nb_ecritures == 0:
            return (
                "Je n'ai pas encore d'écritures pour cet exercice. Importez d'abord votre "
                "énoncé ou décrivez une opération : je tiendrai le journal, puis je pourrai "
                f"préparer {action}."
            )
        return None

    if re.search(r"\b(bonjour|salut|bonsoir|hello)\b", bas):
        return AssistantOut(
            reponse=(
                "Bonjour ! Je suis MR CONTA, votre comptable SYSCOHADA. Importez un exercice "
                "ou posez-moi une question : compte, TVA, écriture, bilan, rapprochement."
            ),
            intention="salutation",
        )

    def montant(valeur: Decimal) -> str:
        return f"{valeur:,.0f}".replace(",", " ") + " FCFA"

    # Explication pédagogique : « comment as-tu fait cet exercice ? »
    if re.search(
        r"(comment (tu as|as-tu|avez-vous|avez vous) (fait|trait[ée])|"
        r"d[ée]marche|m[ée]thode|p[ée]dagogi|"
        r"explique.{0,25}(exercice|travail|traitement))",
        bas,
    ):
        manque = avec_ecritures("l'explication de mon travail")
        if manque:
            return AssistantOut(reponse=manque, intention="explication")
        detail = expliquer_exercice(db, dossier, exercice)
        etapes = "\n".join(f"{i}. {etape}" for i, etape in enumerate(detail["etapes"], start=1))
        return AssistantOut(
            reponse=(
                f"Voici comment j'ai traité cet exercice ({detail['nb_ecritures']} écriture(s)) :\n"
                f"{etapes}\n"
                f"Résultat : actif net {montant(detail['total_actif_net'])}, "
                f"passif {montant(detail['total_passif'])}, "
                f"résultat {montant(detail['resultat'])}. "
                "Vous pouvez télécharger ce détail en Excel, Word ou PDF depuis le journal."
            ),
            intention="explication",
        )

    if "bilan" in bas:
        manque = avec_ecritures("le bilan")
        if manque:
            return AssistantOut(reponse=manque, intention="bilan")
        data = generer_bilan(db, dossier, exercice)
        etat = "équilibré" if data.equilibre else f"déséquilibré (écart {montant(data.ecart)})"
        return AssistantOut(
            reponse=(
                f"Bilan SYSCOHADA de l'exercice, à partir de {nb_ecritures} écriture(s) :\n"
                f"• Total actif net : {montant(data.total_actif_net)}\n"
                f"• Total passif : {montant(data.total_passif)}\n"
                f"• Résultat de l'exercice : {montant(data.resultat)}\n"
                f"Le bilan est {etat}. Ouvrez-le pour le détail par poste."
            ),
            intention="bilan",
        )

    if "rapprochement" in bas or "relevé" in bas or "releve" in bas:
        manque = avec_ecritures("le rapprochement bancaire")
        if manque:
            return AssistantOut(reponse=manque, intention="rapprochement")
        banques = list(
            db.scalars(
                select(PlanCompte)
                .where(PlanCompte.numero.like("52%"), PlanCompte.mouvementable.is_(True))
                .order_by(PlanCompte.numero)
            )
        )
        liste = ", ".join(f"{b.numero} {b.intitule}" for b in banques[:4]) or "aucun compte 52"
        return AssistantOut(
            reponse=(
                "Rapprochement bancaire prêt à démarrer. Comptes de banque disponibles : "
                f"{liste}. Déposez votre relevé (ou collez ses lignes) : je le compare aux "
                f"{nb_ecritures} écriture(s) du journal, je signale les opérations manquantes "
                "et je propose les imputations."
            ),
            intention="rapprochement",
        )

    if "journal" in bas:
        manque = avec_ecritures("le journal")
        if manque:
            return AssistantOut(reponse=manque, intention="journal")
        return AssistantOut(
            reponse=(
                f"Le journal compte {nb_ecritures} écriture(s) équilibrée(s), classées par "
                "date. Je peux vous l'afficher avec les comptes, les débits et les crédits."
            ),
            intention="journal",
        )

    if "plan comptable" in bas or "plan de compte" in bas or "comptes syscohada" in bas:
        return AssistantOut(
            reponse=(
                "Le plan comptable SYSCOHADA révisé 2018 est chargé avec 1 343 comptes "
                "officiels. Je peux le consulter, rechercher un compte ou vérifier qu'un "
                "numéro existe avant de l'utiliser."
            ),
            intention="plan",
        )

    if "tva" in bas:
        return AssistantOut(
            reponse=(
                "En SYSCOHADA, la TVA collectée se comptabilise au 443 (TVA facturée) et la "
                "TVA déductible au 445 (TVA récupérable). Le taux est paramétrable dans les "
                "réglages ; par défaut, il n'est pas appliqué aux exercices pédagogiques sauf "
                "si l'énoncé le mentionne."
            ),
            intention="message",
        )

    numeros = re.findall(r"\b([1-9]\d{1,7})\b", message)
    for numero in numeros:
        compte = obtenir(db, numero)
        if compte is not None:
            sens = "débit" if compte.sens_normal == "debit" else "crédit"
            role = (
                "Compte de bilan"
                if compte.nature == "bilan"
                else "Compte de gestion"
            )
            return AssistantOut(
                reponse=(
                    f"Le compte {compte.numero} — {compte.intitule} appartient à la classe "
                    f"{compte.classe}. C'est un {role.lower()}, de sens normal {sens}."
                ),
                intention="compte",
                compte=compte,
            )

    if (
        "immobilisation" in bas
        or "immobilis" in bas
        or "ordinateur" in bas
        or "véhicule" in bas
        or "vehicule" in bas
        or "materiel" in bas
        or "matériel" in bas
    ):
        return AssistantOut(
            reponse=(
                "Pour enregistrer un achat d'immobilisation, je débite le compte "
                "d'immobilisation concerné (21 terrains, 22 agencements, 23 installations, "
                "24 matériel et outillage, 25 matériel de transport) et je crédite la "
                "contrepartie : 404 fournisseur d'immobilisation si l'achat est à crédit, "
                "401 fournisseur si la facture est globale, ou 521 banque / 571 caisse si le "
                "paiement est immédiat. Exemple : ordinateur à crédit de 400 000 FCFA → "
                "débit 244 pour 400 000 FCFA, crédit 404 pour 400 000 FCFA. Ensuite, "
                "l'amortissement se constate par le débit 681 et le crédit 28."
            ),
            intention="message",
        )

    if "amortissement" in bas:
        return AssistantOut(
            reponse=(
                "L'amortissement constate la perte de valeur d'une immobilisation. On débite "
                "le compte 681 (dotations aux amortissements) et on crédite le compte 28 "
                "(amortissements des immobilisations). Le plan d'amortissement dépend de la "
                "durée d'utilité du bien."
            ),
            intention="message",
        )

    if "écriture" in bas or "ecriture" in bas or "imputation" in bas or "compte" in bas:
        return AssistantOut(
            reponse=(
                "Pour imputer une opération, je pars toujours du sens économique : ce que "
                "l'entreprise reçoit ou consomme, puis la contrepartie (trésorerie, dette ou "
                "créance). Donnez-moi la date, le libellé et le montant : je propose les "
                "comptes SYSCOHADA et j'enregistre l'écriture."
            ),
            intention="message",
        )

    return AssistantOut(
        reponse=(
            "Je suis MR CONTA, votre comptable SYSCOHADA. Je peux lire un exercice complet, "
            "passer les écritures, expliquer un compte, calculer la TVA, préparer le bilan "
            "ou le rapprochement bancaire. Posez-moi votre question ou importez un document."
        ),
        intention="message",
    )


@router.get("/suggestions", response_model=list[SuggestionOut])
def liste_suggestions(
    dossier_id: int | None = None,
    statut: str | None = None,
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
) -> list[SuggestionOut]:
    dossier = _dossier(db, dossier_id)
    stmt = select(Suggestion).where(Suggestion.dossier_id == dossier.id).order_by(Suggestion.id.desc()).limit(limit)
    if statut:
        stmt = stmt.where(Suggestion.statut == statut)
    return [_suggestion_out(db, s) for s in db.scalars(stmt)]


@router.get("/suggestions/{suggestion_id}", response_model=SuggestionOut)
def suggestion_detail(suggestion_id: int, db: Session = Depends(get_db)) -> SuggestionOut:
    s = db.get(Suggestion, suggestion_id)
    if s is None:
        raise HTTPException(404, "Suggestion introuvable.")
    return _suggestion_out(db, s)


@router.post("/suggestions/{suggestion_id}/valider", response_model=EcritureOut)
def valider(suggestion_id: int, payload: ValidationIn, db: Session = Depends(get_db)) -> EcritureOut:
    try:
        ecriture = valider_suggestion(db, suggestion_id, payload.confirme, payload.validee_par)
    except ValidationRefusee as exc:
        raise HTTPException(422, str(exc)) from exc
    return _ecriture_out(db, ecriture)


@router.post("/suggestions/{suggestion_id}/rejeter", response_model=SuggestionOut)
def rejeter(suggestion_id: int, db: Session = Depends(get_db)) -> SuggestionOut:
    try:
        suggestion = rejeter_suggestion(db, suggestion_id)
    except ValidationRefusee as exc:
        raise HTTPException(422, str(exc)) from exc
    return _suggestion_out(db, suggestion)


@router.post("/suggestions/valider-tout")
def valider_tout(
    payload: ValidationToutIn,
    dossier_id: int | None = None,
    exercice_id: int | None = None,
    db: Session = Depends(get_db),
) -> dict:
    if not payload.confirme:
        raise HTTPException(
            422, "La validation en lot exige une confirmation explicite (confirme=true)."
        )
    dossier = _dossier(db, dossier_id)
    exercice = _exercice(db, dossier, exercice_id)
    a_valider = list(
        db.scalars(
            select(Suggestion)
            .where(
                Suggestion.dossier_id == dossier.id,
                Suggestion.exercice_id == exercice.id,
                Suggestion.statut.in_(["proposee", "ambigue"]),
            )
            .order_by(Suggestion.id)
        )
    )
    validees = 0
    erreurs: list[str] = []
    for suggestion in a_valider:
        try:
            valider_suggestion(db, suggestion.id, True, payload.validee_par)
            validees += 1
        except ValidationRefusee as exc:
            erreurs.append(f"{suggestion.reference_piece or suggestion.id} : {exc}")
    return {"validees": validees, "ignorees": len(erreurs), "erreurs": erreurs}


@router.get("/journal", response_model=list[EcritureOut])
def journal(
    dossier_id: int | None = None,
    exercice_id: int | None = None,
    journal_code: str | None = None,
    db: Session = Depends(get_db),
) -> list[EcritureOut]:
    dossier = _dossier(db, dossier_id)
    exercice = _exercice(db, dossier, exercice_id)
    stmt = (
        select(EcritureValidee)
        .where(EcritureValidee.dossier_id == dossier.id, EcritureValidee.exercice_id == exercice.id)
        .order_by(EcritureValidee.date_operation, EcritureValidee.id)
    )
    if journal_code:
        stmt = stmt.where(EcritureValidee.journal_code == journal_code)
    return [_ecriture_out(db, e) for e in db.scalars(stmt)]


@router.get("/bilan", response_model=BilanOut)
def bilan(
    dossier_id: int | None = None,
    exercice_id: int | None = None,
    db: Session = Depends(get_db),
) -> BilanOut:
    dossier = _dossier(db, dossier_id)
    exercice = _exercice(db, dossier, exercice_id)
    return generer_bilan(db, dossier, exercice)


@router.get("/bilan/export.csv")
def bilan_csv(
    dossier_id: int | None = None,
    exercice_id: int | None = None,
    db: Session = Depends(get_db),
) -> Response:
    dossier = _dossier(db, dossier_id)
    exercice = _exercice(db, dossier, exercice_id)
    data = generer_bilan(db, dossier, exercice)
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow([f"Bilan {dossier.raison_sociale}", f"Exercice {exercice.date_debut} - {exercice.date_fin}"])
    writer.writerow(["Côté", "Code", "Libellé", "Brut", "Amortissements", "Net"])
    for ligne in data.actif:
        writer.writerow(["Actif", ligne.code_ligne, ligne.libelle, ligne.brut, ligne.amortissement, ligne.net])
    writer.writerow(["Actif", "", "TOTAL ACTIF", data.total_actif_net, "", data.total_actif_net])
    for ligne in data.passif:
        writer.writerow(["Passif", ligne.code_ligne, ligne.libelle, ligne.brut, ligne.amortissement, ligne.net])
    writer.writerow(["Passif", "", "TOTAL PASSIF", data.total_passif, "", data.total_passif])
    writer.writerow(["", "", "Résultat de l'exercice", data.resultat])
    writer.writerow(["", "", "Écart de contrôle", data.ecart])
    contenu = "\ufeff" + buffer.getvalue()
    return Response(
        content=contenu,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="bilan-{dossier.code}-{exercice.date_fin}.csv"'},
    )


def _nom_fichier(dossier: Dossier, exercice: Exercice, extension: str) -> str:
    annee = exercice.date_fin.year
    return f"mr-conta-{dossier.code}-{annee}.{extension}"


@router.get("/export/excel")
def export_excel(
    dossier_id: int | None = None,
    exercice_id: int | None = None,
    db: Session = Depends(get_db),
) -> Response:
    dossier = _dossier(db, dossier_id)
    exercice = _exercice(db, dossier, exercice_id)
    contenu = exporter_excel(db, dossier, exercice)
    return Response(
        content=contenu,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="{_nom_fichier(dossier, exercice, "xlsx")}"'
        },
    )


@router.get("/export/word")
def export_word(
    dossier_id: int | None = None,
    exercice_id: int | None = None,
    db: Session = Depends(get_db),
) -> Response:
    dossier = _dossier(db, dossier_id)
    exercice = _exercice(db, dossier, exercice_id)
    contenu = exporter_word(db, dossier, exercice)
    return Response(
        content=contenu,
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={
            "Content-Disposition": f'attachment; filename="{_nom_fichier(dossier, exercice, "docx")}"'
        },
    )


@router.get("/export/pdf")
def export_pdf(
    dossier_id: int | None = None,
    exercice_id: int | None = None,
    db: Session = Depends(get_db),
) -> Response:
    dossier = _dossier(db, dossier_id)
    exercice = _exercice(db, dossier, exercice_id)
    contenu = exporter_pdf(db, dossier, exercice)
    return Response(
        content=contenu,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{_nom_fichier(dossier, exercice, "pdf")}"'
        },
    )


@router.get("/stats", response_model=StatsOut)
def stats(
    dossier_id: int | None = None,
    exercice_id: int | None = None,
    db: Session = Depends(get_db),
) -> StatsOut:
    dossier = _dossier(db, dossier_id)
    exercice = _exercice(db, dossier, exercice_id)
    proposees = db.scalar(
        select(func.count()).select_from(Suggestion).where(
            Suggestion.dossier_id == dossier.id, Suggestion.statut == "proposee"
        )
    )
    ambigues = db.scalar(
        select(func.count()).select_from(Suggestion).where(
            Suggestion.dossier_id == dossier.id, Suggestion.statut == "ambigue"
        )
    )
    ecritures = db.scalar(
        select(func.count()).select_from(EcritureValidee).where(
            EcritureValidee.dossier_id == dossier.id, EcritureValidee.exercice_id == exercice.id
        )
    )
    totaux = db.execute(
        select(
            func.coalesce(func.sum(EcritureValidee.total_debit), 0),
            func.coalesce(func.sum(EcritureValidee.total_credit), 0),
        ).where(EcritureValidee.dossier_id == dossier.id, EcritureValidee.exercice_id == exercice.id)
    ).one()
    return StatsOut(
        suggestions_proposees=proposees or 0,
        suggestions_ambigues=ambigues or 0,
        ecritures_validees=ecritures or 0,
        total_debit=Decimal(totaux[0] or 0),
        total_credit=Decimal(totaux[1] or 0),
    )


@router.post("/demo/charger", response_model=list[SuggestionOut], status_code=201)
def charger_demo(
    dossier_id: int | None = None,
    exercice_id: int | None = None,
    db: Session = Depends(get_db),
) -> list[SuggestionOut]:
    dossier = _dossier(db, dossier_id)
    exercice = _exercice(db, dossier, exercice_id)
    deja = db.scalar(select(func.count()).select_from(Suggestion).where(Suggestion.dossier_id == dossier.id))
    if deja:
        raise HTTPException(409, "Le dossier contient déjà des suggestions. Réinitialisez la démonstration d'abord.")
    resultat = []
    for texte in TEXTES_DEMO:
        s = generer_suggestion(db, dossier, exercice, OperationIn(texte=texte))
        try:
            valider_suggestion(db, s.id, True, "MR CONTA")
            db.refresh(s)
        except ValidationRefusee:
            pass
        resultat.append(_suggestion_out(db, s))
    return resultat


@router.post("/demo/reinitialiser")
def reinitialiser_demo(
    dossier_id: int | None = None,
    db: Session = Depends(get_db),
) -> dict:
    dossier = _dossier(db, dossier_id)
    db.execute(delete(EcritureLigne).where(EcritureLigne.ecriture_id.in_(select(EcritureValidee.id).where(EcritureValidee.dossier_id == dossier.id))))
    db.execute(delete(EcritureValidee).where(EcritureValidee.dossier_id == dossier.id))
    db.execute(delete(SuggestionLigne).where(SuggestionLigne.suggestion_id.in_(select(Suggestion.id).where(Suggestion.dossier_id == dossier.id))))
    db.execute(delete(Suggestion).where(Suggestion.dossier_id == dossier.id))
    db.execute(delete(HistoriqueFournisseur).where(HistoriqueFournisseur.dossier_id == dossier.id))
    db.commit()
    return {"statut": "reinitialise", "dossier": dossier.code}

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, ConfigDict, Field


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class DossierOut(ORMModel):
    id: int
    code: str
    raison_sociale: str
    devise: str
    taux_tva_defaut: Decimal
    tva_automatique: bool
    exercice_courant: int | None = None


class ExerciceOut(ORMModel):
    id: int
    dossier_id: int
    date_debut: date
    date_fin: date
    libelle: str
    statut: str


class ExerciceIn(BaseModel):
    dossier_id: int
    date_debut: date
    date_fin: date
    libelle: str = ""
    statut: str = "ouvert"


class CompteOut(ORMModel):
    numero: str
    intitule: str
    classe: int
    sens_normal: str
    mouvementable: bool
    nature: str
    numero_parent: str | None = None


class LigneOut(BaseModel):
    compte_numero: str
    intitule: str
    classe: int
    libelle: str
    debit: Decimal
    credit: Decimal
    sens: str


class CompteExplication(BaseModel):
    numero: str
    intitule: str
    classe: int
    sens_normal: str
    role: str


class ExplicationOut(BaseModel):
    principe: str
    etapes: list[str]
    regle_debit_credit: str
    definitions: list[CompteExplication] = []


class SuggestionOut(BaseModel):
    id: int
    dossier_id: int
    exercice_id: int
    statut: str
    type_operation: str
    date_operation: date
    libelle: str
    reference_piece: str | None = None
    journal_code: str
    tiers: str | None = None
    score: float
    justification: str
    question: str | None = None
    total_debit: Decimal
    total_credit: Decimal
    equilibre: bool
    cree_le: datetime | None = None
    lignes: list[LigneOut] = []
    explication: ExplicationOut | None = None


class ImportOperation(BaseModel):
    texte: str
    suggestion_id: int | None = None
    message: str | None = None


class ImportOut(BaseModel):
    nom_fichier: str
    methode: str
    texte_extrait: str
    operations_detectees: int
    ecritures_creees: int = 0
    suggestions: list[SuggestionOut]
    operations: list[ImportOperation]
    erreurs: list[str] = []
    avertissements: list[str] = []


class AssistantIn(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    dossier_id: int | None = None
    exercice_id: int | None = None
    historique: list[dict] = Field(default_factory=list, max_length=40)


class AssistantOut(BaseModel):
    reponse: str
    intention: str = "message"
    compte: CompteOut | None = None
    suggestions: list[str] = []


class ReleveLigneOut(BaseModel):
    date_operation: date | None = None
    libelle: str
    montant: Decimal
    sens: str
    debit: Decimal
    credit: Decimal


class MouvementComptaOut(BaseModel):
    ecriture_id: int
    date_operation: date
    libelle: str
    reference_piece: str | None = None
    montant: Decimal
    debit: Decimal
    credit: Decimal


class RapprochementMatchOut(BaseModel):
    releve: ReleveLigneOut
    compta: MouvementComptaOut
    ecart_jours: int


class PisteEcritureOut(BaseModel):
    libelle: str
    compte_debit: str
    compte_credit: str
    montant: Decimal
    explication: str


class RapprochementOut(BaseModel):
    compte_banque: str
    intitule_compte: str
    solde_comptable: Decimal
    solde_releve: Decimal | None = None
    ecart: Decimal | None = None
    lignes_releve: list[ReleveLigneOut]
    rapprochees: list[RapprochementMatchOut]
    releve_non_rapproche: list[ReleveLigneOut]
    compta_non_rapproche: list[MouvementComptaOut]
    pistes: list[PisteEcritureOut]
    resume: str
    avertissements: list[str] = []


class RapprochementIn(BaseModel):
    dossier_id: int | None = None
    exercice_id: int | None = None
    compte_banque: str = "521"
    texte: str
    solde_releve: Decimal | None = None
    tolerance_jours: int = Field(default=5, ge=0, le=60)


class OperationIn(BaseModel):
    dossier_id: int | None = None
    exercice_id: int | None = None
    texte: str | None = Field(default=None, description="Situation en langage naturel")
    date_operation: date | None = None
    type_operation: str | None = None
    tiers: str | None = None
    montant: Decimal | None = None
    moyen_paiement: str | None = None
    reference_piece: str | None = None
    appliquer_tva: bool | None = None
    taux_tva: Decimal | None = None


class OperationBatchIn(BaseModel):
    dossier_id: int | None = None
    exercice_id: int | None = None
    textes: list[str] = Field(max_length=200)


class ImportTexteIn(BaseModel):
    dossier_id: int | None = None
    exercice_id: int | None = None
    texte: str = Field(min_length=1, max_length=200_000)
    nom: str = Field(default="Énoncé collé", max_length=200)


class ValidationIn(BaseModel):
    confirme: bool = False
    validee_par: str = "comptable"


class ValidationToutIn(BaseModel):
    confirme: bool = False
    validee_par: str = "comptable"


class EcritureOut(BaseModel):
    id: int
    dossier_id: int
    exercice_id: int
    suggestion_id: int
    type_operation: str
    date_operation: date
    libelle: str
    reference_piece: str | None = None
    journal_code: str
    tiers: str | None = None
    total_debit: Decimal
    total_credit: Decimal
    validee_le: datetime | None = None
    validee_par: str
    lignes: list[LigneOut] = []


class BilanLigne(BaseModel):
    code_ligne: str
    libelle: str
    niveau: str
    brut: Decimal
    amortissement: Decimal
    net: Decimal


class BilanOut(BaseModel):
    dossier: DossierOut
    exercice: ExerciceOut
    actif: list[BilanLigne]
    passif: list[BilanLigne]
    total_actif_net: Decimal
    total_passif: Decimal
    resultat: Decimal
    ecart: Decimal
    equilibre: bool
    version_maquette: str
    referentiel_incomplet: bool = False


class StatsOut(BaseModel):
    suggestions_proposees: int
    suggestions_ambigues: int
    ecritures_validees: int
    total_debit: Decimal
    total_credit: Decimal

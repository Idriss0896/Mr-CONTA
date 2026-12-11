export interface Dossier {
  id: number;
  code: string;
  raison_sociale: string;
  devise: string;
  taux_tva_defaut: string;
  tva_automatique: boolean;
  exercice_courant: number | null;
}

export interface Exercice {
  id: number;
  dossier_id: number;
  date_debut: string;
  date_fin: string;
  libelle: string;
  statut: string;
}

export interface ExerciceIn {
  dossier_id: number;
  date_debut: string;
  date_fin: string;
  libelle?: string;
  statut?: string;
}

export interface Compte {
  numero: string;
  intitule: string;
  classe: number;
  sens_normal: string;
  mouvementable: boolean;
  nature: string;
  numero_parent: string | null;
}

export interface Ligne {
  compte_numero: string;
  intitule: string;
  classe: number;
  libelle: string;
  debit: string;
  credit: string;
  sens: string;
}

export interface Suggestion {
  id: number;
  dossier_id: number;
  exercice_id: number;
  statut: "proposee" | "ambigue" | "validee" | "rejetee";
  type_operation: string;
  date_operation: string;
  libelle: string;
  reference_piece: string | null;
  journal_code: string;
  tiers: string | null;
  score: number;
  justification: string;
  question: string | null;
  total_debit: string;
  total_credit: string;
  equilibre: boolean;
  cree_le: string | null;
  lignes: Ligne[];
  explication: Explication | null;
}

export interface CompteExplication {
  numero: string;
  intitule: string;
  classe: number;
  sens_normal: string;
  role: string;
}

export interface Explication {
  principe: string;
  etapes: string[];
  regle_debit_credit: string;
  definitions: CompteExplication[];
}

export interface ImportOperation {
  texte: string;
  suggestion_id: number | null;
  message: string | null;
}

export interface ImportResult {
  nom_fichier: string;
  methode: string;
  texte_extrait: string;
  operations_detectees: number;
  ecritures_creees: number;
  suggestions: Suggestion[];
  operations: ImportOperation[];
  erreurs: string[];
  avertissements: string[];
}

export interface Principes {
  referentiel: string;
  principes: string[];
}

export interface AssistantReply {
  reponse: string;
  intention: string;
  compte: Compte | null;
  suggestions: string[];
}

export interface ReleveLigne {
  date_operation: string | null;
  libelle: string;
  montant: string;
  sens: "entree" | "sortie" | "inconnu";
  debit: string;
  credit: string;
}

export interface MouvementCompta {
  ecriture_id: number;
  date_operation: string;
  libelle: string;
  reference_piece: string | null;
  montant: string;
  debit: string;
  credit: string;
}

export interface RapprochementMatch {
  releve: ReleveLigne;
  compta: MouvementCompta;
  ecart_jours: number;
}

export interface PisteEcriture {
  libelle: string;
  compte_debit: string;
  compte_credit: string;
  montant: string;
  explication: string;
}

export interface Rapprochement {
  compte_banque: string;
  intitule_compte: string;
  solde_comptable: string;
  solde_releve: string | null;
  ecart: string | null;
  lignes_releve: ReleveLigne[];
  rapprochees: RapprochementMatch[];
  releve_non_rapproche: ReleveLigne[];
  compta_non_rapproche: MouvementCompta[];
  pistes: PisteEcriture[];
  resume: string;
  avertissements: string[];
}

export interface Ecriture {
  id: number;
  dossier_id: number;
  exercice_id: number;
  suggestion_id: number;
  type_operation: string;
  date_operation: string;
  libelle: string;
  reference_piece: string | null;
  journal_code: string;
  tiers: string | null;
  total_debit: string;
  total_credit: string;
  validee_le: string | null;
  validee_par: string;
  lignes: Ligne[];
}

export interface BilanLigne {
  code_ligne: string;
  libelle: string;
  niveau: "detail" | "total";
  brut: string;
  amortissement: string;
  net: string;
}

export interface Bilan {
  dossier: Dossier;
  exercice: Exercice;
  actif: BilanLigne[];
  passif: BilanLigne[];
  total_actif_net: string;
  total_passif: string;
  resultat: string;
  ecart: string;
  equilibre: boolean;
  version_maquette: string;
  referentiel_incomplet: boolean;
}

export interface Stats {
  suggestions_proposees: number;
  suggestions_ambigues: number;
  ecritures_validees: number;
  total_debit: string;
  total_credit: string;
}

export interface OperationIn {
  dossier_id?: number;
  exercice_id?: number;
  texte?: string;
  date_operation?: string;
  type_operation?: string;
  tiers?: string;
  montant?: string;
  moyen_paiement?: string;
  appliquer_tva?: boolean;
  taux_tva?: string;
}

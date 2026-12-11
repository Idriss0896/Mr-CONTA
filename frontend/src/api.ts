import type {
  AssistantReply,
  Bilan,
  Compte,
  Dossier,
  Ecriture,
  Exercice,
  ImportResult,
  OperationIn,
  Principes,
  Rapprochement,
  Stats,
  Suggestion,
} from "./types";

// En local, Vite proxyfie /api vers le backend (voir vite.config.ts).
// En production (Vercel), frontend et API partagent le même domaine :
// VITE_API_URL reste vide et les appels passent par /api.
const RACINE_API = (import.meta.env.VITE_API_URL ?? "").replace(/\/+$/, "");
const BASE = `${RACINE_API}/api`;

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const { headers, ...reste } = init ?? {};
  const reponse = await fetch(BASE + path, {
    ...reste,
    headers: { "Content-Type": "application/json", ...(headers ?? {}) },
  });
  if (!reponse.ok) {
    let message = `Erreur ${reponse.status}`;
    try {
      const corps = await reponse.json();
      message = corps.detail ?? corps.message ?? message;
    } catch {
      /* réponse non JSON */
    }
    throw new Error(message);
  }
  if (reponse.status === 204) return undefined as T;
  return (await reponse.json()) as T;
}

export const api = {
  dossiers: () => request<Dossier[]>("/dossiers"),
  dossier: (id: number) => request<Dossier>(`/dossiers/${id}`),
  majDossier: (id: number, params: { taux_tva_defaut?: string; tva_automatique?: boolean }) =>
    request<Dossier>(
      `/dossiers/${id}?` +
        new URLSearchParams(
          Object.entries(params)
            .filter(([, v]) => v !== undefined)
            .map(([k, v]) => [k, String(v)]),
        ).toString(),
      { method: "PATCH" },
    ),
  exercices: (dossierId?: number) =>
    request<Exercice[]>(`/exercices${dossierId ? `?dossier_id=${dossierId}` : ""}`),
  creerExercice: (payload: {
    dossier_id: number;
    date_debut: string;
    date_fin: string;
    libelle?: string;
  }) => request<Exercice>("/exercices", { method: "POST", body: JSON.stringify(payload) }),
  supprimerExercice: (exerciceId: number) =>
    request<{ statut: string; exercice_id: number }>(`/exercices/${exerciceId}`, {
      method: "DELETE",
      headers: { "X-Confirmation": "supprimer" },
    }),
  effacerHistorique: (dossierId: number, conserverId?: number) => {
    const params = new URLSearchParams({ dossier_id: String(dossierId) });
    if (conserverId) params.set("conserver_id", String(conserverId));
    return request<{ statut: string; supprimes: number }>(`/exercices?${params}`, {
      method: "DELETE",
      headers: { "X-Confirmation": "supprimer" },
    });
  },
  urlExport: (
    format: "excel" | "word" | "pdf",
    dossierId?: number,
    exerciceId?: number,
  ) => {
    const params = new URLSearchParams();
    if (dossierId) params.set("dossier_id", String(dossierId));
    if (exerciceId) params.set("exercice_id", String(exerciceId));
    return `${BASE}/export/${format}?${params}`;
  },
  plan: (q: string, classe?: number, limit = 60) => {
    const params = new URLSearchParams({ q, limit: String(limit) });
    if (classe) params.set("classe", String(classe));
    return request<Compte[]>(`/plan-comptable?${params}`);
  },
  creerSuggestion: (payload: OperationIn) =>
    request<Suggestion>("/suggestions", { method: "POST", body: JSON.stringify(payload) }),
  creerBatch: (dossierId: number, exerciceId: number, textes: string[]) =>
    request<Suggestion[]>("/suggestions/batch", {
      method: "POST",
      body: JSON.stringify({ dossier_id: dossierId, exercice_id: exerciceId, textes }),
    }),
  importerFichier: async (
    fichier: File,
    dossierId?: number,
    exerciceId?: number,
  ): Promise<ImportResult> => {
    const form = new FormData();
    form.append("fichier", fichier);
    if (dossierId) form.append("dossier_id", String(dossierId));
    if (exerciceId) form.append("exercice_id", String(exerciceId));
    const reponse = await fetch(`${BASE}/importer`, { method: "POST", body: form });
    if (!reponse.ok) {
      let message = `Erreur ${reponse.status}`;
      try {
        const corps = await reponse.json();
        message = corps.detail ?? message;
      } catch {
        /* réponse non JSON */
      }
      throw new Error(message);
    }
    return (await reponse.json()) as ImportResult;
  },
  importerTexte: (dossierId: number, exerciceId: number, texte: string, nom = "Énoncé collé") =>
    request<ImportResult>("/importer/texte", {
      method: "POST",
      body: JSON.stringify({
        dossier_id: dossierId,
        exercice_id: exerciceId,
        texte,
        nom,
      }),
    }),
  banques: () => request<Compte[]>("/rapprochement/banques"),
  rapprocher: (
    dossierId: number,
    exerciceId: number,
    compteBanque: string,
    texte: string,
    soldeReleve?: string,
    toleranceJours = 5,
  ) =>
    request<Rapprochement>("/rapprochement", {
      method: "POST",
      body: JSON.stringify({
        dossier_id: dossierId,
        exercice_id: exerciceId,
        compte_banque: compteBanque,
        texte,
        solde_releve: soldeReleve || null,
        tolerance_jours: toleranceJours,
      }),
    }),
  rapprocherFichier: async (
    fichier: File,
    dossierId: number,
    exerciceId: number,
    compteBanque: string,
    soldeReleve?: string,
    toleranceJours = 5,
  ): Promise<Rapprochement> => {
    const form = new FormData();
    form.append("fichier", fichier);
    form.append("dossier_id", String(dossierId));
    form.append("exercice_id", String(exerciceId));
    form.append("compte_banque", compteBanque);
    form.append("tolerance_jours", String(toleranceJours));
    if (soldeReleve) form.append("solde_releve", soldeReleve);
    const reponse = await fetch(`${BASE}/rapprochement/fichier`, { method: "POST", body: form });
    if (!reponse.ok) {
      let message = `Erreur ${reponse.status}`;
      try {
        const corps = await reponse.json();
        message = corps.detail ?? message;
      } catch {
        /* réponse non JSON */
      }
      throw new Error(message);
    }
    return (await reponse.json()) as Rapprochement;
  },
  validerTout: (dossierId?: number, exerciceId?: number, valideePar = "comptable") => {
    const params = new URLSearchParams();
    if (dossierId) params.set("dossier_id", String(dossierId));
    if (exerciceId) params.set("exercice_id", String(exerciceId));
    return request<{ validees: number; ignorees: number; erreurs: string[] }>(
      `/suggestions/valider-tout?${params}`,
      { method: "POST", body: JSON.stringify({ confirme: true, validee_par: valideePar }) },
    );
  },
  principes: () => request<Principes>("/principes"),
  assistant: (
    message: string,
    dossierId?: number,
    exerciceId?: number,
    historique: { role: string; texte: string }[] = [],
  ) =>
    request<AssistantReply>("/assistant", {
      method: "POST",
      body: JSON.stringify({
        message,
        dossier_id: dossierId ?? null,
        exercice_id: exerciceId ?? null,
        historique,
      }),
    }),
  suggestions: (dossierId?: number, statut?: string) => {
    const params = new URLSearchParams();
    if (dossierId) params.set("dossier_id", String(dossierId));
    if (statut) params.set("statut", statut);
    return request<Suggestion[]>(`/suggestions?${params}`);
  },
  valider: (id: number, valideePar = "comptable") =>
    request<Ecriture>(`/suggestions/${id}/valider`, {
      method: "POST",
      body: JSON.stringify({ confirme: true, validee_par: valideePar }),
    }),
  rejeter: (id: number) => request<Suggestion>(`/suggestions/${id}/rejeter`, { method: "POST" }),
  journal: (dossierId?: number, exerciceId?: number, journalCode?: string) => {
    const params = new URLSearchParams();
    if (dossierId) params.set("dossier_id", String(dossierId));
    if (exerciceId) params.set("exercice_id", String(exerciceId));
    if (journalCode) params.set("journal_code", journalCode);
    return request<Ecriture[]>(`/journal?${params}`);
  },
  bilan: (dossierId?: number, exerciceId?: number) => {
    const params = new URLSearchParams();
    if (dossierId) params.set("dossier_id", String(dossierId));
    if (exerciceId) params.set("exercice_id", String(exerciceId));
    return request<Bilan>(`/bilan?${params}`);
  },
  urlBilanCsv: (dossierId?: number, exerciceId?: number) => {
    const params = new URLSearchParams();
    if (dossierId) params.set("dossier_id", String(dossierId));
    if (exerciceId) params.set("exercice_id", String(exerciceId));
    return `${BASE}/bilan/export.csv?${params}`;
  },
  stats: (dossierId?: number, exerciceId?: number) => {
    const params = new URLSearchParams();
    if (dossierId) params.set("dossier_id", String(dossierId));
    if (exerciceId) params.set("exercice_id", String(exerciceId));
    return request<Stats>(`/stats?${params}`);
  },
  chargerDemo: (dossierId?: number, exerciceId?: number) => {
    const params = new URLSearchParams();
    if (dossierId) params.set("dossier_id", String(dossierId));
    if (exerciceId) params.set("exercice_id", String(exerciceId));
    return request<Suggestion[]>(`/demo/charger?${params}`, { method: "POST" });
  },
  reinitialiserDemo: (dossierId?: number) =>
    request<{ statut: string }>(
      `/demo/reinitialiser${dossierId ? `?dossier_id=${dossierId}` : ""}`,
      { method: "POST", headers: { "X-Confirmation": "supprimer" } },
    ),
};

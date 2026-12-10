import { createContext, useContext } from "react";
import type { Langue } from "./i18n";
import type { Dossier, Exercice } from "./types";

export interface AppContextValue {
  dossier: Dossier | null;
  exercice: Exercice | null;
  dossiers: Dossier[];
  exercices: Exercice[];
  chargement: boolean;
  erreur: string | null;
  langue: Langue;
  changerLangue: (langue: Langue) => void;
  choisirDossier: (id: number) => void;
  choisirExercice: (id: number) => void;
  rafraichirDossier: () => Promise<void>;
  rafraichirExercices: () => Promise<void>;
}

export const AppContext = createContext<AppContextValue | null>(null);

export function useApp(): AppContextValue {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp doit être utilisé dans AppProvider");
  return ctx;
}

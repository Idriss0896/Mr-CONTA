import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "./api";
import { AppContext } from "./context";
import type { Langue } from "./i18n";
import { stockageLocal } from "./stockage";
import type { Dossier, Exercice } from "./types";

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [dossiers, setDossiers] = useState<Dossier[]>([]);
  const [exercices, setExercices] = useState<Exercice[]>([]);
  const [dossierId, setDossierId] = useState<number | null>(null);
  const [exerciceId, setExerciceId] = useState<number | null>(null);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState<string | null>(null);
  const [langue, setLangue] = useState<Langue>(() =>
    stockageLocal.lire("langue") === "en" ? "en" : "fr",
  );

  const changerLangue = useCallback((valeur: Langue) => {
    setLangue(valeur);
    stockageLocal.ecrire("langue", valeur);
  }, []);

  const chargerExercices = useCallback(async (id: number) => {
    const liste = await api.exercices(id);
    setExercices(liste);
    const memorise = Number(stockageLocal.lire("exerciceId"));
    setExerciceId((courant) => {
      if (courant && liste.some((e) => e.id === courant)) return courant;
      const retrouve = liste.find((e) => e.id === memorise);
      // Par défaut, on ouvre l'exercice le plus récent (liste triée par date de début).
      return retrouve?.id ?? liste[liste.length - 1]?.id ?? null;
    });
  }, []);

  const init = useCallback(async () => {
    setChargement(true);
    setErreur(null);
    try {
      const liste = await api.dossiers();
      setDossiers(liste);
      const memorise = Number(stockageLocal.lire("dossierId"));
      const choisi = liste.find((d) => d.id === memorise) ?? liste[0] ?? null;
      if (choisi) {
        setDossierId(choisi.id);
        stockageLocal.ecrire("dossierId", String(choisi.id));
        await chargerExercices(choisi.id);
      }
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Impossible de charger les dossiers.");
    } finally {
      setChargement(false);
    }
  }, [chargerExercices]);

  useEffect(() => {
    void init();
  }, [init]);

  useEffect(() => {
    if (exerciceId != null) stockageLocal.ecrire("exerciceId", String(exerciceId));
  }, [exerciceId]);

  const choisirDossier = useCallback(
    (id: number) => {
      setDossierId(id);
      stockageLocal.ecrire("dossierId", String(id));
      setExerciceId(null);
      void chargerExercices(id).catch((e) =>
        setErreur(e instanceof Error ? e.message : "Erreur de chargement des exercices."),
      );
    },
    [chargerExercices],
  );

  const rafraichirDossier = useCallback(async () => {
    if (dossierId == null) return;
    const maj = await api.dossier(dossierId);
    setDossiers((liste) => liste.map((d) => (d.id === maj.id ? maj : d)));
  }, [dossierId]);

  const dossier = useMemo(
    () => dossiers.find((d) => d.id === dossierId) ?? null,
    [dossiers, dossierId],
  );
  const exercice = useMemo(
    () => exercices.find((e) => e.id === exerciceId) ?? null,
    [exercices, exerciceId],
  );

  return (
    <AppContext.Provider
      value={{
        dossier,
        exercice,
        dossiers,
        exercices,
        chargement,
        erreur,
        langue,
        changerLangue,
        choisirDossier,
        choisirExercice: setExerciceId,
        rafraichirDossier,
        rafraichirExercices: async () => {
          if (dossierId != null) await chargerExercices(dossierId);
        },
      }}
    >
      {children}
    </AppContext.Provider>
  );
}

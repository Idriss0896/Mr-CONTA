import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { useApp } from "../context";
import { SuggestionCard } from "../components/SuggestionCard";
import type { Suggestion } from "../types";

const FILTRES = [
  { value: "", label: "Toutes" },
  { value: "proposee", label: "Proposées" },
  { value: "ambigue", label: "À préciser" },
  { value: "validee", label: "Validées" },
  { value: "rejetee", label: "Rejetées" },
];

export function File() {
  const { dossier, exercice } = useApp();
  const [filtre, setFiltre] = useState("proposee");
  const [liste, setListe] = useState<Suggestion[]>([]);
  const [chargement, setChargement] = useState(false);
  const [enCours, setEnCours] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const charger = useCallback(async () => {
    if (!dossier) return;
    setChargement(true);
    setErreur(null);
    try {
      setListe(await api.suggestions(dossier.id, filtre || undefined));
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Chargement impossible.");
    } finally {
      setChargement(false);
    }
  }, [dossier, filtre]);

  useEffect(() => {
    void charger();
  }, [charger]);

  async function valider(id: number) {
    setEnCours(true);
    try {
      await api.valider(id);
      await charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Validation impossible.");
    } finally {
      setEnCours(false);
    }
  }

  async function rejeter(id: number) {
    setEnCours(true);
    try {
      await api.rejeter(id);
      await charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Rejet impossible.");
    } finally {
      setEnCours(false);
    }
  }

  async function toutValider() {
    if (!dossier) return;
    const confirme = window.confirm(
      "Valider toutes les propositions équilibrées de l'exercice ? Elles seront enregistrées au journal.",
    );
    if (!confirme) return;
    setEnCours(true);
    setErreur(null);
    setMessage(null);
    try {
      const r = await api.validerTout(dossier.id, exercice?.id);
      setMessage(
        `${r.validees} écriture(s) validée(s).` +
          (r.ignorees > 0 ? ` ${r.ignorees} proposition(s) non validable(s).` : ""),
      );
      await charger();
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Validation en lot impossible.");
    } finally {
      setEnCours(false);
    }
  }

  return (
    <div className="page">
      <header className="page-entete">
        <div>
          <h1>Écritures à valider</h1>
          <p className="sous-titre">
            Chaque proposition reste en attente jusqu'à votre décision explicite.
          </p>
        </div>
        <div className="filtres">
          {FILTRES.map((f) => (
            <button
              key={f.value}
              className={filtre === f.value ? "puce actif" : "puce"}
              onClick={() => setFiltre(f.value)}
            >
              {f.label}
            </button>
          ))}
          <button className="btn btn-primary" disabled={enCours} onClick={toutValider}>
            Tout valider
          </button>
        </div>
      </header>

      {erreur && <div className="alerte">{erreur}</div>}
      {message && <div className="succes">{message}</div>}
      {chargement && <p className="vide">Chargement…</p>}
      {!chargement && liste.length === 0 && (
        <p className="vide">Aucune suggestion dans ce filtre.</p>
      )}

      {liste.map((s) => (
        <SuggestionCard
          key={s.id}
          suggestion={s}
          actions
          enCours={enCours}
          onValider={valider}
          onRejeter={rejeter}
        />
      ))}
    </div>
  );
}

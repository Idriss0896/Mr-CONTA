import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { useApp } from "../context";
import { fcfa } from "../format";
import type { Bilan, Principes, Suggestion } from "../types";
import { SuggestionCard } from "../components/SuggestionCard";

export function Corrige() {
  const { dossier, exercice } = useApp();
  const navigate = useNavigate();
  const [principes, setPrincipes] = useState<Principes | null>(null);
  const [suggestions, setSuggestions] = useState<Suggestion[]>([]);
  const [bilan, setBilan] = useState<Bilan | null>(null);
  const [chargement, setChargement] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);
  const [filtre, setFiltre] = useState<"toutes" | "validees">("toutes");

  const charger = useCallback(async () => {
    if (!dossier) return;
    setChargement(true);
    setErreur(null);
    try {
      const [p, s, b] = await Promise.all([
        api.principes(),
        api.suggestions(dossier.id),
        api.bilan(dossier.id, exercice?.id),
      ]);
      setPrincipes(p);
      setSuggestions(s);
      setBilan(b);
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Corrigé indisponible.");
    } finally {
      setChargement(false);
    }
  }, [dossier, exercice]);

  useEffect(() => {
    void charger();
  }, [charger]);

  const affichees =
    filtre === "validees" ? suggestions.filter((s) => s.statut === "validee") : suggestions;
  const totalDebit = suggestions.reduce((t, s) => t + Number(s.total_debit), 0);
  const validees = suggestions.filter((s) => s.statut === "validee").length;

  return (
    <div className="page">
      <header className="page-entete">
        <div>
          <h1>Corrigé pédagogique</h1>
          <p className="sous-titre">
            Le raisonnement SYSCOHADA révisé 2018 de MR CONTA pour chaque opération : nature du
            compte, sens débit/crédit, journal et contrôle d'équilibre.
          </p>
        </div>
        <div className="filtres">
          <button
            className={filtre === "toutes" ? "puce actif" : "puce"}
            onClick={() => setFiltre("toutes")}
          >
            Toutes ({suggestions.length})
          </button>
          <button
            className={filtre === "validees" ? "puce actif" : "puce"}
            onClick={() => setFiltre("validees")}
          >
            Validées ({validees})
          </button>
        </div>
      </header>

      {erreur && <div className="alerte">{erreur}</div>}
      {chargement && <p className="vide">Préparation du corrigé…</p>}

      {principes && (
        <section className="carte bloc-principes">
          <h2>Rappel de cours — {principes.referentiel}</h2>
          <ul>
            {principes.principes.map((p, i) => (
              <li key={i}>{p}</li>
            ))}
          </ul>
        </section>
      )}

      {bilan && suggestions.length > 0 && (
        <div className="tuiles">
          <div className="tuile">
            <span>Opérations corrigées</span>
            <strong>{suggestions.length}</strong>
          </div>
          <div className="tuile">
            <span>Écritures validées</span>
            <strong>{validees}</strong>
          </div>
          <div className="tuile">
            <span>Total débit des propositions</span>
            <strong>{fcfa(totalDebit)}</strong>
          </div>
          <div className={bilan.equilibre ? "tuile ok" : "tuile ko"}>
            <span>Bilan après validation</span>
            <strong>{bilan.equilibre ? "Équilibré" : `Écart ${fcfa(bilan.ecart)}`}</strong>
          </div>
        </div>
      )}

      {bilan && suggestions.length > 0 && (
        <p className="mention">
          Résultat de l'exercice : {fcfa(bilan.resultat)} · Actif net {fcfa(bilan.total_actif_net)} ·{" "}
          Passif {fcfa(bilan.total_passif)} ·{" "}
          <button className="lien-inline" onClick={() => navigate("/bilan")}>
            ouvrir le bilan détaillé
          </button>
        </p>
      )}

      {!chargement && suggestions.length === 0 && (
        <p className="vide">
          Aucune opération pour l'instant. Importez un énoncé depuis l'écran Nouvel exercice.
        </p>
      )}

      {affichees.map((s) => (
        <SuggestionCard key={s.id} suggestion={s} />
      ))}
    </div>
  );
}

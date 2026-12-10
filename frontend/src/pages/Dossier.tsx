import { useEffect, useState } from "react";
import { api } from "../api";
import { useApp } from "../context";
import { fcfa } from "../format";
import type { Stats } from "../types";

export function Dossier() {
  const { dossier, exercice, rafraichirDossier } = useApp();
  const [taux, setTaux] = useState("18");
  const [tvaAuto, setTvaAuto] = useState(false);
  const [stats, setStats] = useState<Stats | null>(null);
  const [enCours, setEnCours] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [erreur, setErreur] = useState<string | null>(null);

  useEffect(() => {
    if (dossier) {
      setTaux(dossier.taux_tva_defaut);
      setTvaAuto(dossier.tva_automatique);
    }
  }, [dossier]);

  useEffect(() => {
    if (!dossier || !exercice) {
      setStats(null);
      return;
    }
    api
      .stats(dossier.id, exercice.id)
      .then(setStats)
      .catch(() => setStats(null));
  }, [dossier, exercice]);

  async function enregistrer(e: React.FormEvent) {
    e.preventDefault();
    if (!dossier) return;
    setEnCours(true);
    setErreur(null);
    setMessage(null);
    try {
      await api.majDossier(dossier.id, { taux_tva_defaut: taux, tva_automatique: tvaAuto });
      await rafraichirDossier();
      setMessage("Paramètres du dossier enregistrés.");
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Enregistrement impossible.");
    } finally {
      setEnCours(false);
    }
  }

  if (!dossier) return <p className="vide">Aucun dossier sélectionné.</p>;

  return (
    <div className="page">
      <header className="page-entete">
        <div>
          <h1>Paramètres</h1>
          <p className="sous-titre">TVA, référentiel comptable et données de l'exercice courant.</p>
        </div>
      </header>

      {erreur && <div className="alerte">{erreur}</div>}
      {message && <div className="succes">{message}</div>}

      <div className="grille-deux">
        <div className="carte">
          <h2>Référentiel</h2>
          <dl className="details">
            <dt>Plan comptable</dt>
            <dd>SYSCOHADA révisé 2018</dd>
            <dt>Devise</dt>
            <dd>{dossier.devise}</dd>
            <dt>Montants</dt>
            <dd>FCFA, sans décimale</dd>
          </dl>
        </div>

        <form className="carte" onSubmit={enregistrer}>
          <h2>Paramètres de TVA</h2>
          <label>
            Taux de TVA par défaut (%)
            <input
              type="number"
              min="0"
              max="30"
              step="0.5"
              value={taux}
              onChange={(e) => setTaux(e.target.value)}
            />
          </label>
          <label className="case">
            <input type="checkbox" checked={tvaAuto} onChange={(e) => setTvaAuto(e.target.checked)} />
            Appliquer automatiquement la TVA aux opérations
          </label>
          <p className="aide">
            Désactivé par défaut pour les exercices pédagogiques : la TVA n'est ajoutée que si
            elle est explicitement demandée.
          </p>
          <button className="btn btn-primary" type="submit" disabled={enCours}>
            Enregistrer
          </button>
        </form>
      </div>

      {stats && (
        <div className="tuiles">
          <div className="tuile">
            <span>Suggestions en attente</span>
            <strong>{stats.suggestions_proposees}</strong>
          </div>
          <div className="tuile">
            <span>À préciser</span>
            <strong>{stats.suggestions_ambigues}</strong>
          </div>
          <div className="tuile">
            <span>Écritures passées</span>
            <strong>{stats.ecritures_validees}</strong>
          </div>
          <div className="tuile">
            <span>Total débit = crédit</span>
            <strong>{fcfa(stats.total_debit)}</strong>
          </div>
        </div>
      )}
    </div>
  );
}

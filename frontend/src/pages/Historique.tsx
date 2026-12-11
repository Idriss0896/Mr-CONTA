import { useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { useApp } from "../context";
import { dateFr, fcfa } from "../format";
import type { Stats } from "../types";

type StatsParExercice = Record<number, Stats>;

export function Historique() {
  const { dossier, exercices, exercice, choisirExercice, rafraichirExercices } = useApp();
  const navigate = useNavigate();
  const [stats, setStats] = useState<StatsParExercice>({});
  const [chargementStats, setChargementStats] = useState(false);
  const [debut, setDebut] = useState("");
  const [fin, setFin] = useState("");
  const [libelle, setLibelle] = useState("");
  const [enCours, setEnCours] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [dialogue, setDialogue] = useState<
    { type: "exercice"; id: number; nom: string } | { type: "tout" } | null
  >(null);

  const tries = useMemo(
    () => [...exercices].sort((a, b) => b.date_debut.localeCompare(a.date_debut)),
    [exercices],
  );

  useEffect(() => {
    if (!dossier || exercices.length === 0) {
      setStats({});
      return;
    }
    let annule = false;
    setChargementStats(true);
    Promise.all(
      exercices.map(async (e) => [e.id, await api.stats(dossier.id, e.id)] as const),
    )
      .then((paires) => {
        if (annule) return;
        const map: StatsParExercice = {};
        for (const [id, valeur] of paires) map[id] = valeur;
        setStats(map);
      })
      .catch(() => {
        if (!annule) setStats({});
      })
      .finally(() => {
        if (!annule) setChargementStats(false);
      });
    return () => {
      annule = true;
    };
  }, [dossier, exercices]);

  async function creerExercice(e: React.FormEvent) {
    e.preventDefault();
    if (!dossier) return;
    setErreur(null);
    setMessage(null);
    if (!debut || !fin) {
      setErreur("Renseignez la date de début et la date de fin de l'exercice.");
      return;
    }
    setEnCours(true);
    try {
      const cree = await api.creerExercice({
        dossier_id: dossier.id,
        date_debut: debut,
        date_fin: fin,
        libelle,
      });
      await rafraichirExercices();
      choisirExercice(cree.id);
      setDebut("");
      setFin("");
      setLibelle("");
      setMessage(`Exercice « ${cree.libelle} » créé et sélectionné.`);
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Création de l'exercice impossible.");
    } finally {
      setEnCours(false);
    }
  }

  function ouvrir(id: number, destination: string) {
    choisirExercice(id);
    navigate(destination);
  }

  async function supprimerExercice(id: number) {
    if (!dossier) return;
    const cible = exercices.find((e) => e.id === id);
    const nom = cible?.libelle || `Exercice ${cible?.date_debut.slice(0, 4) ?? ""}`;
    setDialogue(null);
    setErreur(null);
    setMessage(null);
    setEnCours(true);
    try {
      await api.supprimerExercice(id);
      const restants = exercices.filter((e) => e.id !== id);
      await rafraichirExercices();
      const verification = await api.exercices(dossier.id);
      if (verification.some((e) => e.id === id)) {
        throw new Error(
          "La suppression n'a pas été confirmée par la base de données. Réessayez.",
        );
      }
      if (exercice?.id === id && restants.length > 0) {
        choisirExercice(restants[restants.length - 1].id);
      }
      setMessage(`Exercice « ${nom} » supprimé définitivement de la base.`);
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Suppression impossible.");
    } finally {
      setEnCours(false);
    }
  }

  async function effacerTout() {
    if (!dossier) return;
    setDialogue(null);
    setErreur(null);
    setMessage(null);
    setEnCours(true);
    try {
      const res = await api.effacerHistorique(dossier.id, exercice?.id);
      await rafraichirExercices();
      setMessage(
        res.supprimes > 0
          ? `${res.supprimes} exercice(s) supprimé(s) définitivement de la base.`
          : "Aucun ancien exercice à supprimer.",
      );
    } catch (err) {
      setErreur(err instanceof Error ? err.message : "Effacement impossible.");
    } finally {
      setEnCours(false);
    }
  }

  if (!dossier) {
    return <p className="vide">Aucun dossier sélectionné.</p>;
  }

  return (
    <div className="page page-historique">
      <header className="page-entete">
        <div>
          <h1>Historique des exercices</h1>
          <p className="sous-titre">
            Retrouvez tous les exercices de {dossier.raison_sociale}, ouvrez-en un et consultez
            uniquement ses propres chiffres.
          </p>
        </div>
        <span className="histo-compteur">
          <strong>{exercices.length}</strong> exercice{exercices.length > 1 ? "s" : ""}
        </span>
      </header>

      {exercices.length > 1 && (
        <div className="histo-barre">
          <button className="btn btn-danger-ghost" type="button" onClick={() => setDialogue({ type: "tout" })}>
            Effacer l'historique
          </button>
          <span className="histo-barre-note">
            L'exercice en cours est conservé.
          </span>
        </div>
      )}

      {erreur && <div className="alerte">{erreur}</div>}
      {message && <div className="succes">{message}</div>}

      <details className="histo-nouveau carte">
        <summary>
          <span className="histo-plus" aria-hidden="true">
            +
          </span>
          <span>
            <strong>Nouvel exercice</strong>
            <small>Ajoutez une année comptable à l'historique</small>
          </span>
        </summary>
        <form className="histo-form" onSubmit={creerExercice}>
          <label>
            Libellé
            <input
              type="text"
              value={libelle}
              onChange={(e) => setLibelle(e.target.value)}
              placeholder="Exercice 2027"
            />
          </label>
          <label>
            Date de début
            <input type="date" value={debut} onChange={(e) => setDebut(e.target.value)} />
          </label>
          <label>
            Date de fin
            <input type="date" value={fin} onChange={(e) => setFin(e.target.value)} />
          </label>
          <button className="btn btn-primary histo-creer" type="submit" disabled={enCours}>
            {enCours ? "Création…" : "Créer l'exercice"}
          </button>
        </form>
      </details>

      {tries.length === 0 && (
        <p className="vide">Aucun exercice pour ce dossier. Créez le premier ci-dessus.</p>
      )}

      <div className="histo-liste">
        {tries.map((e) => {
          const actif = exercice?.id === e.id;
          const s = stats[e.id];
          return (
            <article className={actif ? "histo-carte actif" : "histo-carte"} key={e.id}>
              <div className="histo-entete">
                <div className="histo-titre">
                  <span className="histo-annee">{e.date_debut.slice(0, 4)}</span>
                  <div>
                    <h2>{e.libelle || `Exercice ${e.date_debut.slice(0, 4)}`}</h2>
                    <p>
                      {dateFr(e.date_debut)} → {dateFr(e.date_fin)}
                    </p>
                  </div>
                </div>
                <div className="histo-badges">
                  {actif && <span className="histo-badge actif">En cours</span>}
                  <span className="histo-badge">{e.statut}</span>
                </div>
              </div>

              <div className="histo-stats">
                <div>
                  <span>Écritures passées</span>
                  <strong>
                    {chargementStats && !s ? "…" : (s?.ecritures_validees ?? 0)}
                  </strong>
                </div>
                <div>
                  <span>Total débit</span>
                  <strong>{s ? fcfa(s.total_debit) : "—"}</strong>
                </div>
                <div>
                  <span>À préciser</span>
                  <strong>{s ? s.suggestions_ambigues : "—"}</strong>
                </div>
              </div>

              <div className="histo-actions">
                <button
                  className="btn btn-primary"
                  type="button"
                  onClick={() => ouvrir(e.id, "/bilan")}
                >
                  Ouvrir le bilan
                </button>
                <button
                  className="btn btn-ghost"
                  type="button"
                  onClick={() => ouvrir(e.id, "/journal")}
                >
                  Voir le journal
                </button>
                <button
                  className="btn btn-danger-ghost"
                  type="button"
                  onClick={() =>
                    setDialogue({
                      type: "exercice",
                      id: e.id,
                      nom: e.libelle || `Exercice ${e.date_debut.slice(0, 4)}`,
                    })
                  }
                  title="Supprimer cet exercice"
                >
                  Supprimer
                </button>
              </div>
            </article>
          );
        })}
      </div>

      {dialogue && (
        <div
          className="modale-fond"
          role="presentation"
          onClick={(event) => {
            if (event.target === event.currentTarget) setDialogue(null);
          }}
        >
          <div className="modale" role="dialog" aria-modal="true" aria-labelledby="modale-titre">
            <h2 id="modale-titre">
              {dialogue.type === "tout"
                ? "Effacer tout l'historique ?"
                : "Supprimer cet exercice ?"}
            </h2>
            <p>
              {dialogue.type === "tout" ? (
                <>
                  Tous les exercices sauf celui en cours seront effacés de la base de données,
                  avec leurs écritures et suggestions. Cette action est irréversible.
                </>
              ) : (
                <>
                  L'exercice « {dialogue.nom} » et toutes ses écritures seront effacés
                  définitivement de la base de données. Cette action est irréversible.
                </>
              )}
            </p>
            <div className="modale-actions">
              <button className="btn btn-ghost" type="button" onClick={() => setDialogue(null)}>
                Annuler
              </button>
              <button
                className="btn btn-danger"
                type="button"
                disabled={enCours}
                onClick={() => {
                  if (dialogue.type === "tout") void effacerTout();
                  else void supprimerExercice(dialogue.id);
                }}
              >
                {enCours ? "Suppression…" : "Supprimer définitivement"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

import { useEffect, useRef, useState } from "react";
import { api } from "../api";
import { useApp } from "../context";
import { dateFr, fcfa } from "../format";
import type { Compte, Rapprochement } from "../types";

const EXTENSIONS = ".jpg,.jpeg,.png,.webp,.bmp,.tif,.tiff,.pdf,.docx,.xlsx,.txt,.csv,.md";

function Sens({ sens }: { sens: string }) {
  if (sens === "entree") return <span className="etat ok">Entrée</span>;
  if (sens === "sortie") return <span className="etat ko">Sortie</span>;
  return <span className="etat neutre">Sens à préciser</span>;
}

export function RapprochementPage() {
  const { dossier, exercice } = useApp();
  const [banques, setBanques] = useState<Compte[]>([]);
  const [compte, setCompte] = useState("521");
  const [texte, setTexte] = useState("");
  const [solde, setSolde] = useState("");
  const [tolerance, setTolerance] = useState("5");
  const [resultat, setResultat] = useState<Rapprochement | null>(null);
  const [enCours, setEnCours] = useState(false);
  const [survol, setSurvol] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const fichierRef = useRef<HTMLInputElement>(null);

  const pret = dossier != null && exercice != null;

  useEffect(() => {
    setResultat(null);
    setMessage(null);
    setErreur(null);
  }, [exercice?.id]);

  useEffect(() => {
    api
      .banques()
      .then((liste) => {
        setBanques(liste);
        if (liste.length > 0 && !liste.some((c) => c.numero === compte)) {
          setCompte(liste[0].numero);
        }
      })
      .catch(() => setBanques([]));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function analyser() {
    if (!pret || !texte.trim()) {
      setErreur("Collez ou importez d'abord un relevé bancaire.");
      return;
    }
    setEnCours(true);
    setErreur(null);
    setMessage(null);
    try {
      const res = await api.rapprocher(
        dossier!.id,
        exercice!.id,
        compte,
        texte,
        solde || undefined,
        Number(tolerance) || 0,
      );
      setResultat(res);
      setMessage(res.resume);
    } catch (err) {
      setResultat(null);
      setErreur(err instanceof Error ? err.message : "Rapprochement impossible.");
    } finally {
      setEnCours(false);
    }
  }

  async function importer(fichier: File) {
    if (!pret) return;
    setEnCours(true);
    setErreur(null);
    setMessage(null);
    try {
      const res = await api.rapprocherFichier(
        fichier,
        dossier!.id,
        exercice!.id,
        compte,
        solde || undefined,
        Number(tolerance) || 0,
      );
      setResultat(res);
      setMessage(`${res.resume} (relevé lu dans « ${fichier.name} »)`);
    } catch (err) {
      setResultat(null);
      setErreur(err instanceof Error ? err.message : "Rapprochement impossible.");
    } finally {
      setEnCours(false);
      if (fichierRef.current) fichierRef.current.value = "";
    }
  }

  function surFichier(e: React.ChangeEvent<HTMLInputElement>) {
    const fichier = e.target.files?.[0];
    if (fichier) void importer(fichier);
  }

  function surDepot(e: React.DragEvent) {
    e.preventDefault();
    setSurvol(false);
    const fichier = e.dataTransfer.files?.[0];
    if (fichier) void importer(fichier);
  }

  return (
    <div className="page">
      <header className="page-entete">
        <div>
          <h1>Rapprochement bancaire</h1>
          <p className="sous-titre">
            Déposez le relevé de banque (photo, PDF, Excel, texte) : MR CONTA le compare uniquement
            aux écritures de l'exercice traité, signale les opérations manquantes et propose les
            imputations.
          </p>
        </div>
      </header>

      {!pret && <div className="alerte">Aucun dossier ou exercice disponible.</div>}
      {erreur && <div className="alerte">{erreur}</div>}
      {message && <div className="succes">{message}</div>}

      <section
        className={survol ? "carte zone-import survol" : "carte zone-import"}
        onDragOver={(e) => {
          e.preventDefault();
          setSurvol(true);
        }}
        onDragLeave={() => setSurvol(false)}
        onDrop={surDepot}
      >
        <div className="zone-import-texte">
          <h2>Importer un relevé bancaire</h2>
          <p>
            Photo du relevé, PDF, Word, Excel, TXT ou CSV. Chaque ligne doit contenir une date, un
            libellé et un montant. Les mots « débit / retrait » et « crédit / versement » orientent
            le sens de l'opération.
          </p>
        </div>
        <div className="zone-import-actions">
          <input ref={fichierRef} type="file" accept={EXTENSIONS} onChange={surFichier} hidden />
          <button
            className="btn btn-primary"
            type="button"
            disabled={enCours || !pret}
            onClick={() => fichierRef.current?.click()}
          >
            {enCours ? "Analyse en cours…" : "Choisir un relevé"}
          </button>
          <span className="aide">JPG, PNG, PDF, DOCX, XLSX, TXT, CSV — 20 Mo max.</span>
        </div>
      </section>

      <section className="carte formulaire-saisie">
        <div className="grille-champs">
          <label>
            Compte de banque
            <select value={compte} onChange={(e) => setCompte(e.target.value)}>
              {banques.map((b) => (
                <option key={b.numero} value={b.numero}>
                  {b.numero} — {b.intitule}
                </option>
              ))}
            </select>
          </label>
          <label>
            Solde du relevé (FCFA, facultatif)
            <input
              type="number"
              min="0"
              step="1"
              value={solde}
              onChange={(e) => setSolde(e.target.value)}
              placeholder="845000"
            />
          </label>
          <label>
            Tolérance de date (jours)
            <input
              type="number"
              min="0"
              max="60"
              step="1"
              value={tolerance}
              onChange={(e) => setTolerance(e.target.value)}
            />
          </label>
        </div>

        <label className="champ-large">
          Contenu du relevé
          <textarea
            rows={9}
            value={texte}
            onChange={(e) => setTexte(e.target.value)}
            placeholder={"08/01/2026 Virement fournisseur SOTRAM 150 000\n09/01/2026 Versement client DIARRA 200 000\n31/01/2026 Frais bancaires 5 000\n31/01/2026 Solde 845 000"}
          />
        </label>

        <div className="formulaire-pied">
          <span className="aide">
            Une ligne de solde (« Solde ... ») permet de calculer l'écart automatiquement.
          </span>
          <div className="actions">
            <button className="btn btn-ghost" type="button" onClick={() => setTexte("")} disabled={enCours}>
              Effacer
            </button>
            <button
              className="btn btn-primary"
              type="button"
              onClick={analyser}
              disabled={enCours || !pret}
            >
              {enCours ? "Rapprochement…" : "Rapprocher le relevé"}
            </button>
          </div>
        </div>
      </section>

      {resultat && (
        <>
          <div className="tuiles">
            <div className="tuile">
              <span>Solde comptable ({resultat.compte_banque})</span>
              <strong>{fcfa(resultat.solde_comptable)}</strong>
            </div>
            <div className="tuile">
              <span>Solde du relevé</span>
              <strong>{resultat.solde_releve == null ? "—" : fcfa(resultat.solde_releve)}</strong>
            </div>
            <div className={resultat.ecart != null && Number(resultat.ecart) === 0 ? "tuile ok" : "tuile ko"}>
              <span>Écart</span>
              <strong>{resultat.ecart == null ? "Non calculable" : fcfa(resultat.ecart)}</strong>
            </div>
            <div className="tuile">
              <span>Opérations rapprochées</span>
              <strong>
                {resultat.rapprochees.length} / {resultat.lignes_releve.length}
              </strong>
            </div>
          </div>

          {resultat.avertissements.length > 0 && (
            <ul className="avertissement">
              {resultat.avertissements.map((a, i) => (
                <li key={i}>{a}</li>
              ))}
            </ul>
          )}

          <section className="carte bloc-rappro">
            <h2>Mouvements rapprochés</h2>
            {resultat.rapprochees.length === 0 ? (
              <p className="vide">Aucun mouvement commun entre le relevé et la comptabilité.</p>
            ) : (
              <table>
                <thead>
                  <tr>
                    <th>Date relevé</th>
                    <th>Libellé du relevé</th>
                    <th className="num">Montant</th>
                    <th>Écriture comptable</th>
                    <th>Pièce</th>
                    <th className="num">Écart</th>
                  </tr>
                </thead>
                <tbody>
                  {resultat.rapprochees.map((m, i) => (
                    <tr key={i}>
                      <td>{dateFr(m.releve.date_operation)}</td>
                      <td>{m.releve.libelle}</td>
                      <td className="num">{fcfa(m.releve.montant)}</td>
                      <td>
                        {dateFr(m.compta.date_operation)} · {m.compta.libelle}
                      </td>
                      <td className="mono">{m.compta.reference_piece ?? `ECR-${m.compta.ecriture_id}`}</td>
                      <td className="num">{m.ecart_jours === 999 ? "—" : `${m.ecart_jours} j`}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>

          <div className="grille-deux">
            <section className="carte bloc-rappro">
              <h2>Sur le relevé, absentes en comptabilité</h2>
              {resultat.releve_non_rapproche.length === 0 ? (
                <p className="vide">Toutes les lignes du relevé ont trouvé une écriture.</p>
              ) : (
                <table>
                  <thead>
                    <tr>
                      <th>Date</th>
                      <th>Libellé</th>
                      <th>Sens</th>
                      <th className="num">Montant</th>
                    </tr>
                  </thead>
                  <tbody>
                    {resultat.releve_non_rapproche.map((l, i) => (
                      <tr key={i}>
                        <td>{dateFr(l.date_operation)}</td>
                        <td>{l.libelle}</td>
                        <td>
                          <Sens sens={l.sens} />
                        </td>
                        <td className="num">{fcfa(l.montant)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </section>

            <section className="carte bloc-rappro">
              <h2>En comptabilité, absentes du relevé</h2>
              {resultat.compta_non_rapproche.length === 0 ? (
                <p className="vide">Toutes les écritures de banque figurent sur le relevé.</p>
              ) : (
                <table>
                  <thead>
                    <tr>
                      <th>Date</th>
                      <th>Libellé</th>
                      <th className="num">Montant</th>
                    </tr>
                  </thead>
                  <tbody>
                    {resultat.compta_non_rapproche.map((m, i) => (
                      <tr key={i}>
                        <td>{dateFr(m.date_operation)}</td>
                        <td>{m.libelle}</td>
                        <td className="num">{fcfa(m.montant)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </section>
          </div>

          {resultat.pistes.length > 0 && (
            <section className="carte bloc-rappro">
              <h2>Pistes d'écriture pour les lignes non rapprochées</h2>
              <p className="aide">
                MR CONTA propose l'imputation pour compléter le journal.
              </p>
              <table>
                <thead>
                  <tr>
                    <th>Opération</th>
                    <th>Débit</th>
                    <th>Crédit</th>
                    <th className="num">Montant</th>
                    <th>Pourquoi</th>
                  </tr>
                </thead>
                <tbody>
                  {resultat.pistes.map((p, i) => (
                    <tr key={i}>
                      <td>{p.libelle}</td>
                      <td className="mono">{p.compte_debit}</td>
                      <td className="mono">{p.compte_credit}</td>
                      <td className="num">{fcfa(p.montant)}</td>
                      <td className="justification-texte">{p.explication}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </section>
          )}
        </>
      )}
    </div>
  );
}

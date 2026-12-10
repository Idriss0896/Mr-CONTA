import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { useApp } from "../context";
import { dateFr, fcfa } from "../format";
import type { Ecriture } from "../types";

const JOURNAUX = ["", "ACH", "VTE", "BQ", "CAI", "OD"];

export function Journal() {
  const { dossier, exercice } = useApp();
  const [liste, setListe] = useState<Ecriture[]>([]);
  const [journal, setJournal] = useState("");
  const [chargement, setChargement] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);

  const charger = useCallback(async () => {
    if (!dossier || !exercice) {
      setListe([]);
      return;
    }
    setChargement(true);
    setErreur(null);
    setListe([]);
    try {
      setListe(await api.journal(dossier.id, exercice.id, journal || undefined));
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Chargement impossible.");
    } finally {
      setChargement(false);
    }
  }, [dossier, exercice, journal]);

  useEffect(() => {
    void charger();
  }, [charger]);

  const totalDebit = liste.reduce((t, e) => t + Number(e.total_debit), 0);

  return (
    <div className="page">
      <header className="page-entete">
        <div>
          <h1>Journal comptable</h1>
          <p className="sous-titre">
            Écritures de l'exercice traité uniquement, conformément au plan SYSCOHADA.
          </p>
        </div>
        <div className="filtres">
          {JOURNAUX.map((j) => (
            <button
              key={j}
              className={journal === j ? "puce actif" : "puce"}
              onClick={() => setJournal(j)}
            >
              {j || "Tous"}
            </button>
          ))}
        </div>
      </header>

      {dossier && exercice && liste.length > 0 && (
        <div className="export-barre">
          <span className="export-titre">Exporter cet exercice</span>
          <a className="btn btn-ghost" href={api.urlExport("excel", dossier.id, exercice.id)}>
            📊 Excel
          </a>
          <a className="btn btn-ghost" href={api.urlExport("word", dossier.id, exercice.id)}>
            📝 Word
          </a>
          <a className="btn btn-ghost" href={api.urlExport("pdf", dossier.id, exercice.id)}>
            📄 PDF
          </a>
        </div>
      )}

      {erreur && <div className="alerte">{erreur}</div>}
      {chargement && <p className="vide">Chargement…</p>}

      {!chargement && liste.length === 0 && (
        <p className="vide">Aucune écriture passée pour l'instant.</p>
      )}

      {liste.length > 0 && (
        <div className="carte">
          <table className="table-journal">
            <thead>
              <tr>
                <th>Date</th>
                <th>Pièce</th>
                <th>Journal</th>
                <th>Libellé</th>
                <th>Tiers</th>
                <th>Compte</th>
                <th className="num">Débit</th>
                <th className="num">Crédit</th>
              </tr>
            </thead>
            <tbody>
              {liste.map((e) =>
                e.lignes.map((l, idx) => (
                  <tr key={`${e.id}-${idx}`} className={idx === 0 ? "debut-ecriture" : ""}>
                    {idx === 0 && (
                      <>
                        <td rowSpan={e.lignes.length}>{dateFr(e.date_operation)}</td>
                        <td rowSpan={e.lignes.length} className="mono">
                          {e.reference_piece ?? `ECR-${e.id}`}
                        </td>
                        <td rowSpan={e.lignes.length}>{e.journal_code}</td>
                        <td rowSpan={e.lignes.length} className="libelle-long">
                          {e.libelle}
                        </td>
                        <td rowSpan={e.lignes.length}>{e.tiers ?? "—"}</td>
                      </>
                    )}
                    <td className="mono">
                      {l.compte_numero} <span className="intitule-min">{l.intitule}</span>
                    </td>
                    <td className="num">{Number(l.debit) > 0 ? fcfa(l.debit) : "—"}</td>
                    <td className="num">{Number(l.credit) > 0 ? fcfa(l.credit) : "—"}</td>
                  </tr>
                )),
              )}
            </tbody>
            <tfoot>
              <tr>
                <td colSpan={6}>
                  {liste.length} écriture(s) — total débit
                </td>
                <td className="num">{fcfa(totalDebit)}</td>
                <td className="num">{fcfa(totalDebit)}</td>
              </tr>
            </tfoot>
          </table>
        </div>
      )}
    </div>
  );
}

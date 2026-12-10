import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import { useApp } from "../context";
import { fcfa } from "../format";
import type { Bilan as BilanType, BilanLigne } from "../types";

function TableauBilan({ titre, lignes }: { titre: string; lignes: BilanLigne[] }) {
  return (
    <div className="carte bloc-bilan">
      <h2>{titre}</h2>
      <table className="table-bilan">
        <thead>
          <tr>
            <th>Code</th>
            <th>Libellé</th>
            <th className="num">Brut</th>
            <th className="num">Amortissements</th>
            <th className="num">Net</th>
          </tr>
        </thead>
        <tbody>
          {lignes.map((l) => (
            <tr key={`${l.code_ligne}-${l.libelle}`} className={l.niveau === "total" ? "ligne-total" : ""}>
              <td className="mono">{l.code_ligne}</td>
              <td>{l.libelle}</td>
              <td className="num">{fcfa(l.brut)}</td>
              <td className="num">{l.niveau === "total" ? "—" : fcfa(l.amortissement)}</td>
              <td className="num">{fcfa(l.net)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Bilan() {
  const { dossier, exercice } = useApp();
  const [bilan, setBilan] = useState<BilanType | null>(null);
  const [chargement, setChargement] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);

  const charger = useCallback(async () => {
    if (!dossier || !exercice) {
      setBilan(null);
      return;
    }
    setChargement(true);
    setErreur(null);
    setBilan(null);
    try {
      setBilan(await api.bilan(dossier.id, exercice.id));
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Bilan indisponible.");
    } finally {
      setChargement(false);
    }
  }, [dossier, exercice]);

  useEffect(() => {
    void charger();
  }, [charger]);

  return (
    <div className="page">
      <header className="page-entete">
        <div>
          <h1>Bilan</h1>
          <p className="sous-titre">
            Maquette simplifiée par classes de comptes, construite uniquement à partir des
            écritures de l'exercice traité. Le modèle officiel complet n'est pas encore intégré.
          </p>
        </div>
        {bilan && (
          <a className="btn btn-ghost" href={api.urlBilanCsv(dossier?.id, exercice?.id)}>
            Exporter en CSV
          </a>
        )}
      </header>

      {erreur && <div className="alerte">{erreur}</div>}
      {chargement && <p className="vide">Calcul…</p>}

      {bilan && (
        <>
          <div className="tuiles">
            <div className="tuile">
              <span>Total actif net</span>
              <strong>{fcfa(bilan.total_actif_net)}</strong>
            </div>
            <div className="tuile">
              <span>Total passif</span>
              <strong>{fcfa(bilan.total_passif)}</strong>
            </div>
            <div className="tuile">
              <span>Résultat de l'exercice</span>
              <strong>{fcfa(bilan.resultat)}</strong>
            </div>
            <div className={bilan.equilibre ? "tuile ok" : "tuile ko"}>
              <span>Équilibre</span>
              <strong>{bilan.equilibre ? "Équilibré" : `Écart ${fcfa(bilan.ecart)}`}</strong>
            </div>
          </div>

          <p className="mention">
            Version de la maquette : {bilan.version_maquette}
            {bilan.referentiel_incomplet && " · référentiel partiel"}
          </p>

          <div className="colonnes-bilan">
            <TableauBilan titre="Actif" lignes={bilan.actif} />
            <TableauBilan titre="Passif" lignes={bilan.passif} />
          </div>
        </>
      )}
    </div>
  );
}

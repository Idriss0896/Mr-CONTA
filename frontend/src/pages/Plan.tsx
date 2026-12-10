import { useCallback, useEffect, useState } from "react";
import { api } from "../api";
import type { Compte } from "../types";

const CLASSES = [
  { value: 0, label: "Toutes" },
  { value: 1, label: "1 · Ressources durables" },
  { value: 2, label: "2 · Actif immobilisé" },
  { value: 3, label: "3 · Stocks" },
  { value: 4, label: "4 · Tiers" },
  { value: 5, label: "5 · Trésorerie" },
  { value: 6, label: "6 · Charges" },
  { value: 7, label: "7 · Produits" },
  { value: 8, label: "8 · Autres charges et produits" },
];

export function Plan() {
  const [q, setQ] = useState("");
  const [classe, setClasse] = useState(0);
  const [liste, setListe] = useState<Compte[]>([]);
  const [chargement, setChargement] = useState(false);
  const [erreur, setErreur] = useState<string | null>(null);

  const charger = useCallback(async () => {
    setChargement(true);
    setErreur(null);
    try {
      setListe(await api.plan(q, classe || undefined, 100));
    } catch (e) {
      setErreur(e instanceof Error ? e.message : "Recherche impossible.");
    } finally {
      setChargement(false);
    }
  }, [q, classe]);

  useEffect(() => {
    const timer = setTimeout(() => void charger(), 250);
    return () => clearTimeout(timer);
  }, [charger]);

  return (
    <div className="page">
      <header className="page-entete">
        <div>
          <h1>Plan comptable SYSCOHADA</h1>
          <p className="sous-titre">
            Référentiel officiel révisé 2018 importé en base. MR CONTA ne propose que des comptes
            existants dans ce plan.
          </p>
        </div>
      </header>

      <div className="barre-recherche">
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Rechercher par numéro ou intitulé (ex. fournitures, 601, clients…)"
        />
        <select value={classe} onChange={(e) => setClasse(Number(e.target.value))}>
          {CLASSES.map((c) => (
            <option key={c.value} value={c.value}>
              {c.label}
            </option>
          ))}
        </select>
      </div>

      {erreur && <div className="alerte">{erreur}</div>}
      {chargement && <p className="vide">Recherche…</p>}
      {!chargement && liste.length === 0 && <p className="vide">Aucun compte trouvé.</p>}

      {liste.length > 0 && (
        <div className="carte">
          <table>
            <thead>
              <tr>
                <th>Numéro</th>
                <th>Intitulé</th>
                <th>Classe</th>
                <th>Sens normal</th>
                <th>Mouvementable</th>
              </tr>
            </thead>
            <tbody>
              {liste.map((c) => (
                <tr key={c.numero}>
                  <td className="mono">{c.numero}</td>
                  <td>{c.intitule}</td>
                  <td>{c.classe}</td>
                  <td>{c.sens_normal}</td>
                  <td>
                    {c.mouvementable ? (
                      <span className="etat ok">Oui</span>
                    ) : (
                      <span className="etat neutre">Regroupement</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

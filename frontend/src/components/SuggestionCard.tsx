import type { Suggestion } from "../types";
import { dateFr, fcfa } from "../format";

const LIBELLES_STATUT: Record<string, string> = {
  proposee: "Proposée",
  ambigue: "À préciser",
  validee: "Passée",
  rejetee: "Rejetée",
};

const LIBELLES_TYPE: Record<string, string> = {
  achat_marchandises: "Achat de marchandises",
  achat_matieres: "Achat de matières",
  achat_fournitures: "Achat de fournitures",
  achat_services: "Achat de services",
  achat_immobilisation: "Achat d'immobilisation",
  vente_marchandises: "Vente de marchandises",
  vente_services: "Vente de services",
  vente_immobilisation: "Vente d'immobilisation",
  reglement_fournisseur: "Règlement fournisseur",
  reglement_immobilisation: "Règlement fournisseur d'immobilisation",
  encaissement_client: "Encaissement client",
  virement_banque_caisse: "Virement banque → caisse",
  paiement_loyer: "Paiement de loyer",
  paiement_salaire: "Paiement des salaires",
  charge_diverse: "Charge d'exploitation",
  produit_divers: "Produit divers",
  emprunt_recu: "Emprunt reçu",
  remboursement_emprunt: "Remboursement d'emprunt",
  apport_capital: "Apport en capital",
  a_qualifier: "À qualifier",
};

interface Props {
  suggestion: Suggestion;
  onValider?: (id: number) => void;
  onRejeter?: (id: number) => void;
  actions?: boolean;
  enCours?: boolean;
}

export function SuggestionCard({ suggestion, onValider, onRejeter, actions, enCours }: Props) {
  const total = Number(suggestion.total_debit);
  const peutAgir = actions && (suggestion.statut === "proposee" || suggestion.statut === "ambigue");

  return (
    <article className={`suggestion statut-${suggestion.statut}`}>
      <header className="suggestion-entete">
        <div>
          <div className="suggestion-titre">
            <span className={`badge badge-${suggestion.statut}`}>
              {LIBELLES_STATUT[suggestion.statut] ?? suggestion.statut}
            </span>
            <strong>{LIBELLES_TYPE[suggestion.type_operation] ?? suggestion.type_operation}</strong>
            <span className="piece">{suggestion.reference_piece ?? `SUG-${suggestion.id}`}</span>
          </div>
          <p className="suggestion-libelle">{suggestion.libelle}</p>
          <div className="suggestion-meta">
            <span>📅 {dateFr(suggestion.date_operation)}</span>
            <span>📒 Journal {suggestion.journal_code}</span>
            {suggestion.tiers && <span>🏷️ {suggestion.tiers}</span>}
            <span>🎯 Confiance {Math.round(suggestion.score * 100)} %</span>
          </div>
        </div>
      </header>

      {suggestion.question && suggestion.statut !== "validee" && (
        <div className="question">
          <strong>Précision nécessaire :</strong> {suggestion.question}
        </div>
      )}

      {suggestion.lignes.length > 0 && (
        <table className="table-lignes">
          <caption>Tableau d'imputation — SYSCOHADA</caption>
          <thead>
            <tr>
              <th>N° compte</th>
              <th>Libellé du compte</th>
              <th className="num">Débit</th>
              <th className="num">Crédit</th>
            </tr>
          </thead>
          <tbody>
            {suggestion.lignes.map((l, idx) => (
              <tr key={idx}>
                <td className="mono">{l.compte_numero}</td>
                <td>{l.intitule}</td>
                <td className="num">{Number(l.debit) > 0 ? fcfa(l.debit) : "—"}</td>
                <td className="num">{Number(l.credit) > 0 ? fcfa(l.credit) : "—"}</td>
              </tr>
            ))}
          </tbody>
          <tfoot>
            <tr>
              <td colSpan={2}>Total</td>
              <td className="num">{fcfa(suggestion.total_debit)}</td>
              <td className="num">{fcfa(suggestion.total_credit)}</td>
            </tr>
          </tfoot>
        </table>
      )}

      <details className="justification">
        <summary>Comprendre l'écriture (méthode SYSCOHADA)</summary>
        {suggestion.explication && (
          <div className="methode">
            <p className="principe">{suggestion.explication.principe}</p>
            <ol>
              {suggestion.explication.etapes.map((etape, i) => (
                <li key={i}>{etape}</li>
              ))}
            </ol>
            <p className="regle">
              <strong>Règle débit / crédit :</strong> {suggestion.explication.regle_debit_credit}
            </p>
            {suggestion.explication.definitions.length > 0 && (
              <ul className="definitions">
                {suggestion.explication.definitions.map((d) => (
                  <li key={`${d.numero}-${d.role}`}>
                    <span className="mono">{d.numero}</span> {d.intitule} — classe {d.classe},{" "}
                    sens normal {d.sens_normal} — <strong>{d.role}</strong>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
        <p className="justification-texte">{suggestion.justification}</p>
      </details>

      <footer className="suggestion-pied">
        <span className={suggestion.equilibre ? "etat ok" : "etat ko"}>
          {suggestion.equilibre ? "Équilibrée" : "Non équilibrée / à compléter"}
        </span>
        {total > 0 && <span className="montant-total">{fcfa(total)}</span>}
        {peutAgir && (
          <div className="actions">
            <button
              className="btn btn-danger"
              disabled={enCours}
              onClick={() => onRejeter?.(suggestion.id)}
            >
              Rejeter
            </button>
            <button
              className="btn btn-primary"
              disabled={enCours || !suggestion.equilibre}
              onClick={() => onValider?.(suggestion.id)}
            >
              Valider l'écriture
            </button>
          </div>
        )}
      </footer>
    </article>
  );
}

export function fcfa(valeur: string | number): string {
  const n = typeof valeur === "string" ? Number(valeur) : valeur;
  if (!Number.isFinite(n)) return "0 FCFA";
  return `${new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 0 }).format(n)} FCFA`;
}

export function dateFr(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString("fr-FR");
}

export const TYPES_OPERATION: { value: string; label: string }[] = [
  { value: "", label: "Détection automatique (langage naturel)" },
  { value: "achat_marchandises", label: "Achat de marchandises" },
  { value: "achat_matieres", label: "Achat de matières premières" },
  { value: "achat_fournitures", label: "Achat de fournitures" },
  { value: "achat_services", label: "Achat de services" },
  { value: "achat_immobilisation", label: "Achat d'immobilisation" },
  { value: "vente_marchandises", label: "Vente de marchandises" },
  { value: "vente_services", label: "Vente de services" },
  { value: "vente_immobilisation", label: "Vente d'immobilisation" },
  { value: "reglement_fournisseur", label: "Règlement fournisseur" },
  { value: "reglement_immobilisation", label: "Règlement fournisseur d'immobilisation" },
  { value: "encaissement_client", label: "Encaissement client" },
  { value: "virement_banque_caisse", label: "Virement banque → caisse" },
  { value: "paiement_loyer", label: "Paiement de loyer" },
  { value: "paiement_salaire", label: "Paiement des salaires" },
];

export const MOYENS_PAIEMENT: { value: string; label: string }[] = [
  { value: "", label: "Non précisé / à crédit" },
  { value: "caisse", label: "Caisse" },
  { value: "banque", label: "Banque" },
  { value: "mobile", label: "Mobile money" },
  { value: "credit", label: "À crédit (fournisseur / client)" },
];

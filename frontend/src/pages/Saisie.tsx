import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { useApp } from "../context";
import { textes } from "../i18n";
import { stockageSession } from "../stockage";
import type { ImportResult } from "../types";
import { SuggestionCard } from "../components/SuggestionCard";
import { Logo } from "../components/Logo";

const EXTENSIONS = ".jpg,.jpeg,.png,.webp,.bmp,.tif,.tiff,.pdf,.docx,.xlsx,.txt,.csv,.md";

type Action = {
  label: string;
  to?: string;
  question?: string;
  telecharger?: "excel" | "word" | "pdf";
};

type Message = {
  id: number;
  role: "user" | "agent";
  texte: string;
  heure?: string;
  resultat?: ImportResult;
  actions?: Action[];
  erreur?: boolean;
};

function estUnExercice(texte: string) {
  const date = /\b\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}\b/.test(texte);
  const montant =
    /\b\d[\d\s.,]{2,}\s*(fcfa|f\s*cfa|francs?)\b/i.test(texte) || /\b\d{5,}\b/.test(texte);
  const vocabulaire =
    /(achat|ach[eè]t|acquisition|approvision|vente|vend|cession|c[eé]d|r[eè]glement|r[eè]gl[eé]|paiement|encaiss|recouvr|fournisseur|client|immobilisation|mat[eé]riel|caisse|banque|salaire|paie|loyer|emprunt|apport|capital|facture|remise|escompte|ristourne|rabais|honoraire|dotation|amortissement|provision|charge|produit|imp[oô]t|taxe|tva|assurance|publicit[eé]|entretien|transport|carburant|t[eé]l[eé]phone|internet)/i.test(
      texte,
    );
  return (date && (montant || vocabulaire)) || (montant && vocabulaire);
}

function maintenant() {
  return new Date().toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });
}

export function Saisie() {
  const { dossier, exercice, langue } = useApp();
  const navigate = useNavigate();
  const t = textes[langue];
  const [messages, setMessages] = useState<Message[]>(() => {
    const sauvegarde = stockageSession.lire("mrconta-chat");
    if (sauvegarde) {
      try {
        const liste = JSON.parse(sauvegarde) as Message[];
        if (Array.isArray(liste) && liste.length > 0) return liste;
      } catch {
        /* conversation illisible : on repart de l'accueil */
      }
    }
    return [{ id: 1, role: "agent", texte: textes[langue].bonjour, heure: maintenant() }];
  });
  const [saisie, setSaisie] = useState("");
  const [occupe, setOccupe] = useState(false);
  const [importEnCours, setImportEnCours] = useState(false);
  const [survol, setSurvol] = useState(false);
  const fichierRef = useRef<HTMLInputElement>(null);
  const finRef = useRef<HTMLDivElement>(null);
  const compteur = useRef(messages.reduce((max, message) => Math.max(max, message.id), 1) + 1);

  const pret = dossier != null && exercice != null;
  const occupeGlobal = occupe || importEnCours;
  const conversation = messages.length > 1;

  useEffect(() => {
    stockageSession.ecrire("mrconta-chat", JSON.stringify(messages));
  }, [messages]);

  useEffect(() => {
    if (messages.length === 1) {
      setMessages([{ id: 1, role: "agent", texte: t.bonjour, heure: maintenant() }]);
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [langue]);

  useEffect(() => {
    if (messages.length > 1) {
      requestAnimationFrame(() => {
        finRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
      });
    }
  }, [messages, occupe]);

  function ajouter(message: Omit<Message, "id">) {
    const id = compteur.current++;
    setMessages((liste) => [...liste, { heure: maintenant(), ...message, id }]);
    return id;
  }

  function actionsImport(): Action[] {
    return langue === "fr"
      ? [
          {
            label: "Comment avez-vous fait ?",
            question: "Comment tu as fait cet exercice ? Explique-moi ta démarche.",
          },
          { label: "Tableau d'imputation Excel", telecharger: "excel" },
          { label: "Tableau d'imputation Word", telecharger: "word" },
          { label: "Tableau d'imputation PDF", telecharger: "pdf" },
          { label: "Vérifier la TVA", question: "Comment déclarer la TVA de cet exercice ?" },
          { label: "Amortissements", question: "Comment calculer les amortissements de cet exercice ?" },
          { label: "Voir le bilan", to: "/bilan" },
          { label: "Ouvrir le journal", to: "/journal" },
          { label: "Rapprochement bancaire", to: "/rapprochement" },
        ]
      : [
          {
            label: "How did you do it?",
            question: "How did you process this exercise? Explain your method.",
          },
          { label: "Posting table Excel", telecharger: "excel" },
          { label: "Posting table Word", telecharger: "word" },
          { label: "Posting table PDF", telecharger: "pdf" },
          { label: "View the balance sheet", to: "/bilan" },
          { label: "Open the journal", to: "/journal" },
          { label: "Bank reconciliation", to: "/rapprochement" },
        ];
  }

  function traiterImport(res: ImportResult, source: string) {
    const restantes = res.suggestions.length - res.ecritures_creees;
    const texte =
      langue === "fr"
        ? `J'ai lu ${source} : ${res.operations_detectees} opération(s) détectée(s) et ` +
          `${res.ecritures_creees} écriture(s) enregistrée(s) au journal.` +
          (restantes > 0
            ? ` ${restantes} opération(s) demandent encore une précision.`
            : " Tout est imputé et équilibré selon le SYSCOHADA.") +
          " Le tableau d'imputation ci-dessous est exportable en Excel, Word et PDF. " +
          "Je peux maintenant poursuivre avec le rapprochement bancaire, le contrôle de la TVA, " +
          "les amortissements, le bilan ou les états financiers."
        : `I read ${source}: ${res.operations_detectees} operation(s) detected and ` +
          `${res.ecritures_creees} entry(ies) recorded in the journal.` +
          (restantes > 0
            ? ` ${restantes} operation(s) still need a clarification.`
            : " Everything is posted and balanced under SYSCOHADA.") +
          " The posting table below can be exported to Excel, Word and PDF. " +
          "I can now continue with bank reconciliation, VAT control, depreciation, " +
          "the balance sheet or the financial statements.";
    ajouter({ role: "agent", texte, resultat: res, actions: actionsImport() });
  }

  async function envoyer(texteForce?: string) {
    const texte = (texteForce ?? saisie).trim();
    if (!texte || occupeGlobal || !pret) return;
    setSaisie("");
    const historique = [
      ...messages.slice(-12).map((m) => ({
        role: m.role === "user" ? "user" : "assistant",
        texte: m.texte,
      })),
      { role: "user", texte },
    ];
    ajouter({ role: "user", texte });
    setOccupe(true);

    try {
      if (estUnExercice(texte)) {
        const res = await api.importerTexte(
          dossier!.id,
          exercice!.id,
          texte,
          langue === "fr" ? "Votre exercice" : "Your exercise",
        );
        traiterImport(res, langue === "fr" ? "votre exercice" : "your exercise");
      } else {
        const rep = await api.assistant(texte, dossier!.id, exercice!.id, historique);
        const actions: Action[] = (rep.suggestions ?? []).map((suggestion) => ({
          label: suggestion,
          question: suggestion,
        }));
        let action: Action | undefined;
        if (rep.intention === "bilan")
          action =
            langue === "fr"
              ? { label: "Voir le bilan", to: "/bilan" }
              : { label: "View the balance sheet", to: "/bilan" };
        if (rep.intention === "rapprochement")
          action =
            langue === "fr"
              ? { label: "Ouvrir le rapprochement", to: "/rapprochement" }
              : { label: "Open reconciliation", to: "/rapprochement" };
        if (rep.intention === "journal")
          action =
            langue === "fr"
              ? { label: "Ouvrir le journal", to: "/journal" }
              : { label: "Open the journal", to: "/journal" };
        if (rep.intention === "plan")
          action =
            langue === "fr"
              ? { label: "Consulter le plan comptable", to: "/plan" }
              : { label: "Browse the chart of accounts", to: "/plan" };
        if (action && !actions.some((a) => a.label === action!.label)) actions.push(action);
        ajouter({ role: "agent", texte: rep.reponse, actions });
      }
    } catch (err) {
      const message = err instanceof Error ? err.message : t.erreurDemande;
      ajouter({
        role: "agent",
        erreur: true,
        texte: `${message} ${t.erreurExercice}`,
      });
    } finally {
      setOccupe(false);
    }
  }

  async function importer(fichier: File) {
    if (!pret || occupeGlobal) return;
    ajouter({
      role: "user",
      texte:
        langue === "fr"
          ? `J'ai importé le fichier « ${fichier.name} ».`
          : `I imported the file “${fichier.name}”.`,
    });
    setImportEnCours(true);
    try {
      const res = await api.importerFichier(fichier, dossier!.id, exercice!.id);
      traiterImport(res, `« ${res.nom_fichier} »`);
    } catch (err) {
      ajouter({
        role: "agent",
        erreur: true,
        texte: err instanceof Error ? err.message : t.erreurFichier,
      });
    } finally {
      setImportEnCours(false);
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

  function surTouche(e: React.KeyboardEvent<HTMLTextAreaElement>) {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      void envoyer();
    }
  }

  function nouvelleConversation() {
    setSaisie("");
    compteur.current = 2;
    setMessages([{ id: 1, role: "agent", texte: t.nouvelleConversation, heure: maintenant() }]);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  return (
    <div className={conversation ? "accueil accueil-conversation" : "accueil"}>
      {!conversation && (
        <section className="accueil-hero">
          <span className="sur-titre">{langue === "fr" ? "VOTRE COMPTABLE AUGMENTÉ" : "YOUR AUGMENTED ACCOUNTANT"}</span>
          <h1>{t.titre}</h1>
          <p className="accueil-accroche">{t.accroche}</p>
          <div className="accueil-atouts">
            {t.points.map((point) => {
              const [icone, ...reste] = point.split(" ");
              return (
                <div className="accueil-atout" key={point}>
                  <span className="accueil-atout-icone" aria-hidden="true">
                    {icone}
                  </span>
                  <span className="accueil-atout-texte">{reste.join(" ")}</span>
                </div>
              );
            })}
          </div>
          <div className="accueil-garanties">
            {t.garanties.map((garantie) => (
              <span key={garantie}>{garantie}</span>
            ))}
          </div>
        </section>
      )}

      {!pret && <div className="alerte">Aucun dossier ou exercice disponible.</div>}

      {pret && (
        <div className="contexte-exercice">
          <span className="contexte-pastille">Dossier</span>
          <strong>{dossier?.raison_sociale}</strong>
          <span className="contexte-sep" aria-hidden="true" />
          <span className="contexte-pastille">Exercice</span>
          <strong>{exercice?.libelle}</strong>
          <button type="button" className="contexte-changer" onClick={() => navigate("/historique")}>
            Changer
          </button>
        </div>
      )}

      <form
        className={survol ? "compose survol" : "compose"}
        onSubmit={(e) => {
          e.preventDefault();
          void envoyer();
        }}
        onDragOver={(e) => {
          e.preventDefault();
          setSurvol(true);
        }}
        onDragLeave={() => setSurvol(false)}
        onDrop={surDepot}
      >
        <div className="compose-entete">
          <span>{langue === "fr" ? "Parlez à MR CONTA comme à un comptable" : "Talk to MR CONTA like an accountant"}</span>
          <span className="compose-raccourci">
            {langue === "fr" ? "Entrée pour envoyer · Maj+Entrée pour une nouvelle ligne" : "Enter to send · Shift+Enter for a new line"}
          </span>
        </div>
        <textarea
          rows={2}
          value={saisie}
          onChange={(e) => setSaisie(e.target.value)}
          onKeyDown={surTouche}
          placeholder={t.placeholder}
          aria-label={t.placeholder}
          disabled={!pret}
        />
        <div className="compose-barre">
          <input ref={fichierRef} type="file" accept={EXTENSIONS} onChange={surFichier} hidden />
          <button
            className="compose-fichier"
            type="button"
            title={t.importer}
            disabled={importEnCours || !pret}
            onClick={() => fichierRef.current?.click()}
          >
            <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path
                d="M21.44 11.05 12.25 20.24a6 6 0 0 1-8.49-8.49l9.19-9.19a4 4 0 0 1 5.66 5.66l-9.2 9.19a2 2 0 0 1-2.82-2.83l8.49-8.48"
                stroke="currentColor"
                strokeWidth="1.7"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
            <span>{importEnCours ? t.lecture : t.importer}</span>
          </button>
          <span className="compose-aide">PDF · Photo · Word · Excel · TXT · CSV</span>
          <button
            className="compose-envoyer"
            type="submit"
            aria-label={t.envoyer}
            title={t.envoyer}
            disabled={occupeGlobal || !pret || !saisie.trim()}
          >
            <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path d="M12 19V5M5.5 11.5 12 5l6.5 6.5" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </button>
        </div>
        {survol && (
          <div className="compose-voile">
            <strong>{t.depot}</strong>
            <span>PDF · JPG · PNG · DOCX · XLSX · TXT · CSV</span>
          </div>
        )}
      </form>

      {!conversation && (
        <div className="accueil-suggestions">
          {t.suggestions.map((s) => (
            <button
              key={s}
              type="button"
              className="accueil-puce"
              onClick={() => void envoyer(s)}
              disabled={!pret || occupeGlobal}
            >
              <span>{s}</span>
              <span className="puce-fleche" aria-hidden="true">
                →
              </span>
            </button>
          ))}
          <button
            className="accueil-historique"
            type="button"
            onClick={() => navigate("/historique")}
          >
            <span aria-hidden="true">🕘</span> {t.historiqueExercices}
          </button>
        </div>
      )}

      {conversation && (
        <section className="chat-fil" aria-live="polite">
          <div className="chat-entete">
            <div className="chat-entete-id">
              <span className="chat-entete-logo">
                <Logo size={40} />
              </span>
              <div>
                <strong>MR CONTA</strong>
                <span>
                  {dossier?.raison_sociale ?? "SYSCOHADA"}
                  {exercice ? ` · ${exercice.libelle}` : ""}
                </span>
              </div>
            </div>
            <button type="button" className="chat-nouveau" onClick={nouvelleConversation}>
              <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path
                  d="M12 5v14M5 12h14"
                  stroke="currentColor"
                  strokeWidth="2.2"
                  strokeLinecap="round"
                />
              </svg>
              {t.nouvelle}
            </button>
          </div>

          {messages.map((message) =>
            message.role === "user" ? (
              <div className="chat-ligne chat-ligne-user" key={message.id}>
                <div className="chat-bloc-user">
                  <div className="chat-bulle chat-bulle-user">{message.texte}</div>
                  {message.heure && <time className="chat-heure chat-heure-user">{message.heure}</time>}
                </div>
              </div>
            ) : (
              <div className="chat-ligne chat-ligne-agent" key={message.id}>
                <span className="chat-avatar">
                  <Logo size={34} />
                </span>
                <div className="chat-contenu-agent">
                  <div className="chat-meta">
                    <strong>MR CONTA</strong>
                    {message.heure && <time>{message.heure}</time>}
                  </div>
                  <div
                    className={
                      message.erreur ? "chat-bulle chat-bulle-agent erreur" : "chat-bulle chat-bulle-agent"
                    }
                  >
                    {message.texte}
                  </div>

                  {message.resultat && message.resultat.suggestions.length > 0 && (
                    <div className="chat-resultats">
                      {message.resultat.suggestions.map((s) => (
                        <SuggestionCard key={s.id} suggestion={s} />
                      ))}
                    </div>
                  )}

                  {message.actions && message.actions.length > 0 && (
                    <div className="chat-actions">
                      {message.actions.map((action) => (
                        <button
                          key={action.to ?? action.question ?? action.label}
                          className="btn btn-ghost"
                          type="button"
                          onClick={() => {
                            if (action.telecharger) {
                              window.open(
                                api.urlExport(action.telecharger, dossier?.id, exercice?.id),
                                "_blank",
                                "noopener",
                              );
                            } else if (action.question) void envoyer(action.question);
                            else if (action.to) navigate(action.to);
                          }}
                        >
                          {action.label}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            ),
          )}

          {occupeGlobal && (
            <div className="chat-ligne chat-ligne-agent">
              <span className="chat-avatar">
                <Logo size={34} />
              </span>
              <div className="chat-attente-bloc">
                <div className="chat-meta">
                  <strong>MR CONTA</strong>
                  <span className="chat-attente-statut">en train de répondre</span>
                </div>
                <div className="chat-bulle chat-bulle-agent chat-attente">
                  {langue === "fr" ? "J'analyse votre demande…" : "Analysing your request…"}
                </div>
              </div>
            </div>
          )}

          <div ref={finRef} />
        </section>
      )}

      <p className="accueil-note">{t.note}</p>
    </div>
  );
}

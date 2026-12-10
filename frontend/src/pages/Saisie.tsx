import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../api";
import { useApp } from "../context";
import { textes } from "../i18n";
import type { ImportResult } from "../types";
import { SuggestionCard } from "../components/SuggestionCard";
import { Logo } from "../components/Logo";

const EXTENSIONS = ".jpg,.jpeg,.png,.webp,.bmp,.tif,.tiff,.pdf,.docx,.xlsx,.txt,.csv,.md";

type Action = { label: string; to?: string; question?: string };

type Message = {
  id: number;
  role: "user" | "agent";
  texte: string;
  resultat?: ImportResult;
  actions?: Action[];
  erreur?: boolean;
};

function estUnExercice(texte: string) {
  const date = /\b\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4}\b/.test(texte);
  const montant =
    /\b\d[\d\s.,]{2,}\s*(fcfa|f\s*cfa|francs?)\b/i.test(texte) || /\b\d{5,}\b/.test(texte);
  const vocabulaire =
    /(achat|vente|r[eè]glement|encaiss|fournisseur|client|immobilisation|caisse|banque|salaire|loyer|emprunt|apport|facture)/i.test(
      texte,
    );
  return (date && (montant || vocabulaire)) || (montant && vocabulaire);
}

export function Saisie() {
  const { dossier, exercice, langue } = useApp();
  const navigate = useNavigate();
  const t = textes[langue];
  const [messages, setMessages] = useState<Message[]>(() => {
    const sauvegarde = sessionStorage.getItem("mrconta-chat");
    if (sauvegarde) {
      try {
        const liste = JSON.parse(sauvegarde) as Message[];
        if (Array.isArray(liste) && liste.length > 0) return liste;
      } catch {
        /* conversation illisible : on repart de l'accueil */
      }
    }
    return [{ id: 1, role: "agent", texte: textes[langue].bonjour }];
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
    sessionStorage.setItem("mrconta-chat", JSON.stringify(messages));
  }, [messages]);

  useEffect(() => {
    if (messages.length === 1) {
      setMessages([{ id: 1, role: "agent", texte: t.bonjour }]);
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
    setMessages((liste) => [...liste, { ...message, id }]);
    return id;
  }

  function actionsImport(): Action[] {
    return langue === "fr"
      ? [
          {
            label: "Comment avez-vous fait ?",
            question: "Comment tu as fait cet exercice ? Explique-moi ta démarche.",
          },
          { label: "Voir le bilan", to: "/bilan" },
          { label: "Ouvrir le journal", to: "/journal" },
          { label: "Rapprochement bancaire", to: "/rapprochement" },
        ]
      : [
          {
            label: "How did you do it?",
            question: "How did you process this exercise? Explain your method.",
          },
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
            : " Tout est imputé selon le SYSCOHADA.") +
          " Les écrans Bilan, Journal et Rapprochement afficheront uniquement cet exercice."
        : `I read ${source}: ${res.operations_detectees} operation(s) detected and ` +
          `${res.ecritures_creees} entry(ies) recorded in the journal.` +
          (restantes > 0
            ? ` ${restantes} operation(s) still need a clarification.`
            : " Everything is posted under SYSCOHADA.") +
          " The Balance sheet, Journal and Reconciliation screens will show this exercise only.";
    ajouter({ role: "agent", texte, resultat: res, actions: actionsImport() });
  }

  async function envoyer(texteForce?: string) {
    const texte = (texteForce ?? saisie).trim();
    if (!texte || occupeGlobal || !pret) return;
    setSaisie("");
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
        const rep = await api.assistant(texte, dossier!.id, exercice!.id);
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
        ajouter({ role: "agent", texte: rep.reponse, actions: action ? [action] : [] });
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
    setMessages([{ id: 1, role: "agent", texte: t.nouvelleConversation }]);
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  return (
    <div className={conversation ? "accueil accueil-conversation" : "accueil"}>
      {!conversation && (
        <section className="accueil-hero">
          <div className="hero-particules" aria-hidden="true">
            <span className="particule p1">📄</span>
            <span className="particule p2">✨</span>
            <span className="particule p3">📊</span>
            <span className="particule p4">🏦</span>
          </div>
          <span className="sur-titre">{langue === "fr" ? "✨ VOTRE COMPTABLE AUGMENTÉ" : "✨ YOUR AUGMENTED ACCOUNTANT"}</span>
          <h1>{t.titre}</h1>
          <p className="accueil-accroche">{t.accroche}</p>
          <div className="accueil-points">
            {t.points.map((point) => (
              <span className="accueil-point" key={point}>
                {point}
              </span>
            ))}
          </div>
          <div className="accueil-garanties">
            {t.garanties.map((garantie) => (
              <span key={garantie}>{garantie}</span>
            ))}
          </div>
        </section>
      )}

      {!pret && <div className="alerte">Aucun dossier ou exercice disponible.</div>}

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
              {s}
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
          {messages.map((message) =>
            message.role === "user" ? (
              <div className="chat-ligne chat-ligne-user" key={message.id}>
                <div className="chat-bulle chat-bulle-user">{message.texte}</div>
              </div>
            ) : (
              <div className="chat-ligne chat-ligne-agent" key={message.id}>
                <span className="chat-avatar">
                  <Logo size={34} />
                </span>
                <div className="chat-contenu-agent">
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
                            if (action.question) void envoyer(action.question);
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
              <div className="chat-bulle chat-bulle-agent chat-ecrit">
                <span />
                <span />
                <span />
              </div>
            </div>
          )}

          <div ref={finRef} />
        </section>
      )}

      <p className="accueil-note">{t.note}</p>

      {conversation && (
        <button className="btn btn-ghost accueil-nouvelle" type="button" onClick={nouvelleConversation}>
          {t.nouvelle}
        </button>
      )}
    </div>
  );
}

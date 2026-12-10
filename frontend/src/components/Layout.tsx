import { useEffect, useState } from "react";
import { Link, Outlet, useLocation, useNavigate } from "react-router-dom";
import { useApp } from "../context";
import { dateFr } from "../format";
import { textes } from "../i18n";
import { Logo } from "./Logo";

const PAGES_DONNEES = ["/bilan", "/journal", "/rapprochement", "/dossier"];

export function Layout() {
  const { erreur, exercice, langue, changerLangue } = useApp();
  const [flottant, setFlottant] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();
  const t = textes[langue];
  const accueil = location.pathname === "/";

  useEffect(() => {
    function surDefilement() {
      setFlottant(window.scrollY > 16);
    }
    surDefilement();
    window.addEventListener("scroll", surDefilement, { passive: true });
    return () => window.removeEventListener("scroll", surDefilement);
  }, []);

  useEffect(() => {
    const selecteur = [
      ".barre-retour",
      ".accueil-hero",
      ".accueil-garanties",
      ".accueil-suggestions",
      ".compose",
      ".page-entete",
      ".carte",
      ".tuile",
      ".chat-ligne",
      ".pied-marque",
      ".pied-colonne",
      ".pied-bas",
    ].join(",");

    const observateur = new IntersectionObserver(
      (entrees) => {
        for (const entree of entrees) {
          if (entree.isIntersecting) {
            entree.target.classList.add("visible");
            observateur.unobserve(entree.target);
          }
        }
      },
      { threshold: 0.08, rootMargin: "0px 0px -6% 0px" },
    );

    let frame = 0;
    function balayer() {
      document.querySelectorAll(selecteur).forEach((element) => {
        if (!element.classList.contains("reveler")) {
          element.classList.add("reveler");
          observateur.observe(element);
        }
      });
    }

    balayer();
    const mutations = new MutationObserver(() => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(balayer);
    });
    const zone = document.querySelector(".content") ?? document.body;
    mutations.observe(zone, { childList: true, subtree: true });

    return () => {
      cancelAnimationFrame(frame);
      mutations.disconnect();
      observateur.disconnect();
    };
  }, [location.pathname]);

  function revenir() {
    if (location.key !== "default") {
      navigate(-1);
    } else {
      navigate("/");
    }
  }

  return (
    <div className="app-shell">
      <header className={flottant ? "topbar topbar-flottant" : "topbar"}>
        <Link to="/" className="brand" aria-label="Mr CONTA — accueil">
          <span className="brand-logo">
            <Logo size={40} />
          </span>
          <span className="brand-texte">
            <strong>Mr CONTA</strong>
            <small>{t.marqueSousTitre}</small>
          </span>
        </Link>

        <div className="entete-droite">
          <Link to="/historique" className="lien-historique">
            <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path
                d="M3 12a9 9 0 1 0 3-6.7M3 4v5h5"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              <path
                d="M12 7.5V12l3 1.8"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
            <span>{t.historique}</span>
          </Link>

          <div className="langue" role="group" aria-label="Langue / Language">
          <button
            type="button"
            className={langue === "en" ? "actif" : ""}
            aria-pressed={langue === "en"}
            onClick={() => changerLangue("en")}
          >
            ANG
          </button>
          <button
            type="button"
            className={langue === "fr" ? "actif" : ""}
            aria-pressed={langue === "fr"}
            onClick={() => changerLangue("fr")}
          >
            FRANÇAIS
          </button>
          </div>
        </div>
      </header>

      <main className="content">
        {erreur && <div className="alerte">{erreur}</div>}

        {!accueil && (
          <div className="barre-retour">
            <button type="button" className="btn-retour" onClick={revenir}>
              <svg viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path
                  d="M19 12H5m6-7-7 7 7 7"
                  stroke="currentColor"
                  strokeWidth="2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
              <span>{t.retour}</span>
            </button>

            {exercice && PAGES_DONNEES.includes(location.pathname) && (
              <span className="exercice-contexte">
                <span aria-hidden="true">📅</span>
                <span>{t.exerciceTraite}</span>
                <strong>
                  {dateFr(exercice.date_debut)} → {dateFr(exercice.date_fin)}
                </strong>
              </span>
            )}
          </div>
        )}

        <Outlet />
      </main>

      <footer className="site-pied">
        <div className="pied-grille">
          <div className="pied-marque">
            <div className="pied-marque-titre">
              <span className="pied-logo">
                <Logo size={44} />
              </span>
              <div>
                <strong>Mr CONTA</strong>
                <span className="pied-badge">SYSCOHADA révisé 2018</span>
              </div>
            </div>
            <p>{t.piedMarque}</p>
            <span className="pied-signature">
              <span className="pied-point" aria-hidden="true" />
              {t.piedSignature}
            </span>
          </div>

          <div className="pied-colonne">
            <h4>
              <span aria-hidden="true">✨</span> {t.piedTitre1}
            </h4>
            {t.pied1.map((item) => (
              <span key={item}>{item}</span>
            ))}
          </div>

          <div className="pied-colonne">
            <h4>
              <span aria-hidden="true">📚</span> {t.piedTitre2}
            </h4>
            {t.pied2.map((item) => (
              <span key={item}>{item}</span>
            ))}
          </div>

          <div className="pied-colonne">
            <h4>
              <span aria-hidden="true">🛡️</span> {t.piedTitre3}
            </h4>
            {t.pied3.map((item) => (
              <span key={item}>{item}</span>
            ))}
          </div>
        </div>

        <div className="pied-bas">
          <span>{t.piedDroits}</span>
          <span className="pied-statut">{t.piedStatut}</span>
          <span>{t.piedBas}</span>
        </div>
      </footer>
    </div>
  );
}

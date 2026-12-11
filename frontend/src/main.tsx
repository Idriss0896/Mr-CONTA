import React from "react";
import ReactDOM from "react-dom/client";
import App from "./App";
import { ErrorBoundary } from "./components/ErrorBoundary";
import "./styles.css";

// Si un ancien fichier JavaScript n'existe plus (cache d'un navigateur
// intégré), on recharge une seule fois la page pour récupérer la version
// courante au lieu de rester bloqué.
window.addEventListener("vite:preloadError", () => {
  const url = new URL(window.location.href);
  if (!url.searchParams.has("recharge")) {
    url.searchParams.set("recharge", "1");
    window.location.replace(url.toString());
  }
});

ReactDOM.createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <ErrorBoundary>
      <App />
    </ErrorBoundary>
  </React.StrictMode>,
);

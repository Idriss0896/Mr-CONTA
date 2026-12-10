import { HashRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppProvider } from "./AppProvider";
import { Layout } from "./components/Layout";
import { Bilan } from "./pages/Bilan";
import { Dossier } from "./pages/Dossier";
import { Historique } from "./pages/Historique";
import { Journal } from "./pages/Journal";
import { Plan } from "./pages/Plan";
import { RapprochementPage } from "./pages/Rapprochement";
import { Saisie } from "./pages/Saisie";

export default function App() {
  return (
    <AppProvider>
      <HashRouter>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<Saisie />} />
            <Route path="rapprochement" element={<RapprochementPage />} />
            <Route path="journal" element={<Journal />} />
            <Route path="plan" element={<Plan />} />
            <Route path="bilan" element={<Bilan />} />
            <Route path="historique" element={<Historique />} />
            <Route path="dossier" element={<Dossier />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </HashRouter>
    </AppProvider>
  );
}

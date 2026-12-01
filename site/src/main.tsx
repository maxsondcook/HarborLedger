import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { HashRouter, Navigate, NavLink, Route, Routes } from "react-router-dom";
import "./styles.css";
import Home from "./pages/Home";
import Vessels from "./pages/Vessels";
import VesselPage from "./pages/VesselPage";
import Yards from "./pages/Yards";
import YardPage from "./pages/YardPage";
import Placeholder from "./pages/Placeholder";
import Ledger from "./pages/Ledger";
import Encounters, { EncounterPage } from "./pages/Encounters";
import DataEngineering from "./pages/DataEngineering";

function App() {
  const link = ({ isActive }: { isActive: boolean }) => (isActive ? "active" : "");
  return (
    <>
      <header className="top">
        <div className="bar">
          <NavLink to="/" className="brand">HarborLedger</NavLink>
          <nav>
            <NavLink to="/" end className={link}>Overview</NavLink>
            <NavLink to="/data" className={link}>Data engineering</NavLink>
            <NavLink to="/ledger" className={link}>Repair cost ledger</NavLink>
            <span className="muted small" aria-hidden="true">|</span>
            <NavLink to="/vessels" className={link}>Ships</NavLink>
            <NavLink to="/yards" className={link}>Shipyards</NavLink>
            <NavLink to="/encounters" className={link}>Close passes</NavLink>
          </nav>
        </div>
      </header>
      <main className="shell">
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/vessels" element={<Vessels />} />
          <Route path="/vessels/:slug" element={<VesselPage />} />
          <Route path="/yards" element={<Yards />} />
          <Route path="/yards/:slug" element={<YardPage />} />
          <Route path="/ledger" element={<Ledger />} />
          <Route path="/activity" element={<Navigate to="/" replace />} />
          <Route path="/encounters" element={<Encounters />} />
          <Route path="/encounters/:id" element={<EncounterPage />} />
          <Route path="/ocean" element={<Navigate to="/" replace />} />
          <Route path="/data" element={<DataEngineering />} />
          <Route path="/methods" element={<Navigate to="/data" replace />} />
          <Route path="*" element={<Placeholder title="Not found" />} />
        </Routes>
        <footer className="foot">
          Built from public data: USAspending, NOAA/BOEM MarineCadastre AIS, USCG PSIX and Merchant Vessels of
          the U.S., Wikipedia ship lists and articles (CC BY-SA), and the Natural Earth coastline (public domain). Every match shows how sure it is
          and the rule that made it. Navy ship movements, current schedules and personal names are not published. Not affiliated with any agency.
        </footer>
      </main>
    </>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <HashRouter>
      <App />
    </HashRouter>
  </StrictMode>,
);

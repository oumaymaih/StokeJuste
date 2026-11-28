import VentesPage from "../features/gestion-ventes/VentesPage";
import StocksPage from "../features/gestion-stock/StocksPage";

import { Route, Routes } from "react-router-dom";
import ProduitsPage from "../features/gestion-produits/ProduitsPage";
import Sidebar from "./components/Sidebar";

/* ── Pages placeholder (à développer) ── */

function PlaceholderPage({ titre, description }: { titre: string; description: string }) {
  return (
    <div className="sj-layout">
      <Sidebar />
      <main className="sj-main">
        <div style={{ maxWidth: 600, margin: "60px auto", textAlign: "center" }}>
          <div style={{
            width: 72, height: 72, borderRadius: 20,
            background: "linear-gradient(135deg,#FFF7ED,#FFEDD5)",
            display: "flex", alignItems: "center", justifyContent: "center",
            margin: "0 auto 24px", fontSize: 32
          }}>🚧</div>
          <h1 style={{ fontSize: 24, fontWeight: 800, color: "#1F2937", marginBottom: 10 }}>
            {titre}
          </h1>
          <p style={{ fontSize: 15, color: "#64748B", lineHeight: 1.6 }}>
            {description}
          </p>
        </div>
      </main>
    </div>
  );
}

function HomePage() {
  return (
    <div className="sj-layout">
      <Sidebar />
      <main className="sj-main">
        <div style={{ maxWidth: 600, margin: "60px auto", textAlign: "center" }}>
          <div style={{
            width: 72, height: 72, borderRadius: 20,
            background: "linear-gradient(135deg,#F97316,#EA580C)",
            display: "flex", alignItems: "center", justifyContent: "center",
            margin: "0 auto 24px", fontSize: 32, color: "white",
            boxShadow: "0 6px 20px rgba(249,115,22,0.35)"
          }}>🏪</div>
          <h1 style={{ fontSize: 28, fontWeight: 800, color: "#1F2937", marginBottom: 10 }}>
            Bienvenue sur StockJuste
          </h1>
          <p style={{ fontSize: 15, color: "#64748B", lineHeight: 1.6 }}>
            Votre espace de gestion de commerce. Utilisez le menu de gauche pour naviguer entre les modules.
          </p>
        </div>
      </main>
    </div>
  );
}

export default function AppRoutes() {
  return (
    <Routes>
      <Route path="/" element={<HomePage />} />
      <Route path="/produits" element={<ProduitsPage />} />
      <Route path="/stocks" element={<StocksPage />} />
      <Route path="/ventes" element={<VentesPage />} />
      <Route
        path="/prediction"
        element={
          <PlaceholderPage
            titre="Prévisions"
            description="Ce module est en cours de développement. Il offrira des prévisions intelligentes basées sur vos données de ventes."
          />
        }
      />
      <Route
        path="/alertes"
        element={
          <PlaceholderPage
            titre="Gestion des alertes"
            description="Ce module est en cours de développement par l'équipe."
          />
        }
      />
      <Route
        path="/rapports"
        element={
          <PlaceholderPage
            titre="Rapports"
            description="Ce module est en cours de développement. Il vous permettra de générer des rapports détaillés sur votre activité."
          />
        }
      />
    </Routes>
  );
}

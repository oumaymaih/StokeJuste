import { Route, Routes } from "react-router-dom";

// ==================== AUTHENTIFICATION ====================
import LandingPage from "../features/landing/LandingPage";
import LoginPage from "../features/auth/LoginPage";
import SignupPage from "../features/auth/SignupPage";
import ForgotPasswordPage from "../features/auth/ForgotPasswordPage";
import ResetPasswordPage from "../features/auth/ResetPasswordPage";
import ProtectedRoute from "../features/auth/ProtectedRoute";
import { LangProvider } from "../features/auth/i18n";

// ==================== DASHBOARD ====================
import DashboardPage from "../features/dashboard/DashboardPage";

// ==================== GESTION DES ALERTES ====================
import AlertsPage from "../features/gestion-alertes/AlertsPage";

// ==================== PARAMÈTRES ====================
import SettingsPage from "../features/parametres/SettingsPage";

// ==================== GESTION DES PRODUITS ====================
import ProduitsPage from "../features/gestion-produits/ProduitsPage";

// ==================== GESTION DU STOCK ====================
import StocksPage from "../features/gestion-stock/StocksPage";

// ==================== GESTION DES VENTES ====================
import VentesPage from "../features/gestion-ventes/VentesPage";

// ==================== COMPONENTS ====================
import Sidebar from "./components/Sidebar";

// ======================================================
// PAGE PLACEHOLDER (Modules en cours de développement)
// ======================================================

function PlaceholderPage({
  titre,
  description,
}: {
  titre: string;
  description: string;
}) {
  return (
    <div className="sj-layout">
      <Sidebar />

      <main className="sj-main">
        <div
          style={{
            maxWidth: 600,
            margin: "60px auto",
            textAlign: "center",
          }}
        >
          <div
            style={{
              width: 72,
              height: 72,
              borderRadius: 20,
              background: "linear-gradient(135deg,#FFF7ED,#FFEDD5)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              margin: "0 auto 24px",
              fontSize: 32,
            }}
          >
            🚧
          </div>

          <h1
            style={{
              fontSize: 24,
              fontWeight: 800,
              color: "#1F2937",
              marginBottom: 10,
            }}
          >
            {titre}
          </h1>

          <p
            style={{
              fontSize: 15,
              color: "#64748B",
              lineHeight: 1.6,
            }}
          >
            {description}
          </p>
        </div>
      </main>
    </div>
  );
}

// ======================================================
// PAGE D'ACCUEIL DE L'APPLICATION
// ======================================================

function HomePage() {
  return (
    <div className="sj-layout">
      <Sidebar />

      <main className="sj-main">
        <div
          style={{
            maxWidth: 600,
            margin: "60px auto",
            textAlign: "center",
          }}
        >
          <div
            style={{
              width: 72,
              height: 72,
              borderRadius: 20,
              background: "linear-gradient(135deg,#F97316,#EA580C)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              margin: "0 auto 24px",
              fontSize: 32,
              color: "white",
              boxShadow: "0 6px 20px rgba(249,115,22,0.35)",
            }}
          >
            🏪
          </div>

          <h1
            style={{
              fontSize: 28,
              fontWeight: 800,
              color: "#1F2937",
              marginBottom: 10,
            }}
          >
            Bienvenue sur StockJuste
          </h1>

          <p
            style={{
              fontSize: 15,
              color: "#64748B",
              lineHeight: 1.6,
            }}
          >
            Votre espace de gestion de commerce. Utilisez le menu de gauche
            pour naviguer entre les modules.
          </p>
        </div>
      </main>
    </div>
  );
}

// ======================================================
// ROUTES DE L'APPLICATION
// ======================================================

export default function AppRoutes() {
  return (
    <LangProvider>
      <Routes>
        {/* ==================== PAGES PUBLIQUES ==================== */}

        <Route path="/" element={<LandingPage />} />

        <Route path="/connexion" element={<LoginPage />} />

        <Route path="/inscription" element={<SignupPage />} />

        <Route
          path="/mot-de-passe-oublie"
          element={<ForgotPasswordPage />}
        />

        <Route
          path="/reinitialiser-mot-de-passe"
          element={<ResetPasswordPage />}
        />

        {/* ==================== PAGES PROTÉGÉES ==================== */}

        <Route
          path="/accueil"
          element={
            <ProtectedRoute>
              <HomePage />
            </ProtectedRoute>
          }
        />

        <Route
          path="/tableau-de-bord"
          element={
            <ProtectedRoute>
              <DashboardPage />
            </ProtectedRoute>
          }
        />

        {/* ==================== PRODUITS ==================== */}

        <Route
          path="/produits"
          element={
            <ProtectedRoute>
              <ProduitsPage />
            </ProtectedRoute>
          }
        />

        {/* ==================== STOCK ==================== */}

        <Route
          path="/stocks"
          element={
            <ProtectedRoute>
              <StocksPage />
            </ProtectedRoute>
          }
        />

        {/* ==================== VENTES ==================== */}

        <Route
          path="/ventes"
          element={
            <ProtectedRoute>
              <VentesPage />
            </ProtectedRoute>
          }
        />

        {/* ==================== ALERTES ==================== */}

        <Route
          path="/alertes"
          element={
            <ProtectedRoute>
              <AlertsPage />
            </ProtectedRoute>
          }
        />

        {/* ==================== PARAMÈTRES ==================== */}

        <Route
          path="/parametres"
          element={
            <ProtectedRoute>
              <SettingsPage />
            </ProtectedRoute>
          }
        />

        {/* ==================== PRÉVISIONS ==================== */}

        <Route
          path="/prediction"
          element={
            <ProtectedRoute>
              <PlaceholderPage
                titre="Prévisions"
                description="Ce module est en cours de développement. Il offrira des prévisions intelligentes basées sur vos données de ventes."
              />
            </ProtectedRoute>
          }
        />

        {/* ==================== RAPPORTS ==================== */}

        <Route
          path="/rapports"
          element={
            <ProtectedRoute>
              <PlaceholderPage
                titre="Rapports"
                description="Ce module est en cours de développement. Il vous permettra de générer des rapports détaillés sur votre activité."
              />
            </ProtectedRoute>
          }
        />
      </Routes>
    </LangProvider>
  );
}
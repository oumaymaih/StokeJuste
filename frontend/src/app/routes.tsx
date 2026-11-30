import { Route, Routes } from "react-router-dom";
import LandingPage from "../features/landing/LandingPage";
import LoginPage from "../features/auth/LoginPage";
import SignupPage from "../features/auth/SignupPage";
import ForgotPasswordPage from "../features/auth/ForgotPasswordPage";
import ResetPasswordPage from "../features/auth/ResetPasswordPage";
import ProtectedRoute from "../features/auth/ProtectedRoute";
import { LangProvider } from "../features/auth/i18n";
import DashboardPage from "../features/dashboard/DashboardPage";
import AlertsPage from "../features/gestion-alertes/AlertsPage";
import SettingsPage from "../features/parametres/SettingsPage";

function ProductsPage() {
  return <h1>Gestion des produits — à développer</h1>;
}

export default function AppRoutes() {
  return (
    <LangProvider>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/connexion" element={<LoginPage />} />
        <Route path="/inscription" element={<SignupPage />} />
        <Route path="/mot-de-passe-oublie" element={<ForgotPasswordPage />} />
        <Route path="/reinitialiser-mot-de-passe" element={<ResetPasswordPage />} />
        <Route
          path="/tableau-de-bord"
          element={<ProtectedRoute><DashboardPage /></ProtectedRoute>}
        />
        <Route
          path="/alertes"
          element={<ProtectedRoute><AlertsPage /></ProtectedRoute>}
        />
        <Route
          path="/parametres"
          element={<ProtectedRoute><SettingsPage /></ProtectedRoute>}
        />
        <Route path="/produits" element={<ProductsPage />} />
      </Routes>
    </LangProvider>
  );
}
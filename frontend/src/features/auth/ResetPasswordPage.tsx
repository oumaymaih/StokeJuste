import { useState, type FormEvent } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { resetPassword } from "./authService";
import { useLang } from "./i18n";
import LangSwitch from "./LangSwitch";
import panneauFr from "../../assets/panneau-gauche.png";
import panneauAr from "../../assets/panneau-gauche-ar.png";
import "./auth.css";
import BackHome from "./BackHome";

export default function ResetPasswordPage() {
  const { lang, t, tErr } = useLang();
  const [params] = useSearchParams();
  const token = params.get("token") ?? "";
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState(token ? "" : t("errToken"));
  const [loading, setLoading] = useState(false);
  const [done, setDone] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    if (password.length < 8) return setError(t("errPassword"));
    if (password !== confirm) return setError(t("errMatch"));
    setLoading(true);
    try {
      await resetPassword(token, password);
      setDone(true);
    } catch (err) {
      setError(tErr(err instanceof Error ? err.message : t("errGeneric")));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="auth-page">
      <section className="auth-brand">
        <img className="auth-brand-img" src={lang === "ar" ? panneauAr : panneauFr} alt="StockJuste" />
    
      </section>

      <section className="auth-card">
        <BackHome />
        <LangSwitch />

        {done ? (
          <div style={{ textAlign: "center" }}>
            <div className="success-icon" style={{ width: 72, height: 72 }}>
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3"
                strokeLinecap="round" strokeLinejoin="round">
                <path d="M5 13l4 4L19 7" />
              </svg>
            </div>
            <h3>{t("resetDoneTitle")}</h3>
            <p className="auth-sub">{t("resetDoneText")}</p>
            <Link className="btn-primary back-btn" to="/connexion">{t("goLogin")}</Link>
          </div>
        ) : (
          <>
            <h3>{t("resetTitle")}</h3>
            <p className="auth-sub">{t("resetSub")}</p>
            <form onSubmit={handleSubmit} noValidate>
              <label className="field icon">
                <svg className="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <rect x="4" y="11" width="16" height="10" rx="2" /><path d="M8 11V7a4 4 0 0 1 8 0v4" />
                </svg>
                <input type={showPassword ? "text" : "password"} placeholder={t("newPassword")}
                  value={password} onChange={(e) => setPassword(e.target.value)}
                  autoComplete="new-password" />
                <button type="button" className="toggle" onClick={() => setShowPassword(!showPassword)}>
                  {showPassword ? t("hide") : t("show")}
                </button>
              </label>

              <label className="field icon">
                <svg className="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <rect x="4" y="11" width="16" height="10" rx="2" /><path d="M8 11V7a4 4 0 0 1 8 0v4" />
                </svg>
                <input type={showPassword ? "text" : "password"} placeholder={t("confirmPassword")}
                  value={confirm} onChange={(e) => setConfirm(e.target.value)}
                  autoComplete="new-password" />
              </label>

              {error && <p className="error">{error}</p>}

              <button type="submit" className="btn-primary" disabled={loading || !token}>
                {loading ? t("sending") : t("resetBtn")}
              </button>
            </form>
            <p className="bottom">
              <Link className="link" to="/connexion">{t("backToLogin")}</Link>
            </p>
          </>
        )}
      </section>
    </div>
  );
}
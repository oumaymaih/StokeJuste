import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { login } from "./authService";
import { useLang } from "./i18n";
import LangSwitch from "./LangSwitch";
import panneauFr from "../../assets/panneau-gauche.png";
import panneauAr from "../../assets/panneau-gauche-ar.png";
import "./auth.css";
import BackHome from "./BackHome";

export function LogoBox() {
  return (
    <svg viewBox="0 0 48 48" fill="none">
      <path d="M24 4 42 14v20L24 44 6 34V14z" fill="#f97316" />
      <path d="M24 4 42 14 24 24 6 14z" fill="#fb923c" />
      <path d="M24 24v20" stroke="#fff" strokeWidth="2" />
    </svg>
  );
}

export default function LoginPage() {
  const navigate = useNavigate();
  const { lang, t, tErr } = useLang();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [remember, setRemember] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    if (!email.includes("@")) return setError(t("errEmail"));
    if (password.length < 8) return setError(t("errPassword"));

    setLoading(true);
    try {
      await login(email, password, remember);
      navigate("/tableau-de-bord");
    } catch (err) {
      setError(tErr(err instanceof Error ? err.message : t("errGeneric")));
    } finally {
      setLoading(false);
    }
  };

  return (
  
  <div className="auth-page">
  
      <section className="auth-brand">
        <img
          className="auth-brand-img"
          src={lang === "ar" ? panneauAr : panneauFr}
          alt="StockJuste"
        />
      </section>

      <section className="auth-card">
        <BackHome />
        <LangSwitch />

        <div className="auth-tabs">
          <Link className="tab active" to="/connexion">{t("tabLogin")}</Link>
          <Link className="tab" to="/inscription">{t("tabSignup")}</Link>
        </div>

        <h3>{t("welcome")}</h3>
        <p className="auth-sub">{t("subtitle")}</p>

        <form onSubmit={handleSubmit} noValidate>
          <label className="field icon">
            <svg className="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <rect x="3" y="5" width="18" height="14" rx="2" /><path d="m3 7 9 6 9-6" />
            </svg>
            <input type="email" placeholder={t("email")} value={email}
              onChange={(e) => setEmail(e.target.value)} autoComplete="email" />
          </label>

          <label className="field icon">
            <svg className="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
              <rect x="4" y="11" width="16" height="10" rx="2" /><path d="M8 11V7a4 4 0 0 1 8 0v4" />
            </svg>
            <input type={showPassword ? "text" : "password"} placeholder={t("password")}
              value={password} onChange={(e) => setPassword(e.target.value)}
              autoComplete="current-password" />
            <button type="button" className="toggle" onClick={() => setShowPassword(!showPassword)}>
              {showPassword ? t("hide") : t("show")}
            </button>
          </label>

          <div className="row">
            <label className="check">
              <input type="checkbox" checked={remember}
                onChange={(e) => setRemember(e.target.checked)} />
              {t("remember")}
            </label>
            <Link to="/mot-de-passe-oublie">{t("forgot")}</Link>
          </div>

          {error && <p className="error">{error}</p>}

          <button type="submit" className="btn-primary" disabled={loading}>
            {loading ? t("submitting") : t("submit")}
          </button>
        </form>

        <p className="bottom">
          {t("noAccount")} <Link className="link" to="/inscription">{t("tabSignup")}</Link>
        </p>
      </section>
    </div>
  );
}
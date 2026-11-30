import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { forgotPassword } from "./authService";
import { useLang } from "./i18n";
import LangSwitch from "./LangSwitch";
import panneauFr from "../../assets/panneau-gauche.png";
import panneauAr from "../../assets/panneau-gauche-ar.png";
import "./auth.css";
import BackHome from "./BackHome";

export default function ForgotPasswordPage() {
  const { lang, t, tErr } = useLang();
  const [email, setEmail] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [sent, setSent] = useState(false);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setError("");
    if (!email.includes("@")) return setError(t("errEmail"));
    setLoading(true);
    try {
      await forgotPassword(email);
      setSent(true);
    } catch (err) {
      setError(tErr(err instanceof Error ? err.message : t("errGeneric")));
    } finally {
      setLoading(false);
    }
  };

  return (
     <div className="auth-page signup">
    <section className="auth-brand">
        <img className="auth-brand-img" src={lang === "ar" ? panneauAr : panneauFr} alt="StockJuste" />
      </section>

      <section className="auth-card">
        <BackHome />
        <LangSwitch />

        {sent ? (
          <div style={{ textAlign: "center" }}>
            <div className="success-icon" style={{ width: 72, height: 72 }}>
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5"
                strokeLinecap="round" strokeLinejoin="round">
                <rect x="3" y="5" width="18" height="14" rx="2" /><path d="m3 7 9 6 9-6" />
              </svg>
            </div>
            <h3>{t("sentTitle")}</h3>
            <p className="auth-sub">{t("sentText")}</p>
            <Link className="btn-primary back-btn" to="/connexion">{t("backToLogin")}</Link>
          </div>
        ) : (
          <>
            <h3>{t("forgotTitle")}</h3>
            <p className="auth-sub">{t("forgotSub")}</p>
            <form onSubmit={handleSubmit} noValidate>
              <label className="field icon">
                <svg className="ico" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  <rect x="3" y="5" width="18" height="14" rx="2" /><path d="m3 7 9 6 9-6" />
                </svg>
                <input type="email" placeholder={t("email")} value={email}
                  onChange={(e) => setEmail(e.target.value)} autoComplete="email" />
              </label>

              {error && <p className="error">{error}</p>}

              <button type="submit" className="btn-primary" disabled={loading}>
                {loading ? t("sending") : t("sendLink")}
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
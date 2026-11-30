import type { ReactElement } from "react";
import { Link } from "react-router-dom";
import { useLang } from "../auth/i18n";
import LangSwitch from "../auth/LangSwitch";
import "./landing.css";

function Logo() {
  return (
    <svg viewBox="0 0 48 48" width="34" height="34" fill="none">
      <path d="M24 4 42 14v20L24 44 6 34V14z" fill="#f97316" />
      <path d="M24 4 42 14 24 24 6 14z" fill="#fb923c" />
      <path d="M24 24v20" stroke="#fff" strokeWidth="2" />
    </svg>
  );
}

const ICONS: Record<string, ReactElement> = {
  stock: (
    <>
      <path d="M12 2.8 20 7.2v9.6l-8 4.4-8-4.4V7.2z" fill="currentColor" fillOpacity=".15" />
      <path d="M4 7.2l8 4.4 8-4.4M12 11.6v9.6" />
    </>
  ),
  bell: (
    <>
      <path d="M6 16v-5a6 6 0 0 1 12 0v5l2 2H4z" fill="currentColor" fillOpacity=".15" />
      <path d="M10 21h4" />
    </>
  ),
  trend: (
    <>
      <path d="M3 17l6-6 4 4 8-8" />
      <path d="M15 7h6v6" />
    </>
  ),
  leaf: (
    <>
      <path d="M5 19c0-8 5-14 15-14 0 10-6 15-14 15" fill="currentColor" fillOpacity=".15" />
      <path d="M5 19c3-5 6-8 10-10" />
    </>
  ),
};

function Ico({ name }: { name: string }) {
  return (
    <span className="lp-ico">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8"
        strokeLinecap="round" strokeLinejoin="round">
        {ICONS[name]}
      </svg>
    </span>
  );
}

export default function LandingPage() {
  const { t } = useLang();

  const features = [
    { icon: "stock", title: t("lpF1T"), text: t("lpF1D") },
    { icon: "bell", title: t("lpF2T"), text: t("lpF2D") },
    { icon: "trend", title: t("lpF3T"), text: t("lpF3D") },
    { icon: "leaf", title: t("lpF4T"), text: t("lpF4D") },
  ];
  const steps = [
    { title: t("lpS1T"), text: t("lpS1D") },
    { title: t("lpS2T"), text: t("lpS2D") },
    { title: t("lpS3T"), text: t("lpS3D") },
  ];

  return (
    <div className="lp">
      <header className="lp-nav">
        <div className="lp-wrap lp-nav-in">
          <Link to="/" className="lp-brand">
            <Logo />
            <b>Stock<span>Juste</span></b>
          </Link>
          <nav className="lp-links">
            <a href="#fonctionnalites">{t("lpNavFeatures")}</a>
            <a href="#comment">{t("lpNavHow")}</a>
          </nav>
          <div className="lp-actions">
            <LangSwitch />
            <Link className="lp-btn ghost" to="/connexion">{t("lpLogin")}</Link>
            <Link className="lp-btn solid" to="/inscription">{t("lpSignup")}</Link>
          </div>
        </div>
      </header>

      <section className="lp-hero">
        <div className="lp-wrap lp-hero-in">
          <div className="lp-hero-text">
            <span className="lp-badge">{t("lpBadge")}</span>
            <h1>
              {t("lpTitle1")} <span>{t("lpTitleAccent")}</span>
            </h1>
            <p>{t("lpSub")}</p>
            <div className="lp-cta">
              <Link className="lp-btn solid big" to="/inscription">{t("lpCtaStart")}</Link>
              <Link className="lp-btn ghost big" to="/connexion">{t("lpCtaLogin")}</Link>
            </div>
            <ul className="lp-trust">
              <li>✓ {t("lpTrust1")}</li>
              <li>✓ {t("lpTrust2")}</li>
              <li>✓ {t("lpTrust3")}</li>
            </ul>
          </div>

          <div className="lp-mock" aria-hidden="true">
            <div className="mock-top"><i /><i /><i /></div>
            <div className="mock-kpis">
              <div><small>{t("cardProducts")}</small><b>1 250</b></div>
              <div><small>{t("cardStock")}</small><b>850</b></div>
              <div className="warn"><small>{t("cardAlerts")}</small><b>3</b></div>
            </div>
            <div className="mock-chart">
              {[38, 52, 44, 70, 58, 82, 64].map((h, i) => (
                <span key={i} style={{ height: `${h}%` }} />
              ))}
            </div>
            <div className="mock-alert">
              <em>!</em>
              <div><b>{t("lowStock")} Tomates</b><small>{t("qtyLeft")} 5</small></div>
            </div>
            <div className="mock-alert amber">
              <em>⏱</em>
              <div><b>{t("nearExpiry")}</b><small>{t("expiresIn").replace("{n}", "2")}</small></div>
            </div>
          </div>
        </div>
      </section>

      <section id="fonctionnalites" className="lp-section">
        <div className="lp-wrap">
          <h2>{t("lpFeaturesTitle")}</h2>
          <p className="lp-lead">{t("lpFeaturesSub")}</p>
          <div className="lp-features">
            {features.map((f) => (
              <article key={f.title} className="lp-card">
                <Ico name={f.icon} />
                <h3>{f.title}</h3>
                <p>{f.text}</p>
              </article>
            ))}
          </div>
        </div>
      </section>

      <section id="comment" className="lp-section alt">
        <div className="lp-wrap">
          <h2>{t("lpHowTitle")}</h2>
          <div className="lp-steps">
            {steps.map((s, i) => (
              <div key={s.title} className="lp-step">
                <span>{i + 1}</span>
                <h3>{s.title}</h3>
                <p>{s.text}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      <section className="lp-final">
        <div className="lp-wrap">
          <h2>{t("lpCtaTitle")}</h2>
          <p>{t("lpCtaText")}</p>
          <div className="lp-cta center">
            <Link className="lp-btn white big" to="/inscription">{t("lpCtaStart")}</Link>
            <Link className="lp-btn outline big" to="/connexion">{t("lpCtaLogin")}</Link>
          </div>
        </div>
      </section>

      <footer className="lp-footer">
        <div className="lp-wrap">
          <b>Stock<span>Juste</span></b> · {t("slogan")}
          <div>© {new Date().getFullYear()} StockJuste. {t("lpFooter")}</div>
        </div>
      </footer>
    </div>
  );
}
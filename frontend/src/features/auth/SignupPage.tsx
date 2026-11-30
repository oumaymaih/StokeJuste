import { useState, type FormEvent } from "react";
import { Link, useNavigate } from "react-router-dom";
import { register } from "./authService";
import { useLang } from "./i18n";
import LangSwitch from "./LangSwitch";
import panneauFr from "../../assets/panneau-gauche.png";
import panneauAr from "../../assets/panneau-gauche-ar.png";
import "./auth.css";
import BackHome from "./BackHome";

type Form = {
  nom: string;
  email: string;
  telephone: string;
  motDePasse: string;
  nomCommercial: string;
  typeCommerce: string;
  adresse: string;
  ville: string;
};

// value = envoyé au backend (français), key = libellé traduit
const TYPES = [
  { value: "Restaurant", key: "typeRestaurant" },
  { value: "Supermarché", key: "typeSuper" },
  { value: "Épicerie", key: "typeEpicerie" },
  { value: "Boulangerie", key: "typeBoulangerie" },
  { value: "Autre", key: "typeAutre" },
];
const STEP_KEYS = ["step1", "step2", "step3"];

export default function SignupPage() {
  const navigate = useNavigate();
  const { lang, t, tErr } = useLang();
  const [step, setStep] = useState(1);
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [done, setDone] = useState(false);
  const [form, setForm] = useState<Form>({
    nom: "", email: "", telephone: "", motDePasse: "",
    nomCommercial: "", typeCommerce: "Restaurant", adresse: "", ville: "",
  });

  const set = (k: keyof Form) => (e: { target: { value: string } }) =>
    setForm({ ...form, [k]: e.target.value });

  const validate = (): string => {
    if (step === 1) {
      if (!form.nom.trim()) return t("errName");
      if (!form.email.includes("@")) return t("errEmail");
      if (!/^\d{9}$/.test(form.telephone.replace(/\s/g, ""))) return t("errPhone");
      if (form.motDePasse.length < 8) return t("errPassword");
    }
    if (step === 2) {
      if (!form.nomCommercial.trim()) return t("errShop");
      if (!form.adresse.trim()) return t("errAddress");
      if (!form.ville.trim()) return t("errCity");
    }
    return "";
  };

  const next = () => {
    const msg = validate();
    if (msg) return setError(msg);
    setError("");
    setStep(step + 1);
  };

  const back = () => {
    setError("");
    if (step === 1) navigate("/connexion");
    else setStep(step - 1);
  };

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    if (step < 3) return next();

    setError("");
    setLoading(true);
    try {
      await register({
        nom_complet: form.nom,
        email: form.email,
        telephone: "+212" + form.telephone.replace(/\s/g, ""),
        mot_de_passe: form.motDePasse,
        nom_commercial: form.nomCommercial,
        type_commerce: form.typeCommerce,
        adresse: form.adresse,
        ville: form.ville,
      });
      setDone(true);
    } catch (err) {
      setError(tErr(err instanceof Error ? err.message : t("errGeneric")));
    } finally {
      setLoading(false);
    }
  };

  if (done) {
    return (
       <div className="auth-page signup">
      
      <section className="auth-brand">
          <div className="success-icon">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="3"
              strokeLinecap="round" strokeLinejoin="round">
              <path d="M5 13l4 4L19 7" />
            </svg>
          </div>

          <h3>{t("successTitle")}</h3>
          <p className="success-text">
            {t("successWelcome")} <strong>{form.nom}</strong>.<br />
            {t("successText")}
          </p>

          <div className="success-recap">
            <div>
              <span>{t("recapShop")}</span>
              <strong>{form.nomCommercial}</strong>
            </div>
            <div>
              <span>{t("recapEmail")}</span>
              <strong dir="ltr">{form.email}</strong>
            </div>
          </div>

          <button className="btn-primary" onClick={() => navigate("/connexion")}>
            {t("goLogin")}
          </button>
        </section>
      </div>
    );
  }

  return (
    <div className="auth-page signup">
      <section className="auth-brand">
        <img
          className="auth-brand-img"
          src={lang === "ar" ? panneauAr : panneauFr}
          alt="StockJuste"
        />
      </section>

      <section className="auth-card wide">
        <BackHome />
        <LangSwitch />
        <h3 className="left">{t("signupTitle")}</h3>
        <p className="auth-sub left">{t("signupSub")}</p>

        <div className="stepper">
          {STEP_KEYS.map((key, i) => {
            const n = i + 1;
            const cls = n === step ? "active" : n < step ? "done" : "";
            return (
              <div key={key} className={`step ${cls}`}>
                <div className="dot">{n < step ? "✓" : n}</div>
                {t(key)}
              </div>
            );
          })}
        </div>

        <form onSubmit={handleSubmit} noValidate>
          {step === 1 && (
            <div className="grid2">
              <div className="field">
                <label className="lbl">{t("fullName")}</label>
                <input placeholder={t("fullNamePh")} value={form.nom} onChange={set("nom")} />
              </div>
              <div className="field">
                <label className="lbl">{t("proEmail")}</label>
                <input type="email" dir="ltr" placeholder="exemple@votrecommerce.ma"
                  value={form.email} onChange={set("email")} />
              </div>
              <div className="field">
                <label className="lbl">{t("phone")}</label>
                <div className="phone" dir="ltr">
                  <span className="prefix">🇲🇦 +212</span>
                  <input placeholder="6 12 34 56 78" value={form.telephone}
                    onChange={set("telephone")} />
                </div>
              </div>
              <div className="field">
                <label className="lbl">{t("pwdLabel")}</label>
                <input type={showPassword ? "text" : "password"} placeholder={t("pwd8")}
                  value={form.motDePasse} onChange={set("motDePasse")} autoComplete="new-password" />
                <button type="button" className="toggle" onClick={() => setShowPassword(!showPassword)}>
                  {showPassword ? t("hide") : t("show")}
                </button>
              </div>
            </div>
          )}

          {step === 2 && (
            <>
              <div className="section-title">{t("shopInfo")}</div>
              <div className="grid2">
                <div className="field">
                  <label className="lbl">{t("shopName")}</label>
                  <input placeholder={t("shopNamePh")} value={form.nomCommercial}
                    onChange={set("nomCommercial")} />
                </div>
                <div className="field">
                  <label className="lbl">{t("shopType")}</label>
                  <select value={form.typeCommerce} onChange={set("typeCommerce")}>
                    {TYPES.map((x) => <option key={x.value} value={x.value}>{t(x.key)}</option>)}
                  </select>
                </div>
                <div className="field">
                  <label className="lbl">{t("address")}</label>
                  <input placeholder={t("addressPh")} value={form.adresse}
                    onChange={set("adresse")} />
                </div>
                <div className="field">
                  <label className="lbl">{t("city")}</label>
                  <input placeholder={t("cityPh")} value={form.ville} onChange={set("ville")} />
                </div>
              </div>
            </>
          )}

          {step === 3 && (
            <>
              <div className="section-title">{t("checkInfo")}</div>
              <dl className="summary">
                <dt>{t("sumName")}</dt><dd>{form.nom}</dd>
                <dt>{t("sumEmail")}</dt><dd dir="ltr">{form.email}</dd>
                <dt>{t("sumPhone")}</dt><dd dir="ltr">+212 {form.telephone}</dd>
                <dt>{t("sumShop")}</dt><dd>{form.nomCommercial} ({form.typeCommerce})</dd>
                <dt>{t("sumAddress")}</dt><dd>{form.adresse}, {form.ville}</dd>
              </dl>
            </>
          )}

          {error && <p className="error">{error}</p>}

          <div className="actions">
            <button type="button" className="btn-outline" onClick={back}>
              {step === 1 ? t("cancel") : t("back")}
            </button>
            {step < 3 ? (
              <button type="button" className="btn-primary" onClick={next}>{t("next")}</button>
            ) : (
              <button type="submit" className="btn-primary" disabled={loading}>
                {loading ? t("creating") : t("create")}
              </button>
            )}
          </div>
        </form>

        <p className="bottom">
          {t("haveAccount")} <Link className="link" to="/connexion">{t("login")}</Link>
        </p>
      </section>
    </div>
  );
}
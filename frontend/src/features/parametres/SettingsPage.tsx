import { useEffect, useState, type FormEvent } from "react";
import DashboardLayout from "../../components/DashboardLayout";
import { apiFetch } from "../auth/authFetch";
import { setUserName } from "../auth/authService";
import { useLang } from "../auth/i18n";
import { getAlertDays, setAlertDays } from "./prefs";
import "./parametres.css";

type Settings = {
  profil: { nom_complet: string; email: string; telephone: string };
  commerce: { nom_commercial: string; type_commerce: string; adresse: string; ville: string } | null;
};

const TYPES = [
  { value: "Restaurant", key: "typeRestaurant" },
  { value: "Supermarché", key: "typeSuper" },
  { value: "Épicerie", key: "typeEpicerie" },
  { value: "Boulangerie", key: "typeBoulangerie" },
  { value: "Autre", key: "typeAutre" },
];

type Msg = { ok: boolean; text: string } | null;

function Status({ msg }: { msg: Msg }) {
  if (!msg) return null;
  return <p className={msg.ok ? "st-ok" : "st-err"}>{msg.text}</p>;
}

export default function SettingsPage() {
  const { lang, setLang, t, tErr } = useLang();
  const [loaded, setLoaded] = useState(false);
  const [loadError, setLoadError] = useState("");

  const [nom, setNom] = useState("");
  const [email, setEmail] = useState("");
  const [tel, setTel] = useState("");
  const [shop, setShop] = useState({ nom_commercial: "", type_commerce: "Restaurant", adresse: "", ville: "" });
  const [hasShop, setHasShop] = useState(true);

  const [cur, setCur] = useState("");
  const [pwd, setPwd] = useState("");
  const [pwd2, setPwd2] = useState("");
  const [days, setDays] = useState(String(getAlertDays()));

  const [mProfil, setMProfil] = useState<Msg>(null);
  const [mShop, setMShop] = useState<Msg>(null);
  const [mPwd, setMPwd] = useState<Msg>(null);
  const [mPrefs, setMPrefs] = useState<Msg>(null);
  const [busy, setBusy] = useState("");

  useEffect(() => {
    apiFetch<Settings>("/parametres")
      .then((s) => {
        setNom(s.profil.nom_complet);
        setEmail(s.profil.email);
        setTel(s.profil.telephone);
        if (s.commerce) setShop(s.commerce);
        else setHasShop(false);
        setLoaded(true);
      })
      .catch((e) => setLoadError(tErr(e instanceof Error ? e.message : t("errLoad"))));
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  const errText = (e: unknown) => tErr(e instanceof Error ? e.message : t("errGeneric"));

  const saveProfil = async (e: FormEvent) => {
    e.preventDefault();
    setMProfil(null);
    if (nom.trim().length < 2 || tel.trim().length < 8)
      return setMProfil({ ok: false, text: t("errRequired") });
    setBusy("profil");
    try {
      await apiFetch("/parametres/profil", {
        method: "PUT",
        body: { nom_complet: nom, telephone: tel },
      });
      setUserName(nom.trim());
      setMProfil({ ok: true, text: t("saved") });
    } catch (err) {
      setMProfil({ ok: false, text: errText(err) });
    } finally {
      setBusy("");
    }
  };

  const saveShop = async (e: FormEvent) => {
    e.preventDefault();
    setMShop(null);
    if (!shop.nom_commercial.trim() || !shop.adresse.trim() || !shop.ville.trim())
      return setMShop({ ok: false, text: t("errRequired") });
    setBusy("shop");
    try {
      await apiFetch("/parametres/commerce", { method: "PUT", body: shop });
      setMShop({ ok: true, text: t("saved") });
    } catch (err) {
      setMShop({ ok: false, text: errText(err) });
    } finally {
      setBusy("");
    }
  };

  const savePwd = async (e: FormEvent) => {
    e.preventDefault();
    setMPwd(null);
    if (!cur) return setMPwd({ ok: false, text: t("errRequired") });
    if (pwd.length < 8) return setMPwd({ ok: false, text: t("errPassword") });
    if (pwd !== pwd2) return setMPwd({ ok: false, text: t("errMatch") });
    setBusy("pwd");
    try {
      await apiFetch("/parametres/mot-de-passe", {
        method: "POST",
        body: { mot_de_passe_actuel: cur, nouveau_mot_de_passe: pwd },
      });
      setCur(""); setPwd(""); setPwd2("");
      setMPwd({ ok: true, text: t("pwdChanged") });
    } catch (err) {
      setMPwd({ ok: false, text: errText(err) });
    } finally {
      setBusy("");
    }
  };

  const savePrefs = (e: FormEvent) => {
    e.preventDefault();
    const n = Number(days);
    if (!Number.isInteger(n) || n < 1 || n > 90) return setMPrefs({ ok: false, text: t("errDays") });
    setAlertDays(n);
    setMPrefs({ ok: true, text: t("saved") });
  };

  const typeOptions = TYPES.some((x) => x.value === shop.type_commerce)
    ? TYPES
    : [...TYPES, { value: shop.type_commerce, key: "" }];

  return (
    <DashboardLayout>
      <div className="st-head">
        <h1>{t("settingsTitle")}</h1>
        <p>{t("settingsSub")}</p>
      </div>

      {loadError && <p className="dash-error">{loadError}</p>}
      {!loaded && !loadError && <p className="dash-muted">{t("loading")}</p>}

      {loaded && (
        <div className="st-grid">
          <form className="panel st-card" onSubmit={saveProfil}>
            <h3>{t("secProfile")}</h3>
            <label>{t("labelName")}
              <input value={nom} onChange={(e) => setNom(e.target.value)} />
            </label>
            <label>{t("labelEmail")}
              <input value={email} disabled dir="ltr" />
              <small>{t("emailLocked")}</small>
            </label>
            <label>{t("labelPhone")}
              <input value={tel} onChange={(e) => setTel(e.target.value)} dir="ltr" />
            </label>
            <Status msg={mProfil} />
            <button className="btn-primary st-btn" disabled={busy === "profil"}>
              {busy === "profil" ? t("saving") : t("save")}
            </button>
          </form>

          <form className="panel st-card" onSubmit={saveShop}>
            <h3>{t("secShop")}</h3>
            {!hasShop && <p className="dash-muted">{t("errNoShop")}</p>}
            <label>{t("labelShopName")}
              <input value={shop.nom_commercial} disabled={!hasShop}
                onChange={(e) => setShop({ ...shop, nom_commercial: e.target.value })} />
            </label>
            <label>{t("labelShopType")}
              <select value={shop.type_commerce} disabled={!hasShop}
                onChange={(e) => setShop({ ...shop, type_commerce: e.target.value })}>
                {typeOptions.map((x) => (
                  <option key={x.value} value={x.value}>{x.key ? t(x.key) : x.value}</option>
                ))}
              </select>
            </label>
            <label>{t("labelAddress")}
              <input value={shop.adresse} disabled={!hasShop}
                onChange={(e) => setShop({ ...shop, adresse: e.target.value })} />
            </label>
            <label>{t("labelCity")}
              <input value={shop.ville} disabled={!hasShop}
                onChange={(e) => setShop({ ...shop, ville: e.target.value })} />
            </label>
            <Status msg={mShop} />
            <button className="btn-primary st-btn" disabled={!hasShop || busy === "shop"}>
              {busy === "shop" ? t("saving") : t("save")}
            </button>
          </form>

          <form className="panel st-card" onSubmit={savePwd}>
            <h3>{t("secSecurity")}</h3>
            <label>{t("currentPwd")}
              <input type="password" value={cur} onChange={(e) => setCur(e.target.value)}
                autoComplete="current-password" />
            </label>
            <label>{t("newPassword")}
              <input type="password" value={pwd} onChange={(e) => setPwd(e.target.value)}
                autoComplete="new-password" />
            </label>
            <label>{t("confirmPassword")}
              <input type="password" value={pwd2} onChange={(e) => setPwd2(e.target.value)}
                autoComplete="new-password" />
            </label>
            <Status msg={mPwd} />
            <button className="btn-primary st-btn" disabled={busy === "pwd"}>
              {busy === "pwd" ? t("saving") : t("save")}
            </button>
          </form>

          <form className="panel st-card" onSubmit={savePrefs}>
            <h3>{t("secPrefs")}</h3>
            <div className="st-field">
              <span>{t("language")}</span>
              <div className="st-lang">
                <button type="button" className={lang === "fr" ? "on" : ""} onClick={() => setLang("fr")}>Français</button>
                <button type="button" className={lang === "ar" ? "on" : ""} onClick={() => setLang("ar")}>العربية</button>
              </div>
            </div>
            <label>{t("alertDays")}
              <input type="number" min={1} max={90} value={days}
                onChange={(e) => setDays(e.target.value)} />
              <small>{t("alertDaysHelp")}</small>
            </label>
            <Status msg={mPrefs} />
            <button className="btn-primary st-btn">{t("save")}</button>
          </form>
        </div>
      )}
    </DashboardLayout>
  );
}
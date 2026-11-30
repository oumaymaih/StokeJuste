import { useLang } from "./i18n";

export default function LangSwitch() {
  const { lang, setLang } = useLang();
  return (
    <div className="lang">
      <button type="button" className={lang === "fr" ? "on" : ""} onClick={() => setLang("fr")}>FR</button>
      <button type="button" className={lang === "ar" ? "on" : ""} onClick={() => setLang("ar")}>العربية</button>
    </div>
  );
}
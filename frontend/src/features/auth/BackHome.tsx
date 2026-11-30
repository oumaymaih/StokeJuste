import { Link } from "react-router-dom";
import { useLang } from "./i18n";

export default function BackHome() {
  const { t } = useLang();
  return (
    <Link to="/" className="back-home">
      <svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor"
        strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
        <path d="M3 11l9-8 9 8v10a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z" />
      </svg>
      <span>{t("backHome")}</span>
    </Link>
  );
}
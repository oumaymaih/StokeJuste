import { useState, type FormEvent, type ReactNode } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import { getUserName, logout } from "../features/auth/authService";
import { useLang } from "../features/auth/i18n";
import LangSwitch from "../features/auth/LangSwitch";
import "./dashboard-layout.css";

const ICONS: Record<string, string> = {
  home: "M3 11l9-8 9 8v10a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z",
  box: "M21 8l-9-5-9 5v8l9 5 9-5zM3 8l9 5 9-5M12 13v8",
  layers: "M12 3l9 5-9 5-9-5zM3 13l9 5 9-5",
  cart: "M3 3h2l3 12h11l2-8H6M9 20h.01M18 20h.01",
  report: "M5 3h14v18H5zM9 8h6M9 12h6M9 16h4",
  calendar: "M4 6h16v14H4zM4 10h16M8 3v4M16 3v4",
  bell: "M6 16v-5a6 6 0 0 1 12 0v5l2 2H4zM10 21h4",
  trend: "M3 17l6-6 4 4 8-8M15 7h6v6",
  bot: "M12 3v3M8 6h8a3 3 0 0 1 3 3v7a3 3 0 0 1-3 3H8a3 3 0 0 1-3-3V9a3 3 0 0 1 3-3zM9 12h.01M15 12h.01M9 16h6",
  gear: "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6zM19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1-2 3.4-.2-.1a1.7 1.7 0 0 0-1.9.2 7 7 0 0 1-1.7 1l-.2 2h-4l-.2-2a7 7 0 0 1-1.7-1 1.7 1.7 0 0 0-1.9-.2l-.2.1-2-3.4.1-.1a1.7 1.7 0 0 0 .3-1.8 7 7 0 0 1 0-2 1.7 1.7 0 0 0-.3-1.8l-.1-.1 2-3.4.2.1a1.7 1.7 0 0 0 1.9-.2 7 7 0 0 1 1.7-1l.2-2h4l.2 2a7 7 0 0 1 1.7 1 1.7 1.7 0 0 0 1.9.2l.2-.1 2 3.4-.1.1a1.7 1.7 0 0 0-.3 1.8 7 7 0 0 1 0 2z",
  out: "M9 21H5V3h4M16 17l5-5-5-5M21 12H9",
  search: "M11 19a8 8 0 1 0 0-16 8 8 0 0 0 0 16zM21 21l-4.3-4.3",
  menu: "M4 6h16M4 12h16M4 18h16",
};

export function Icon({ name, size = 20 }: { name: string; size?: number }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor"
      strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
      <path d={ICONS[name]} />
    </svg>
  );
}

const MENU = [
  { to: "/tableau-de-bord", icon: "home", key: "menuDashboard" },
  { to: "/produits", icon: "box", key: "menuProducts" },
  { to: "/stocks", icon: "layers", key: "menuStocks" },
  { to: "/ventes", icon: "cart", key: "menuSales" },
  { to: "/peremption", icon: "calendar", key: "menuExpiry" },
  { to: "/alertes", icon: "bell", key: "menuAlerts" },
  { to: "/prediction", icon: "trend", key: "menuForecast" },
  { to: "/assistant", icon: "bot", key: "menuAssistant" },
  { to: "/rapports", icon: "report", key: "menuReports" },
  { to: "/parametres", icon: "gear", key: "menuSettings" },
];

export default function DashboardLayout({
  children,
  alertCount = 0,
}: {
  children: ReactNode;
  alertCount?: number;
}) {
  const { t } = useLang();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);
  const [search, setSearch] = useState("");
  const name = getUserName();

  const doLogout = () => {
    logout();
    navigate("/connexion");
  };

  const submitSearch = (e: FormEvent) => {
    e.preventDefault();
    const q = search.trim();
    navigate(q ? `/alertes?q=${encodeURIComponent(q)}` : "/alertes");
    setOpen(false);
  };

  return (
    <div className="dl">
      <aside className={`dl-side ${open ? "open" : ""}`}>
        <div className="dl-brand">
          <svg viewBox="0 0 48 48" width="34" height="34">
            <path d="M24 4 42 14v20L24 44 6 34V14z" fill="#f97316" />
            <path d="M24 4 42 14 24 24 6 14z" fill="#fb923c" />
            <path d="M24 24v20" stroke="#fff" strokeWidth="2" />
          </svg>
          <b>Stock<span>Juste</span></b>
        </div>

        <nav className="dl-nav">
          {MENU.map((m) => (
            <NavLink key={m.to} to={m.to} onClick={() => setOpen(false)}
              className={({ isActive }) => (isActive ? "active" : "")}>
              <Icon name={m.icon} />
              <span>{t(m.key)}</span>
              {m.icon === "bell" && alertCount > 0 && <em>{alertCount}</em>}
            </NavLink>
          ))}
        </nav>

        <button className="dl-logout" onClick={doLogout}>
          <Icon name="out" />
          <span>{t("logout")}</span>
        </button>
      </aside>
      {open && <div className="dl-overlay" onClick={() => setOpen(false)} />}

      <div className="dl-main">
        <header className="dl-top">
          <button className="dl-burger" onClick={() => setOpen(true)} aria-label="menu">
            <Icon name="menu" />
          </button>

          <form className="dl-search" onSubmit={submitSearch}>
            <Icon name="search" size={18} />
            <input
              placeholder={t("searchPh")}
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </form>

          <div className="dl-top-right">
            <div className="dl-lang"><LangSwitch /></div>
            <button className="dl-bell" onClick={() => navigate("/alertes")} aria-label="alertes">
              <Icon name="bell" />
              {alertCount > 0 && <em>{alertCount}</em>}
            </button>
            <div className="dl-user">
              <span className="dl-avatar">{(name[0] ?? "?").toUpperCase()}</span>
              <span className="dl-user-name">{name}</span>
            </div>
          </div>
        </header>

        <main className="dl-content">{children}</main>
      </div>
    </div>
  );
}
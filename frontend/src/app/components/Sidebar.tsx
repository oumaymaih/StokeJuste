
import { NavLink } from "react-router-dom";
import {
  LayoutDashboard,
  Package,
  Layers3,
  ShoppingCart,
  TrendingUp,
  Bell,
  BarChart3,
  Store,
} from "lucide-react";

import "./Sidebar.css";

const menu = [
  { label: "Tableau de bord", path: "/", icon: LayoutDashboard },
  { label: "Produits", path: "/produits", icon: Package },
  { label: "Stocks", path: "/stocks", icon: Layers3 },
  { label: "Ventes", path: "/ventes", icon: ShoppingCart },
  { label: "Prévisions", path: "/prediction", icon: TrendingUp },
  { label: "Alertes", path: "/alertes", icon: Bell },
  { label: "Rapports", path: "/rapports", icon: BarChart3 },
];

export default function Sidebar() {
  return (
    <aside className="sj-sidebar">
      <div className="sj-brand">
        <div className="sj-brand-icon">
          <Store size={25} />
        </div>
        <div className="sj-brand-name">
          Stock<span>Juste</span>
        </div>
      </div>

      <div className="sj-sidebar-label">MENU PRINCIPAL</div>

      <nav className="sj-sidebar-nav">
        {menu.map(({ label, path, icon: Icon }) => (
          <NavLink
            key={path}
            to={path}
            end={path === "/"}
            className={({ isActive }) =>
              `sj-sidebar-link ${isActive ? "sj-active" : ""}`
            }
          >
            <Icon size={19} strokeWidth={1.9} />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>

      <div className="sj-sidebar-footer">
        <div className="sj-store-avatar">
          <Store size={21} />
        </div>
        <div>
          <strong>Supermarché Maroc</strong>
          <small>Espace commerçant</small>
        </div>
      </div>
    </aside>
  );
}

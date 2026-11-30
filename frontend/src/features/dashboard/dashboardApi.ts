import { getToken, logout } from "../auth/authService";

const BASE_URL: string = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";
const API_URL = BASE_URL.replace(/\/api\/?$/, "").replace(/\/$/, "") + "/api";

export type AlertItem = {
  type: "stock_faible" | "peremption" | "perime";
  produit: string;
  quantite: number;
  date_peremption?: string;
  jours?: number;
};

export type LotItem = {
  produit: string;
  quantite: number;
  date_peremption: string;
  jours: number;
};

export type ProductQty = { produit: string; quantite: number };

export type DashboardData = {
  cards: { produits: number; stock_total: number; alertes: number; perimes: number };
  evolution: { mois: string; stock: number }[];
  alertes_recentes: AlertItem[];
  proches_peremption: LotItem[];
  repartition: { categorie: string; quantite: number }[];
  quantite_produits: ProductQty[];
  plus_vendus: ProductQty[];
  moins_vendus: ProductQty[];
};

export async function fetchDashboard(): Promise<DashboardData> {
  const res = await fetch(`${API_URL}/dashboard`, {
    headers: { Authorization: `Bearer ${getToken() ?? ""}` },
  });
  if (res.status === 401) {
    logout();
    window.location.href = "/connexion";
    throw new Error("Session expirée");
  }
  if (!res.ok) throw new Error("Erreur serveur");
  return res.json();
}
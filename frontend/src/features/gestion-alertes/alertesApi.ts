import { apiFetch } from "../auth/authFetch";
import { getAlertDays } from "../parametres/prefs";

export type AlertType = "stock_faible" | "peremption" | "perime";

export type AlertRow = {
  type: AlertType;
  produit: string;
  categorie: string | null;
  quantite: number;
  urgent: boolean;
  lot?: string | null;
  id_produit?: string;
  id_lot?: string;
  date_peremption?: string;
  jours?: number;
  seuil?: number;
};

export type AlertsResponse = {
  counts: { total: number; perime: number; peremption: number; stock_faible: number };
  items: AlertRow[];
};

export function fetchAlerts(monCommerce = false) {
  const path = monCommerce ? "/alertes/mon-commerce" : "/alertes";
  return apiFetch<AlertsResponse>(`${path}?jours=${getAlertDays()}`);
}
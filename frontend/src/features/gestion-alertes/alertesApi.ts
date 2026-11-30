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
  date_peremption?: string;
  jours?: number;
  seuil?: number;
};

export type AlertsResponse = {
  counts: { total: number; perime: number; peremption: number; stock_faible: number };
  items: AlertRow[];
};

export function fetchAlerts() {
  return apiFetch<AlertsResponse>(`/alertes?jours=${getAlertDays()}`);
}

const API_URL = import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";

export interface LotStock {
  id_lot: string;
  id_produit: string;
  numero_lot: string;
  quantite_recue: number;
  quantite_restante: number;
  date_production: string | null;
  date_reception: string;
  date_peremption: string | null;
}

export interface StockProduit {
  id_produit: string;
  nom_produit: string;
  categorie: string;
  marque: string | null;
  image_url: string | null;
  prix_vente: number;
  seuil_minimal: number;
  est_perissable: boolean;
  est_actif: boolean;
  code_produit: string;
  // Calculés à partir des lots
  quantite_totale: number;
  lots: LotStock[];
  date_peremption_proche: string | null; // la plus proche parmi les lots
}

export type StatutStock = "rupture" | "risque" | "peremption" | "ok";

export function getStatutStock(produit: StockProduit): StatutStock {
  if (produit.quantite_totale === 0) return "rupture";
  if (produit.quantite_totale <= produit.seuil_minimal) return "risque";
  return "ok";
}

export async function getProduitsAvecStock(
  idCommerce: string
): Promise<StockProduit[]> {
  // 1. Charger tous les produits actifs
  const resProduits = await fetch(
    `${API_URL}/api/produits/?id_commerce=${encodeURIComponent(idCommerce)}&inclure_archives=false`
  );
  if (!resProduits.ok) throw new Error("Impossible de charger les produits");
  const produits: Array<{
    id_produit: string;
    nom_produit: string;
    categorie: string;
    marque: string | null;
    image_url: string | null;
    prix_vente: number;
    seuil_minimal: number;
    est_perissable: boolean;
    est_actif: boolean;
    code_produit: string;
  }> = await resProduits.json();

  // 2. Pour chaque produit, charger ses lots en parallèle
  const stocksProduits: StockProduit[] = await Promise.all(
    produits.map(async (p) => {

        const resLots = await fetch(
          `${API_URL}/api/stocks/lots?id_produit=${encodeURIComponent(p.id_produit)}`
        );
        if (!resLots.ok) throw new Error("Les lots sont indisponibles.");
        const lots: LotStock[] = await resLots.json();

        const quantite_totale = lots.reduce(
          (sum, l) => sum + l.quantite_restante,
          0
        );

        // Date de péremption la plus proche (non nulle)
        const datesPeremption = lots
          .filter((l) => l.quantite_restante > 0)
          .map((l) => l.date_peremption)
          .filter((d): d is string => d !== null)
          .sort();

        return {
          ...p,
          quantite_totale,
          lots,
          date_peremption_proche: datesPeremption[0] ?? null,
        };

    })
  );

  return stocksProduits;
}

export function echeance(date: string | null) {
  if (!date) return "";
  const today = new Date();
  const days = (Date.parse(date) - Date.UTC(today.getFullYear(), today.getMonth(), today.getDate())) / 86400000;
  return days < 0 ? "perime" : days <= 30 ? "peremption" : "";
}

export interface Mouvement {
  id_mouvement: string;
  date_mouvement: string;
  type_mouvement: string;
  variation_quantite: number;
  motif: string | null;
}

export async function getMouvements(id: string): Promise<Mouvement[]> {
  const response = await fetch(`${API_URL}/api/stocks/mouvements?id_lot=${encodeURIComponent(id)}`);
  if (!response.ok) throw new Error("Mouvements indisponibles.");
  return response.json();
}

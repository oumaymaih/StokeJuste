
const API_URL = (
  import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000"
)
  .replace(/\/+$/, "")
  .replace(/\/api$/, "");

const API = `${API_URL}/api`;

// ==============================
// TYPES
// ==============================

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
  quantite_totale: number;
  lots: LotStock[];
  date_peremption_proche: string | null;
}

export type StatutStock =
  | "rupture"
  | "risque"
  | "peremption"
  | "ok";

// ==============================
// UTILITAIRE ERREURS API
// ==============================

async function lireErreur(response: Response): Promise<string> {
  const contenu = await response.text();

  if (!contenu) {
    return `Erreur HTTP ${response.status} (${response.statusText})`;
  }

  try {
    const json = JSON.parse(contenu);

    if (typeof json.detail === "string") {
      return json.detail;
    }

    return JSON.stringify(json.detail ?? json);
  } catch {
    return contenu;
  }
}

// ==============================
// STATUT DU STOCK
// ==============================

export function getStatutStock(
  produit: StockProduit
): StatutStock {
  if (produit.quantite_totale <= 0) {
    return "rupture";
  }

  if (produit.quantite_totale <= produit.seuil_minimal) {
    return "risque";
  }

  return "ok";
}

// ==============================
// CHARGEMENT PRODUITS + STOCK
// ==============================

export async function getProduitsAvecStock(
  idCommerce: string
): Promise<StockProduit[]> {
  const urlProduits =
    `${API}/produits/?id_commerce=${encodeURIComponent(idCommerce)}` +
    `&inclure_archives=false`;

  console.log("[STOCK] URL produits :", urlProduits);

  // Récupération des produits
  const resProduits = await fetch(urlProduits);

  if (!resProduits.ok) {
    const message = await lireErreur(resProduits);

    console.error(
      "[STOCK] Erreur produits :",
      resProduits.status,
      message
    );

    throw new Error(
      `Erreur produits (${resProduits.status}) : ${message}`
    );
  }

  const produits: any[] = await resProduits.json();

  if (!Array.isArray(produits)) {
    throw new Error("La réponse des produits est invalide.");
  }

  console.log("[STOCK] Nombre de produits :", produits.length);

  // Récupération des lots
  const stocksProduits = await Promise.all(
    produits.map(async (p: any): Promise<StockProduit> => {
      let lots: LotStock[] = [];

      const urlLots =
        `${API}/stocks/lots?id_produit=${encodeURIComponent(
          p.id_produit
        )}`;

      try {
        const resLots = await fetch(urlLots);

        if (!resLots.ok) {
          const message = await lireErreur(resLots);

          console.error(
            `[STOCK] Lots erreur pour ${p.nom_produit}`,
            resLots.status,
            message
          );
        } else {
          const dataLots = await resLots.json();

          if (Array.isArray(dataLots)) {
            lots = dataLots.filter(
              (lot: LotStock) =>
                lot.id_produit === p.id_produit
            );
          } else {
            console.error(
              `[STOCK] Format lots incorrect pour ${p.nom_produit}`,
              dataLots
            );
          }
        }
      } catch (error) {
        console.error(
          `[STOCK] Réseau lots : ${p.nom_produit}`,
          error
        );
      }

      // Quantité totale disponible
      const quantite_totale = lots.reduce(
        (total, lot) =>
          total + Number(lot.quantite_restante ?? 0),
        0
      );

      // Date de péremption la plus proche
      const datesPeremption = lots
        .filter(
          (lot) => Number(lot.quantite_restante) > 0
        )
        .map((lot) => lot.date_peremption)
        .filter(
          (date): date is string =>
            date !== null && date !== ""
        )
        .sort();

      return {
        ...p,
        quantite_totale,
        lots,
        date_peremption_proche:
          datesPeremption[0] ?? null,
      };
    })
  );

  console.log("[STOCK] Résultat final :", stocksProduits);

  return stocksProduits;
}

// ==============================
// GESTION DES DATES
// ==============================

export function echeance(date: string | null): string {
  if (!date) return "";

  const aujourdHui = new Date();

  const dateToday = Date.UTC(
    aujourdHui.getFullYear(),
    aujourdHui.getMonth(),
    aujourdHui.getDate()
  );

  const datePeremption = Date.parse(date);

  if (Number.isNaN(datePeremption)) {
    return "";
  }

  const days = Math.floor(
    (datePeremption - dateToday) / 86400000
  );

  if (days < 0) return "perime";

  if (days <= 30) return "peremption";

  return "";
}

// ==============================
// MOUVEMENTS DE STOCK
// ==============================

export interface Mouvement {
  id_mouvement: string;
  date_mouvement: string;
  type_mouvement: string;
  variation_quantite: number;
  motif: string | null;
}

export async function getMouvements(
  idLot: string
): Promise<Mouvement[]> {
  const url =
    `${API}/stocks/mouvements?id_lot=${encodeURIComponent(idLot)}`;

  console.log("[STOCK] URL mouvements :", url);

  const response = await fetch(url);

  if (!response.ok) {
    const message = await lireErreur(response);

    console.error(
      "[STOCK] Erreur mouvements :",
      response.status,
      message
    );

    throw new Error(
      `Erreur mouvements (${response.status}) : ${message}`
    );
  }

  const data = await response.json();

  if (!Array.isArray(data)) {
    throw new Error("La réponse des mouvements est invalide.");
  }

  return data;
}

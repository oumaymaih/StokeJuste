
const API_URL =
  import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000";

export interface Produit {
  id_produit: string;
  id_commerce: string;
  code_produit: string;
  nom_produit: string;
  categorie: string;
  marque: string | null;
  image_url: string | null;
  prix_vente: number;
  seuil_minimal: number;
  est_perissable: boolean;
  est_actif: boolean;
}

export async function getProduits(
  idCommerce: string
): Promise<Produit[]> {
  const response = await fetch(
    `${API_URL}/api/produits/?id_commerce=${encodeURIComponent(idCommerce)}&inclure_archives=true`
  );

  if (!response.ok) {
    throw new Error("Impossible de charger les produits");
  }

  return response.json();
}


export interface ProduitCreate {
  id_commerce: string;
  code_produit: string;
  nom_produit: string;
  categorie: string;
  marque: string | null;
  image_url: string | null;
  prix_vente: number;
  seuil_minimal: number;
  est_perissable: boolean;
}

export async function ajouterProduit(
  data: ProduitCreate
): Promise<Produit> {
  const response = await fetch(`${API_URL}/api/produits/`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(data),
  });

  if (!response.ok) {
    const erreur = await response.json().catch(() => null);

    throw new Error(
      erreur?.detail
        ? typeof erreur.detail === "string"
          ? erreur.detail
          : JSON.stringify(erreur.detail)
        : "Impossible d'ajouter le produit."
    );
  }

  return response.json();
}

export interface ProduitUpdate {
  nom_produit?: string;
  categorie?: string;
  marque?: string | null;
  image_url?: string | null;
  prix_vente?: number;
  seuil_minimal?: number;
  est_perissable?: boolean;
}

export async function modifierProduit(
  idProduit: string,
  idCommerce: string,
  data: ProduitUpdate
): Promise<Produit> {
  const response = await fetch(
    `${API_URL}/api/produits/${encodeURIComponent(idProduit)}?id_commerce=${encodeURIComponent(idCommerce)}`,
    {
      method: "PATCH",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify(data),
    }
  );

  if (!response.ok) {
    const erreur = await response.json().catch(() => null);

    throw new Error(
      typeof erreur?.detail === "string"
        ? erreur.detail
        : "Impossible de modifier le produit."
    );
  }

  return response.json();
}

export async function archiverProduit(
  idProduit: string,
  idCommerce: string
): Promise<void> {
  const response = await fetch(
    `${API_URL}/api/produits/${encodeURIComponent(idProduit)}?id_commerce=${encodeURIComponent(idCommerce)}`,
    {
      method: "DELETE",
    }
  );

  if (!response.ok) {
    const erreur = await response.json().catch(() => null);

    throw new Error(
      typeof erreur?.detail === "string"
        ? erreur.detail
        : "Impossible d'archiver le produit."
    );
  }
}



const API_URL = (
  import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000"
).replace(/\/+$/, "").replace(/\/api$/, "");

const API_PRODUITS = `${API_URL}/api/produits`;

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

async function lireErreur(response: Response, message: string): Promise<string> {
  const erreur = await response.json().catch(() => null);

  if (typeof erreur?.detail === "string") {
    return erreur.detail;
  }

  if (erreur?.detail) {
    return JSON.stringify(erreur.detail);
  }

  return message;
}

export async function getProduits(
  idCommerce: string
): Promise<Produit[]> {
  const url = `${API_PRODUITS}/?id_commerce=${encodeURIComponent(
    idCommerce
  )}&inclure_archives=true`;

  const response = await fetch(url);

  if (!response.ok) {
    throw new Error(
      await lireErreur(response, "Impossible de charger les produits.")
    );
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
  const response = await fetch(`${API_PRODUITS}/`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(data),
  });

  if (!response.ok) {
    throw new Error(
      await lireErreur(response, "Impossible d'ajouter le produit.")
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
  const url = `${API_PRODUITS}/${encodeURIComponent(
    idProduit
  )}?id_commerce=${encodeURIComponent(idCommerce)}`;

  const response = await fetch(url, {
    method: "PATCH",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(data),
  });

  if (!response.ok) {
    throw new Error(
      await lireErreur(response, "Impossible de modifier le produit.")
    );
  }

  return response.json();
}

export async function archiverProduit(
  idProduit: string,
  idCommerce: string
): Promise<void> {
  const url = `${API_PRODUITS}/${encodeURIComponent(
    idProduit
  )}?id_commerce=${encodeURIComponent(idCommerce)}`;

  const response = await fetch(url, {
    method: "DELETE",
  });

  if (!response.ok) {
    throw new Error(
      await lireErreur(response, "Impossible d'archiver le produit.")
    );
  }
}

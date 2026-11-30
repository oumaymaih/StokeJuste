
import { useEffect, useState, type FormEvent } from "react";
import { Pencil, Save, X } from "lucide-react";

import {
  modifierProduit,
  type Produit,
  type ProduitUpdate,
} from "./produitsApi";

interface Props {
  produit: Produit | null;
  idCommerce: string;
  fermer: () => void;
  apresModification: () => void;
}

export default function ModifierProduitModal({
  produit,
  idCommerce,
  fermer,
  apresModification,
}: Props) {
  const [form, setForm] = useState({
    nom_produit: "",
    categorie: "",
    marque: "",
    image_url: "",
    prix_vente: "",
    seuil_minimal: "0",
    est_perissable: false,
  });

  const [enregistrement, setEnregistrement] = useState(false);
  const [erreur, setErreur] = useState("");

  useEffect(() => {
    if (produit) {
      setForm({
        nom_produit: produit.nom_produit,
        categorie: produit.categorie,
        marque: produit.marque ?? "",
        image_url: produit.image_url ?? "",
        prix_vente: String(produit.prix_vente),
        seuil_minimal: String(produit.seuil_minimal),
        est_perissable: produit.est_perissable,
      });
      setErreur("");
    }
  }, [produit]);

  if (!produit) return null;

  function changer(
    e: React.ChangeEvent<HTMLInputElement | HTMLSelectElement>
  ) {
    const { name, value, type } = e.target;

    setForm((prev) => ({
      ...prev,
      [name]:
        type === "checkbox"
          ? (e.target as HTMLInputElement).checked
          : value,
    }));
  }

  async function enregistrer(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (!produit) return;

    setErreur("");

    const data: ProduitUpdate = {
      nom_produit: form.nom_produit.trim(),
      categorie: form.categorie,
      marque: form.marque.trim() || null,
      image_url: form.image_url.trim() || null,
      prix_vente: Number(form.prix_vente),
      seuil_minimal: Number(form.seuil_minimal),
      est_perissable: form.est_perissable,
    };

    try {
      setEnregistrement(true);
      await modifierProduit(produit.id_produit, idCommerce, data);
      apresModification();
      fermer();
    } catch (err) {
      setErreur(
        err instanceof Error ? err.message : "Erreur inconnue."
      );
    } finally {
      setEnregistrement(false);
    }
  }

  return (
    <div className="sj-modal-overlay" onClick={fermer}>
      <div
        className="sj-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="titre-modifier-produit"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="sj-modal-header">
          <div className="sj-modal-title">
            <div className="sj-modal-icon">
              <Pencil size={23} />
            </div>
            <div>
              <h2 id="titre-modifier-produit">Modifier le produit</h2>
              <p>Modifiez les informations de votre produit.</p>
            </div>
          </div>

          <button
            type="button"
            className="sj-modal-close"
            onClick={fermer}
            aria-label="Fermer"
          >
            <X size={20} />
          </button>
        </div>

        <form onSubmit={enregistrer}>
          <div className="sj-form-grid">
            <label>
              Nom du produit *
              <input
                name="nom_produit"
                value={form.nom_produit}
                onChange={changer}
                required
                maxLength={150}
              />
            </label>

            <label>
              Catégorie *
              <select
                name="categorie"
                value={form.categorie}
                onChange={changer}
                required
              >
                <option value="Non classé">Non classé</option>
                <option value="Produits laitiers">Produits laitiers</option>
                <option value="Boissons">Boissons</option>
                <option value="Épicerie">Épicerie</option>
                <option value="Fruits et légumes">Fruits et légumes</option>
                <option value="Hygiène">Hygiène</option>
                <option value="Autres">Autres</option>
              </select>
            </label>

            <label>
              Marque
              <input
                name="marque"
                value={form.marque}
                onChange={changer}
              />
            </label>

            <label>
              Prix de vente (MAD) *
              <input
                name="prix_vente"
                type="number"
                min="0"
                max="99999999.99"
                step="0.01"
                value={form.prix_vente}
                onChange={changer}
                required
              />
            </label>

            <label>
              Seuil minimal
              <input
                name="seuil_minimal"
                type="number"
                min="0"
                step="1"
                value={form.seuil_minimal}
                onChange={changer}
                required
              />
            </label>

            <label className="sj-form-full">
              URL de l'image
              <input
                name="image_url"
                type="url"
                value={form.image_url}
                onChange={changer}
              />
            </label>

            <label className="sj-checkbox-label sj-form-full">
              <input
                name="est_perissable"
                type="checkbox"
                checked={form.est_perissable}
                onChange={changer}
              />
              Ce produit est périssable
            </label>
          </div>

          {erreur && (
            <p className="sj-form-error" role="alert">
              {erreur}
            </p>
          )}

          <div className="sj-modal-actions">
            <button
              type="button"
              className="sj-btn-cancel"
              onClick={fermer}
              disabled={enregistrement}
            >
              Annuler
            </button>

            <button
              type="submit"
              className="sj-btn-primary"
              disabled={enregistrement}
            >
              <Save size={17} />
              {enregistrement
                ? "Enregistrement..."
                : "Enregistrer les modifications"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

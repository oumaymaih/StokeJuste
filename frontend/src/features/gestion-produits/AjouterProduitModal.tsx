
import { useState, type FormEvent } from "react";
import { X, PackagePlus, Save } from "lucide-react";
import {
  ajouterProduit,
  type ProduitCreate,
} from "./produitsApi";

interface Props {
  ouvert: boolean;
  fermer: () => void;
  apresAjout: () => void;
  idCommerce: string;
}

export default function AjouterProduitModal({
  ouvert,
  fermer,
  apresAjout,
  idCommerce,
}: Props) {
  const [form, setForm] = useState({
    code_produit: "",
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

  if (!ouvert) return null;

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
    setErreur("");

    const data: ProduitCreate = {
      id_commerce: idCommerce,
      code_produit: form.code_produit.trim(),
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
      await ajouterProduit(data);
      apresAjout();
      fermer();

      setForm({
        code_produit: "",
        nom_produit: "",
        categorie: "",
        marque: "",
        image_url: "",
        prix_vente: "",
        seuil_minimal: "0",
        est_perissable: false,
      });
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
        aria-labelledby="titre-ajouter-produit"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="sj-modal-header">
          <div className="sj-modal-title">
            <div className="sj-modal-icon">
              <PackagePlus size={23} />
            </div>
            <div>
              <h2 id="titre-ajouter-produit">Ajouter un produit</h2>
              <p>Renseignez les informations du nouveau produit.</p>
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
              Code du produit *
              <input
                name="code_produit"
                value={form.code_produit}
                onChange={changer}
                required
                maxLength={30}
                placeholder="Ex : PRD-001"
              />
            </label>

            <label>
              Nom du produit *
              <input
                name="nom_produit"
                value={form.nom_produit}
                onChange={changer}
                required
                maxLength={150}
                placeholder="Ex : Lait UHT 1 L"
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
                <option value="">Sélectionner une catégorie</option>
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
                placeholder="Ex : Centrale"
              />
            </label>

            <label>
              Prix de vente (MAD) *
              <input
                name="prix_vente"
                type="number"
                min="0"
                step="0.01"
                value={form.prix_vente}
                onChange={changer}
                required
                placeholder="Ex : 7.50"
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
                placeholder="https://exemple.com/produit.jpg"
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

          {erreur && <p className="sj-form-error" role="alert">{erreur}</p>}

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
              {enregistrement ? "Enregistrement..." : "Ajouter le produit"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

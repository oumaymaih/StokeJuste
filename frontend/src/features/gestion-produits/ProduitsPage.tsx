
import { useEffect, useState } from "react";
import {
  Plus,
  Pencil,
  Archive,
  Search,
  X,
  RotateCcw,
  Filter,
  LayoutGrid,
  List,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";

import {
  getProduits,
  archiverProduit,
  type Produit,
} from "./produitsApi";

import AjouterProduitModal from "./AjouterProduitModal";
import ModifierProduitModal from "./ModifierProduitModal";
import DashboardLayout from "../../components/DashboardLayout";

import "./ProduitsPage.css";

const COMMERCE_ID = "071bc3e6-2688-48e2-a1bd-e6cdf7192e1f";

// ==========================================
// ASSOCIATION AUTOMATIQUE DES PHOTOS
// ==========================================

const IMAGES_PRODUITS: Record<string, string> = {
  "ain saiss": "/produits/ain-saiss.png",
  "merendina": "/produits/merendina.jpg",
  "ciel": "/produits/ciel.webp",
  "dari": "/produits/dari.jpg",
  "vache qui rit": "/produits/vache-qui-rit.webp",
  "lesieur": "/produits/lesieur.webp",
  "centrale": "/produits/centrale.jpg",
  "sidi ali": "/produits/sidi-ali.jpg",
  "sultan": "/produits/sultan.jpg",
  "jaouda": "/produits/jaouda.jpg",
};

function getImageLocale(produit: Produit): string | null {
  const nom = produit.nom_produit
    .toLowerCase()
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]+/g, " ")
    .trim();

  const correspondance = Object.entries(IMAGES_PRODUITS).find(
    ([mot]) => ` ${nom} `.includes(` ${mot} `)
  );

  return correspondance?.[1] ?? null;
}

// Composant permettant de gérer les images indisponibles

function ProduitImage({ produit }: { produit: Produit }) {
  const [imagesEchouees, setImagesEchouees] = useState<string[]>([]);

  const imagesDisponibles = [
    produit.image_url?.trim(),
    getImageLocale(produit),
  ].filter(
    (url): url is string =>
      typeof url === "string" && url.length > 0
  );

  const image = imagesDisponibles.find(
    (url) => !imagesEchouees.includes(url)
  );

  return (
    <div className="produit-image">
      {image ? (
        <img
          key={image}
          src={image}
          alt={produit.nom_produit}
          loading="lazy"
          onError={() =>
            setImagesEchouees((precedentes) => [
              ...precedentes,
              image,
            ])
          }
        />
      ) : (
        <span role="img" aria-label="Image indisponible">
          📦
        </span>
      )}
    </div>
  );
}

// ==========================================
// PAGE GESTION DES PRODUITS
// ==========================================

export default function ProduitsPage() {
  const [produits, setProduits] = useState<Produit[]>([]);
  const [recherche, setRecherche] = useState("");
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState("");

  // Filtres
  const [categorieFiltre, setCategorieFiltre] = useState("Toutes");
  const [statutFiltre, setStatutFiltre] = useState("Tous");
  const [prixMax, setPrixMax] = useState("");

  const [modeAffichage, setModeAffichage] =
    useState<"grille" | "liste">("grille");

  const [pageActuelle, setPageActuelle] = useState(1);

  const produitsParPage = 6;

  // Fenêtres modales
  const [modalOuverte, setModalOuverte] = useState(false);

  const [produitAModifier, setProduitAModifier] =
    useState<Produit | null>(null);

  const [produitAArchiver, setProduitAArchiver] =
    useState<Produit | null>(null);

  // Archivage
  const [archivageEnCours, setArchivageEnCours] = useState(false);
  const [erreurArchivage, setErreurArchivage] = useState("");

  // Actualisation
  const [actualisation, setActualisation] = useState(0);

  function rafraichirProduits() {
    setActualisation((valeur) => valeur + 1);
  }

  // ==========================================
  // ARCHIVAGE DES PRODUITS
  // ==========================================

  async function confirmerArchivage() {
    if (!produitAArchiver || archivageEnCours) return;

    try {
      setArchivageEnCours(true);
      setErreurArchivage("");

      await archiverProduit(
        produitAArchiver.id_produit,
        COMMERCE_ID
      );

      setProduitAArchiver(null);
      rafraichirProduits();

    } catch (err) {
      setErreurArchivage(
        err instanceof Error
          ? err.message
          : "Impossible d'archiver le produit."
      );

    } finally {
      setArchivageEnCours(false);
    }
  }

  // ==========================================
  // CHARGEMENT DEPUIS FASTAPI
  // ==========================================

  useEffect(() => {
    let actif = true;

    getProduits(COMMERCE_ID)
      .then((donnees) => {
        if (actif) {
          setProduits(donnees);
          setErreur("");
        }
      })
      .catch(() => {
        if (actif) {
          setErreur("Impossible de charger les produits.");
        }
      })
      .finally(() => {
        if (actif) setChargement(false);
      });

    return () => {
      actif = false;
    };
  }, [actualisation]);

  // Catégories disponibles

  const categories = [
    "Toutes",
    ...new Set(produits.map((p) => p.categorie)),
  ];

  // ==========================================
  // FILTRAGE DES PRODUITS
  // ==========================================

  const produitsFiltres = produits.filter((p) => {
    const correspondRecherche =
      `${p.nom_produit} ${p.code_produit}`
        .toLowerCase()
        .includes(recherche.toLowerCase());

    const correspondCategorie =
      categorieFiltre === "Toutes" ||
      p.categorie === categorieFiltre;

    const correspondStatut =
      statutFiltre === "Tous" ||
      (statutFiltre === "Actifs" && p.est_actif) ||
      (statutFiltre === "Archivés" && !p.est_actif);

    const correspondPrix =
      prixMax === "" ||
      Number(p.prix_vente) <= Number(prixMax);

    return (
      correspondRecherche &&
      correspondCategorie &&
      correspondStatut &&
      correspondPrix
    );
  });

  // ==========================================
  // PAGINATION
  // ==========================================

  const totalPages = Math.max(
    1,
    Math.ceil(produitsFiltres.length / produitsParPage)
  );

  const pageValide = Math.min(pageActuelle, totalPages);

  const produitsAffiches = produitsFiltres.slice(
    (pageValide - 1) * produitsParPage,
    pageValide * produitsParPage
  );

  function changerPage(page: number) {
    setPageActuelle(
      Math.max(1, Math.min(page, totalPages))
    );
  }

  function reinitialiserFiltres() {
    setRecherche("");
    setCategorieFiltre("Toutes");
    setStatutFiltre("Tous");
    setPrixMax("");
    setPageActuelle(1);
  }

  // ==========================================
  // INTERFACE UTILISATEUR
  // ==========================================

  return (
    <DashboardLayout>
      <div className="produits-page">

        {/* En-tête */}

        <header className="produits-header">
          <div>
            <h1>Gestion des produits</h1>

            <p>
              Consultez et gérez les produits de votre commerce.
            </p>
          </div>

          <button
            type="button"
            className="sj-btn-primary"
            onClick={() => setModalOuverte(true)}
          >
            <Plus size={19} />
            Ajouter un produit
          </button>
        </header>

        {/* Statistiques */}

        <section className="produits-statistiques">
          <div className="statistique">
            <span>Produits au total</span>
            <strong>{produits.length}</strong>
          </div>

          <div className="statistique">
            <span>Produits actifs</span>
            <strong>
              {produits.filter((p) => p.est_actif).length}
            </strong>
          </div>

          <div className="statistique">
            <span>Produits archivés</span>
            <strong>
              {produits.filter((p) => !p.est_actif).length}
            </strong>
          </div>
        </section>

        {/* Recherche */}

        <div className="produits-recherche">
          <Search size={20} className="sj-search-icon" />

          <input
            id="recherche-produits"
            type="text"
            autoComplete="off"
            placeholder="Rechercher par nom ou code..."
            value={recherche}
            onChange={(e) => {
              setRecherche(e.target.value);
              setPageActuelle(1);
            }}
          />

          {recherche && (
            <button
              type="button"
              className="sj-search-clear"
              aria-label="Effacer la recherche"
              onClick={() => {
                setRecherche("");
                setPageActuelle(1);
              }}
            >
              <X size={16} />
            </button>
          )}
        </div>

        {/* Filtres avancés */}

        <section className="sj-filtres">
          <div className="sj-filtres-heading">
            <Filter size={18} />
            <span>Filtres</span>
          </div>

          {/* Filtre catégorie */}

          <div className="sj-filtre">
            <label htmlFor="filtre-categorie">
              Catégorie
            </label>

            <select
              id="filtre-categorie"
              value={categorieFiltre}
              onChange={(e) => {
                setCategorieFiltre(e.target.value);
                setPageActuelle(1);
              }}
            >
              {categories.map((categorie) => (
                <option key={categorie} value={categorie}>
                  {categorie === "Toutes"
                    ? "Toutes les catégories"
                    : categorie}
                </option>
              ))}
            </select>
          </div>

          {/* Filtre statut */}

          <div className="sj-filtre">
            <label htmlFor="filtre-statut">
              Statut
            </label>

            <select
              id="filtre-statut"
              value={statutFiltre}
              onChange={(e) => {
                setStatutFiltre(e.target.value);
                setPageActuelle(1);
              }}
            >
              <option value="Tous">
                Tous les produits
              </option>

              <option value="Actifs">
                Actifs
              </option>

              <option value="Archivés">
                Archivés
              </option>
            </select>
          </div>

          {/* Filtre prix */}

          <div className="sj-filtre">
            <label htmlFor="filtre-prix">
              Prix maximum (MAD)
            </label>

            <input
              id="filtre-prix"
              type="number"
              min="0"
              step="0.01"
              placeholder="Ex : 50"
              value={prixMax}
              onChange={(e) => {
                setPrixMax(e.target.value);
                setPageActuelle(1);
              }}
            />
          </div>

          <button
            type="button"
            className="sj-reset-filtres"
            onClick={reinitialiserFiltres}
          >
            <RotateCcw size={16} />
            Réinitialiser
          </button>
        </section>

        {/* Résultats et mode d'affichage */}

        {!chargement && !erreur && (
          <div className="sj-affichage-toolbar">
            <div className="sj-resultats">
              {produitsFiltres.length} produit(s) trouvé(s)
            </div>

            <div
              className="sj-affichage-boutons"
              role="group"
              aria-label="Mode d'affichage"
            >
              <button
                type="button"
                className={
                  modeAffichage === "grille" ? "selected" : ""
                }
                aria-label="Affichage en grille"
                aria-pressed={modeAffichage === "grille"}
                onClick={() => setModeAffichage("grille")}
              >
                <LayoutGrid size={19} />
              </button>

              <button
                type="button"
                className={
                  modeAffichage === "liste" ? "selected" : ""
                }
                aria-label="Affichage en liste"
                aria-pressed={modeAffichage === "liste"}
                onClick={() => setModeAffichage("liste")}
              >
                <List size={19} />
              </button>
            </div>
          </div>
        )}

        {/* Chargement */}

        {chargement && (
          <p className="sj-message">
            Chargement des produits...
          </p>
        )}

        {/* Erreurs */}

        {erreur && (
          <p role="alert" className="sj-form-error">
            {erreur}
          </p>
        )}

        {/* =====================================
            CATALOGUE DES PRODUITS
            ===================================== */}

        {!chargement && !erreur && (
          <>
            {produitsFiltres.length === 0 ? (
              <p className="sj-message">
                Aucun produit ne correspond aux filtres.
              </p>
            ) : (
              <div
                className={
                  modeAffichage === "grille"
                    ? "produits-grille"
                    : "produits-grille sj-mode-liste"
                }
              >
                {produitsAffiches.map((produit) => (
                  <article
                    className="produit-carte"
                    key={produit.id_produit}
                  >

                    {/* Photo automatique du produit */}

                    <ProduitImage
                      key={`${produit.id_produit}-${produit.nom_produit}-${produit.image_url ?? ""}-${actualisation}`}
                      produit={produit}
                    />

                    {/* Nom et catégorie */}

                    <div className="sj-produit-infos">
                      <h3>{produit.nom_produit}</h3>
                      <p>{produit.categorie}</p>
                    </div>

                    {/* Actions */}

                    <div className="sj-produit-actions">
                      {produit.est_actif && (
                        <button
                          type="button"
                          className="sj-btn-modifier"
                          onClick={() =>
                            setProduitAModifier(produit)
                          }
                        >
                          <Pencil size={16} />
                          Modifier
                        </button>
                      )}

                      {produit.est_actif && (
                        <button
                          type="button"
                          className="sj-btn-archiver"
                          onClick={() => {
                            setProduitAArchiver(produit);
                            setErreurArchivage("");
                          }}
                        >
                          <Archive size={16} />
                          Archiver
                        </button>
                      )}
                    </div>

                    {/* Prix et statut */}

                    <div className="produit-bas">
                      <strong>
                        {Number(produit.prix_vente).toFixed(2)} MAD
                      </strong>

                      <span
                        className={
                          produit.est_actif
                            ? "sj-statut-actif"
                            : "sj-statut-inactif"
                        }
                      >
                        {produit.est_actif
                          ? "Actif"
                          : "Inactif"}
                      </span>
                    </div>
                  </article>
                ))}
              </div>
            )}
          </>
        )}

        {/* Pagination */}

        {!chargement && !erreur && totalPages > 1 && (
          <nav
            className="sj-pagination"
            aria-label="Pagination des produits"
          >
            <button
              type="button"
              disabled={pageValide === 1}
              onClick={() => changerPage(pageValide - 1)}
            >
              <ChevronLeft size={18} />
              Précédent
            </button>

            <span>
              Page {pageValide} sur {totalPages}
            </span>

            <button
              type="button"
              disabled={pageValide === totalPages}
              onClick={() => changerPage(pageValide + 1)}
            >
              Suivant
              <ChevronRight size={18} />
            </button>
          </nav>
        )}
      </div>

      {/* Fenêtre Ajouter */}

      <AjouterProduitModal
        ouvert={modalOuverte}
        fermer={() => setModalOuverte(false)}
        apresAjout={rafraichirProduits}
        idCommerce={COMMERCE_ID}
      />

      {/* Fenêtre Modifier */}

      <ModifierProduitModal
        produit={produitAModifier}
        idCommerce={COMMERCE_ID}
        fermer={() => setProduitAModifier(null)}
        apresModification={rafraichirProduits}
      />

      {/* Confirmation d'archivage */}

      {produitAArchiver && (
        <div className="sj-modal-overlay">
          <div
            className="sj-modal sj-confirm-modal"
            role="alertdialog"
            aria-modal="true"
            aria-labelledby="sj-archive-title"
            aria-describedby="sj-archive-description"
          >
            <div className="sj-confirm-icon">
              <Archive size={28} />
            </div>

            <h2 id="sj-archive-title">
              Archiver ce produit ?
            </h2>

            <p id="sj-archive-description">
              Voulez-vous vraiment archiver{" "}
              <strong>
                {produitAArchiver.nom_produit}
              </strong>{" "}
              ?
            </p>

            <p className="sj-confirm-info">
              Le produit sera désactivé, mais restera
              enregistré dans la base de données.
            </p>

            {erreurArchivage && (
              <p className="sj-form-error" role="alert">
                {erreurArchivage}
              </p>
            )}

            <div className="sj-modal-actions">
              <button
                type="button"
                className="sj-btn-cancel"
                disabled={archivageEnCours}
                onClick={() => setProduitAArchiver(null)}
              >
                Annuler
              </button>

              <button
                type="button"
                className="sj-btn-danger"
                disabled={archivageEnCours}
                onClick={confirmerArchivage}
              >
                <Archive size={17} />

                {archivageEnCours
                  ? "Archivage..."
                  : "Confirmer l'archivage"}
              </button>
            </div>
          </div>
        </div>
      )}
    </DashboardLayout>
  );
}

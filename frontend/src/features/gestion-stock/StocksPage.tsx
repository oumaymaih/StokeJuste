
import { useEffect, useState, useMemo } from "react";
import {
  Search,
  X,
  Filter,
  RotateCcw,
  AlertTriangle,
  CalendarClock,
  Package,
  CheckCircle2,
  RefreshCw,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";

import Sidebar from "../../app/components/Sidebar";

import {
  getProduitsAvecStock,
  getStatutStock,
  echeance,
  getMouvements,
  type LotStock,
  type Mouvement,
  type StockProduit,
  type StatutStock,
} from "./stocksApi";

import "./StocksPage.css";

const COMMERCE_ID = "071bc3e6-2688-48e2-a1bd-e6cdf7192e1f";
const PRODUITS_PAR_PAGE = 10;

// ==============================
// FORMATAGE
// ==============================

function formaterDate(d: string | null): string {
  if (!d) return "—";

  const date = new Date(d);

  if (Number.isNaN(date.getTime())) {
    return "—";
  }

  return date.toLocaleDateString("fr-FR", {
    day: "2-digit",
    month: "short",
    year: "numeric",
  });
}

// ==============================
// BADGES
// ==============================

function badgeStatut(statut: StatutStock) {
  switch (statut) {
    case "rupture":
      return (
        <span className="sj-badge sj-badge-rupture">
          <AlertTriangle size={13} />
          Rupture
        </span>
      );

    case "risque":
      return (
        <span className="sj-badge sj-badge-risque">
          <AlertTriangle size={13} />
          Risque de rupture
        </span>
      );

    case "peremption":
      return (
        <span className="sj-badge sj-badge-peremption">
          <CalendarClock size={13} />
          Proche péremption
        </span>
      );

    default:
      return (
        <span className="sj-badge sj-badge-ok">
          <CheckCircle2 size={13} />
          En stock
        </span>
      );
  }
}

function badgeCategorie(cat: string) {
  return <span className="sj-badge-categorie">{cat}</span>;
}

// ==============================
// DETAIL LOT
// ==============================

function DetailLot({ lot }: { lot: LotStock }) {
  const [mouvements, setMouvements] =
    useState<Mouvement[] | null>(null);

  const [erreur, setErreur] = useState(false);
  const [chargementMouvements, setChargementMouvements] =
    useState(false);

  async function chargerMouvements() {
    if (mouvements !== null || chargementMouvements) {
      return;
    }

    setErreur(false);
    setChargementMouvements(true);

    try {
      const data = await getMouvements(lot.id_lot);
      setMouvements(data);
    } catch (error) {
      console.error(
        "Erreur chargement mouvements du lot :",
        lot.id_lot,
        error
      );

      setErreur(true);
    } finally {
      setChargementMouvements(false);
    }
  }

  return (
    <details
      onToggle={(e) => {
        if (e.currentTarget.open) {
          void chargerMouvements();
        }
      }}
    >
      <summary>{lot.numero_lot}</summary>

      <p>
        Réception du {formaterDate(lot.date_reception)} ·
        Quantité reçue : {lot.quantite_recue} ·
        Quantité restante : {lot.quantite_restante}
      </p>

      <p>
        Péremption : {formaterDate(lot.date_peremption)}
      </p>

      <strong>Mouvements</strong>

      {erreur ? (
        <p role="alert">Mouvements indisponibles.</p>
      ) : chargementMouvements ? (
        <p>Chargement des mouvements…</p>
      ) : mouvements === null ? (
        <p>Ouvrez le lot pour consulter ses mouvements.</p>
      ) : mouvements.length === 0 ? (
        <p>Aucun mouvement.</p>
      ) : (
        mouvements.map((m) => (
          <p key={m.id_mouvement}>
            {formaterDate(m.date_mouvement)} ·
            {m.type_mouvement} ·
            {m.variation_quantite > 0 ? "+" : ""}
            {m.variation_quantite} ·
            {m.motif ?? ""}
          </p>
        ))
      )}
    </details>
  );
}

// ==============================
// PAGE STOCKS
// ==============================

export default function StocksPage() {
  const [produits, setProduits] = useState<StockProduit[]>([]);
  const [chargement, setChargement] = useState(true);
  const [erreur, setErreur] = useState("");
  const [actualisation, setActualisation] = useState(0);

  // Filtres
  const [recherche, setRecherche] = useState("");
  const [categorieFiltre, setCategorieFiltre] =
    useState("Toutes");

  const [ongletStatut, setOngletStatut] = useState<
    "tous" | "perime" | StatutStock
  >("tous");

  const [pageActuelle, setPageActuelle] = useState(1);

  // ==============================
  // CHARGEMENT
  // ==============================

  useEffect(() => {
    let actif = true;

    setChargement(true);
    setErreur("");

    async function chargerStocks() {
      try {
        console.log(
          "Chargement stocks pour commerce :",
          COMMERCE_ID
        );

        const data = await getProduitsAvecStock(COMMERCE_ID);

        if (actif) {
          setProduits(data);
          console.log("Stocks chargés avec succès :", data);
        }
      } catch (error) {
        console.error(
          "Erreur chargement gestion de stock :",
          error
        );

        if (actif) {
          setErreur(
            error instanceof Error
              ? error.message
              : "Impossible de charger les stocks."
          );
        }
      } finally {
        if (actif) {
          setChargement(false);
        }
      }
    }

    void chargerStocks();

    return () => {
      actif = false;
    };
  }, [actualisation]);

  // ==============================
  // STATISTIQUES
  // ==============================

  const stats = useMemo(
    () => ({
      total: produits.length,

      enStock: produits.filter(
        (p) => p.quantite_totale > 0
      ).length,

      risque: produits.filter(
        (p) => getStatutStock(p) === "risque"
      ).length,

      rupture: produits.filter(
        (p) => getStatutStock(p) === "rupture"
      ).length,

      peremption: produits.filter((p) =>
        p.lots.some(
          (l) =>
            l.quantite_restante > 0 &&
            echeance(l.date_peremption) === "peremption"
        )
      ).length,
    }),
    [produits]
  );

  // ==============================
  // CATEGORIES
  // ==============================

  const categories = useMemo(
    () => [
      "Toutes",
      ...new Set(produits.map((p) => p.categorie)),
    ],
    [produits]
  );

  // ==============================
  // FILTRAGE
  // ==============================

  const produitsFiltres = useMemo(() => {
    return produits.filter((p) => {
      const statut = getStatutStock(p);

      const matchRecherche =
        recherche === "" ||
        `${p.nom_produit} ${p.code_produit} ${p.categorie}`
          .toLowerCase()
          .includes(recherche.toLowerCase());

      const matchCategorie =
        categorieFiltre === "Toutes" ||
        p.categorie === categorieFiltre;

      const matchStatut =
        ongletStatut === "tous" ||
        (
          ongletStatut === "ok"
            ? p.quantite_totale > 0
            : ongletStatut === "peremption" ||
                ongletStatut === "perime"
              ? p.lots.some(
                  (l) =>
                    l.quantite_restante > 0 &&
                    echeance(l.date_peremption) ===
                      ongletStatut
                )
              : statut === ongletStatut
        );

      return (
        matchRecherche &&
        matchCategorie &&
        matchStatut
      );
    });
  }, [
    produits,
    recherche,
    categorieFiltre,
    ongletStatut,
  ]);

  // ==============================
  // PAGINATION
  // ==============================

  const totalPages = Math.max(
    1,
    Math.ceil(
      produitsFiltres.length / PRODUITS_PAR_PAGE
    )
  );

  const pageValide = Math.min(
    pageActuelle,
    totalPages
  );

  const produitsAffiches = produitsFiltres.slice(
    (pageValide - 1) * PRODUITS_PAR_PAGE,
    pageValide * PRODUITS_PAR_PAGE
  );

  // ==============================
  // ACTIONS FILTRES
  // ==============================

  function changerOnglet(
    onglet: typeof ongletStatut
  ) {
    setOngletStatut(onglet);
    setPageActuelle(1);
  }

  function reinitialiser() {
    setRecherche("");
    setCategorieFiltre("Toutes");
    setOngletStatut("tous");
    setPageActuelle(1);
  }

  // ==============================
  // AFFICHAGE
  // ==============================

  return (
    <div className="sj-layout">
      <Sidebar />

      <main className="sj-main">
        <div className="stocks-page">

          {/* EN-TETE */}
          <header className="stocks-header">
            <div className="stocks-header-text">
              <h1>Gestion du stock</h1>

              <p>
                Suivez vos quantités, anticipez les ruptures
                et les dates de péremption.
              </p>
            </div>

            <button
              type="button"
              className="sj-btn-primary"
              onClick={() =>
                setActualisation((v) => v + 1)
              }
              disabled={chargement}
              title="Actualiser"
            >
              <RefreshCw size={17} />
              Actualiser
            </button>
          </header>

          {/* STATISTIQUES */}
          {!chargement && !erreur && (
            <section className="stocks-stats">
              <div className="stocks-stat stocks-stat-rupture">
                <AlertTriangle size={26} />

                <div>
                  <strong>
                    {stats.rupture + stats.risque}
                  </strong>

                  <span>En rupture ou au seuil</span>
                </div>
              </div>

              <div className="stocks-stat stocks-stat-peremption">
                <CalendarClock size={26} />

                <div>
                  <strong>{stats.peremption}</strong>
                  <span>Proches de la péremption</span>
                </div>
              </div>

              <div className="stocks-stat stocks-stat-total">
                <Package size={26} />

                <div>
                  <strong>{stats.total}</strong>
                  <span>Produits au total</span>
                </div>
              </div>

              <div className="stocks-stat stocks-stat-ok">
                <CheckCircle2 size={26} />

                <div>
                  <strong>{stats.enStock}</strong>
                  <span>En stock</span>
                </div>
              </div>
            </section>
          )}

          {/* RECHERCHE ET FILTRES */}
          <div className="stocks-filtres-bar">

            {/* RECHERCHE */}
            <div className="produits-recherche stocks-recherche">
              <Search
                size={18}
                className="sj-search-icon"
              />

              <input
                type="text"
                autoComplete="off"
                placeholder="Rechercher un produit (nom, code...)"
                value={recherche}
                onChange={(e) => {
                  setRecherche(e.target.value);
                  setPageActuelle(1);
                }}
              />

              {recherche && (
                <button
                  type="button"
                  aria-label="Effacer la recherche"
                  className="sj-search-clear"
                  onClick={() => {
                    setRecherche("");
                    setPageActuelle(1);
                  }}
                >
                  <X size={15} />
                </button>
              )}
            </div>

            {/* CATEGORIE */}
            <div className="sj-filtre stocks-filtre-select">
              <Filter size={15} />

              <select
                aria-label="Catégorie"
                value={categorieFiltre}
                onChange={(e) => {
                  setCategorieFiltre(e.target.value);
                  setPageActuelle(1);
                }}
              >
                {categories.map((categorie) => (
                  <option
                    key={categorie}
                    value={categorie}
                  >
                    {categorie === "Toutes"
                      ? "Toutes les catégories"
                      : categorie}
                  </option>
                ))}
              </select>
            </div>

            {/* REINITIALISER */}
            <button
              type="button"
              className="sj-reset-filtres"
              onClick={reinitialiser}
            >
              <RotateCcw size={15} />
              Réinitialiser
            </button>
          </div>

          {/* ONGLETS STATUT */}
          {!chargement && !erreur && (
            <div className="stocks-onglets">
              {(
                [
                  {
                    key: "tous",
                    label: `Tous les produits (${stats.total})`,
                  },
                  {
                    key: "risque",
                    label: `Risque de rupture (${stats.risque})`,
                    icon: <AlertTriangle size={14} />,
                  },
                  {
                    key: "rupture",
                    label: `Rupture (${stats.rupture})`,
                    icon: <AlertTriangle size={14} />,
                  },
                  {
                    key: "peremption",
                    label: `Proches péremption (${stats.peremption})`,
                    icon: <CalendarClock size={14} />,
                  },
                  {
                    key: "perime",
                    label: "Lots périmés",
                  },
                  {
                    key: "ok",
                    label: `En stock (${stats.enStock})`,
                    icon: <CheckCircle2 size={14} />,
                  },
                ] as {
                  key: typeof ongletStatut;
                  label: string;
                  icon?: React.ReactNode;
                }[]
              ).map(({ key, label, icon }) => (
                <button
                  key={key}
                  type="button"
                  className={`stocks-onglet stocks-onglet-${key} ${
                    ongletStatut === key ? "actif" : ""
                  }`}
                  aria-pressed={ongletStatut === key}
                  onClick={() => changerOnglet(key)}
                >
                  {icon}
                  {label}
                </button>
              ))}
            </div>
          )}

          {/* CHARGEMENT */}
          {chargement && (
            <p className="sj-message">
              Chargement des stocks...
            </p>
          )}

          {/* ERREUR */}
          {erreur && (
            <div className="sj-form-error" role="alert">
              <p>{erreur}</p>

              <button
                type="button"
                onClick={() =>
                  setActualisation((v) => v + 1)
                }
              >
                Réessayer
              </button>
            </div>
          )}

          {/* TABLEAU */}
          {!chargement && !erreur && (
            <>
              <div className="stocks-table-wrapper">
                <table className="stocks-table">
                  <thead>
                    <tr>
                      <th>Produit</th>
                      <th>Catégorie</th>
                      <th>Quantité disponible</th>
                      <th>Statut</th>
                      <th>Date de péremption</th>
                      <th>N° lot</th>
                    </tr>
                  </thead>

                  <tbody>
                    {produitsAffiches.length === 0 ? (
                      <tr>
                        <td colSpan={6}>
                          <p className="sj-message">
                            Aucun produit ne correspond aux filtres.
                          </p>
                        </td>
                      </tr>
                    ) : (
                      produitsAffiches.map((produit) => {
                        const statut =
                          getStatutStock(produit);

                        return (
                          <tr
                            key={produit.id_produit}
                            className={`stocks-row stocks-row-${statut}`}
                          >
                            {/* PRODUIT */}
                            <td className="stocks-col-produit">
                              <div className="stocks-produit-thumb">
                                {produit.image_url ? (
                                  <img
                                    src={produit.image_url}
                                    alt={produit.nom_produit}
                                  />
                                ) : (
                                  <span>📦</span>
                                )}
                              </div>

                              <div>
                                <strong>
                                  {produit.nom_produit}
                                </strong>

                                <small>
                                  {produit.code_produit}
                                </small>
                              </div>
                            </td>

                            {/* CATEGORIE */}
                            <td>
                              {badgeCategorie(
                                produit.categorie
                              )}
                            </td>

                            {/* QUANTITE */}
                            <td>
                              <span
                                className={`stocks-quantite stocks-quantite-${statut}`}
                              >
                                {produit.quantite_totale} unité
                                {produit.quantite_totale !== 1
                                  ? "s"
                                  : ""}
                              </span>

                              {produit.seuil_minimal > 0 && (
                                <small className="stocks-seuil">
                                  Seuil :{" "}
                                  {produit.seuil_minimal}
                                </small>
                              )}
                            </td>

                            {/* STATUT */}
                            <td>{badgeStatut(statut)}</td>

                            {/* PEREMPTION */}
                            <td className="stocks-col-date">
                              {formaterDate(
                                produit.date_peremption_proche
                              )}

                              <small>
                                {
                                  ({
                                    perime: "Périmé",
                                    peremption: "Sous 30 jours",
                                    "": "",
                                  })[
                                    echeance(
                                      produit.date_peremption_proche
                                    )
                                  ]
                                }
                              </small>
                            </td>

                            {/* LOTS */}
                            <td className="stocks-col-lots">
                              {produit.lots.length === 0 ? (
                                <span className="stocks-aucun-lot">
                                  Aucun lot
                                </span>
                              ) : (
                                produit.lots.map((lot) => (
                                  <DetailLot
                                    key={lot.id_lot}
                                    lot={lot}
                                  />
                                ))
                              )}
                            </td>
                          </tr>
                        );
                      })
                    )}
                  </tbody>
                </table>
              </div>

              {/* PAGINATION */}
              {totalPages > 1 && (
                <nav
                  className="sj-pagination"
                  aria-label="Pagination des stocks"
                >
                  <button
                    type="button"
                    disabled={pageValide === 1}
                    onClick={() =>
                      setPageActuelle(pageValide - 1)
                    }
                  >
                    <ChevronLeft size={16} />
                    Précédent
                  </button>

                  <span>
                    Page {pageValide} sur {totalPages} —{" "}
                    {produitsFiltres.length} produit(s)
                  </span>

                  <button
                    type="button"
                    disabled={pageValide === totalPages}
                    onClick={() =>
                      setPageActuelle(pageValide + 1)
                    }
                  >
                    Suivant
                    <ChevronRight size={16} />
                  </button>
                </nav>
              )}
            </>
          )}
        </div>
      </main>
    </div>
  );
}

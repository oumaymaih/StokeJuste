
import { useEffect, useState, Fragment } from "react";
import {
  RefreshCw,
  ReceiptText,
  CircleCheck,
  Wallet,
  CircleX,
} from "lucide-react";

import Sidebar from "../../app/components/Sidebar";
import { getProduits } from "../gestion-produits/produitsApi";
import "./VentesPage.css";

interface Ligne {
  id_ligne: string;
  id_produit: string;
  id_lot: string;
  quantite: number;
  prix_unitaire: string | number;
  sous_total: string | number;
}

interface Vente {
  id_vente: string;
  date_vente: string;
  montant_total: string | number;
  statut: string;
  lignes: Ligne[];
}

const commerce = "071bc3e6-2688-48e2-a1bd-e6cdf7192e1f";

const API_URL = (
  import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000"
)
  .replace(/\/+$/, "")
  .replace(/\/api$/, "");

const API_VENTES = `${API_URL}/api/ventes/`;

const montant = new Intl.NumberFormat("fr-MA", {
  style: "currency",
  currency: "MAD",
  currencyDisplay: "code",
});

const dateHeure = new Intl.DateTimeFormat("fr-FR", {
  dateStyle: "short",
  timeStyle: "short",
});

function jourLocal(valeur: string) {
  const d = new Date(valeur);

  return [
    d.getFullYear(),
    String(d.getMonth() + 1).padStart(2, "0"),
    String(d.getDate()).padStart(2, "0"),
  ].join("-");
}

function libelle(statut: string) {
  const labels: Record<string, string> = {
    VALIDEE: "Validée",
    ANNULEE: "Annulée",
  };

  return labels[statut] ?? statut;
}

export default function VentesPage() {
  const [ventes, setVentes] = useState<Vente[]>([]);
  const [noms, setNoms] = useState<Record<string, string>>({});
  const [etat, setEtat] = useState<
    "chargement" | "pret" | "erreur"
  >("chargement");

  const [revision, actualiser] = useState(0);
  const [recherche, chercher] = useState("");
  const [date, choisirDate] = useState("");
  const [statut, choisirStatut] = useState("");
  const [page, setPage] = useState(1);
  const [detail, ouvrir] = useState<string | null>(null);

  useEffect(() => {
    const controller = new AbortController();

    async function chargerVentes() {
      try {
        const url = `${API_VENTES}?id_commerce=${encodeURIComponent(
          commerce
        )}`;

        console.log("Chargement ventes :", url);

        const response = await fetch(url, {
          signal: controller.signal,
        });

        if (!response.ok) {
          const erreur = await response.text();

          console.error(
            "Erreur API ventes :",
            response.status,
            erreur
          );

          throw new Error("Impossible de charger les ventes.");
        }

        const data: Vente[] = await response.json();

        if (!controller.signal.aborted) {
          setVentes(data);
          setEtat("pret");
        }
      } catch (error) {
        if (!controller.signal.aborted) {
          console.error("Chargement ventes échoué :", error);
          setEtat("erreur");
        }
      }
    }

    async function chargerNomsProduits() {
      try {
        const produits = await getProduits(commerce);

        if (!controller.signal.aborted) {
          const correspondances = Object.fromEntries(
            produits.map((produit) => [
              produit.id_produit,
              produit.nom_produit,
            ])
          );

          setNoms(correspondances);
        }
      } catch (error) {
        console.error("Chargement des noms produits échoué :", error);
      }
    }

    void chargerVentes();
    void chargerNomsProduits();

    return () => controller.abort();
  }, [revision]);

  const validees = ventes.filter(
    (vente) => vente.statut === "VALIDEE"
  );

  const total =
    validees.reduce(
      (somme, vente) =>
        somme + Math.round(Number(vente.montant_total) * 100),
      0
    ) / 100;

  const resultats = ventes.filter((vente) => {
    const correspondRecherche = vente.id_vente
      .toLowerCase()
      .includes(recherche.trim().toLowerCase());

    const correspondDate =
      !date || jourLocal(vente.date_vente) === date;

    const correspondStatut =
      !statut || vente.statut === statut;

    return (
      correspondRecherche &&
      correspondDate &&
      correspondStatut
    );
  });

  const pages = Math.max(
    1,
    Math.ceil(resultats.length / 10)
  );

  const actuelle = Math.min(page, pages);

  function reset() {
    chercher("");
    choisirDate("");
    choisirStatut("");
    setPage(1);
  }

  return (
    <div className="sj-layout">
      <Sidebar />

      <main className="sj-main">
        <div className="ventes-page">
          <header>
            <div>
              <h1>Gestion des ventes</h1>
              <p>
                Consultez vos transactions et les articles
                de chaque vente.
              </p>
            </div>

            <button
              className="sj-btn-primary"
              disabled={etat === "chargement"}
              onClick={() => {
                setEtat("chargement");
                actualiser((n) => n + 1);
              }}
            >
              <RefreshCw size={16} />
              Actualiser
            </button>
          </header>

          {etat === "chargement" && (
            <p role="status">Chargement des ventes…</p>
          )}

          {etat === "erreur" && (
            <p className="sj-form-error" role="alert">
              Impossible de charger les ventes.
              Réessayez avec Actualiser.
            </p>
          )}

          {etat === "pret" && (
            <>
              <section
                className="ventes-stats"
                aria-label="Synthèse des ventes"
              >
                {[
                  {
                    label: "Ventes au total",
                    value: ventes.length,
                    icon: ReceiptText,
                  },
                  {
                    label: "Montant validé",
                    value: montant.format(total),
                    icon: Wallet,
                  },
                  {
                    label: "Ventes validées",
                    value: validees.length,
                    icon: CircleCheck,
                  },
                  {
                    label: "Ventes annulées",
                    value: ventes.filter(
                      (v) => v.statut === "ANNULEE"
                    ).length,
                    icon: CircleX,
                  },
                ].map(({ label, value, icon: Icon }) => (
                  <div key={label}>
                    <Icon size={20} />
                    <span>{label}</span>
                    <strong>{value}</strong>
                  </div>
                ))}
              </section>

              <section className="ventes-panel">
                <h2>Historique des ventes</h2>

                <div className="ventes-filtres">
                  <label>
                    Identifiant de vente
                    <input
                      type="search"
                      placeholder="Rechercher une vente"
                      value={recherche}
                      onChange={(e) => {
                        chercher(e.target.value);
                        setPage(1);
                      }}
                    />
                  </label>

                  <label>
                    Date de vente
                    <input
                      type="date"
                      value={date}
                      onChange={(e) => {
                        choisirDate(e.target.value);
                        setPage(1);
                      }}
                    />
                  </label>

                  <label>
                    Statut
                    <select
                      value={statut}
                      onChange={(e) => {
                        choisirStatut(e.target.value);
                        setPage(1);
                      }}
                    >
                      <option value="">Tous les statuts</option>

                      {Array.from(
                        new Set(ventes.map((v) => v.statut))
                      ).map((s) => (
                        <option key={s} value={s}>
                          {libelle(s)}
                        </option>
                      ))}
                    </select>
                  </label>

                  <button onClick={reset}>
                    Réinitialiser
                  </button>
                </div>

                {resultats.length === 0 ? (
                  <div className="ventes-vide">
                    <ReceiptText />
                    <p>
                      {ventes.length
                        ? "Aucune vente ne correspond aux filtres."
                        : "Aucune vente enregistrée pour ce commerce."}
                    </p>
                  </div>
                ) : (
                  <div className="ventes-scroll">
                    <table>
                      <thead>
                        <tr>
                          {[
                            "Identifiant",
                            "Date",
                            "Statut",
                            "Articles",
                            "Montant",
                            "Détail",
                          ].map((titre) => (
                            <th key={titre}>{titre}</th>
                          ))}
                        </tr>
                      </thead>

                      <tbody>
                        {resultats
                          .slice(
                            (actuelle - 1) * 10,
                            actuelle * 10
                          )
                          .map((vente) => (
                            <Fragment key={vente.id_vente}>
                              <tr>
                                <td>
                                  <code title={vente.id_vente}>
                                    {vente.id_vente.slice(0, 8)}
                                  </code>
                                </td>

                                <td>
                                  {dateHeure.format(
                                    new Date(vente.date_vente)
                                  )}
                                </td>

                                <td>
                                  <span
                                    className={
                                      vente.statut === "VALIDEE"
                                        ? "vente-validee"
                                        : "vente-statut"
                                    }
                                  >
                                    {libelle(vente.statut)}
                                  </span>
                                </td>

                                <td>
                                  {vente.lignes.reduce(
                                    (somme, ligne) =>
                                      somme + ligne.quantite,
                                    0
                                  )}
                                </td>

                                <td>
                                  {montant.format(
                                    Number(vente.montant_total)
                                  )}
                                </td>

                                <td>
                                  <button
                                    aria-expanded={
                                      detail === vente.id_vente
                                    }
                                    onClick={() =>
                                      ouvrir(
                                        detail === vente.id_vente
                                          ? null
                                          : vente.id_vente
                                      )
                                    }
                                  >
                                    {detail === vente.id_vente
                                      ? "Fermer"
                                      : "Voir le détail"}
                                  </button>
                                </td>
                              </tr>

                              {detail === vente.id_vente && (
                                <tr>
                                  <td colSpan={6}>
                                    <strong>
                                      Vente {vente.id_vente}
                                    </strong>

                                    <table aria-label="Articles de la vente">
                                      <thead>
                                        <tr>
                                          {[
                                            "Produit",
                                            "Lot",
                                            "Quantité",
                                            "Prix unitaire",
                                            "Sous-total",
                                          ].map((titre) => (
                                            <th key={titre}>
                                              {titre}
                                            </th>
                                          ))}
                                        </tr>
                                      </thead>

                                      <tbody>
                                        {vente.lignes.map(
                                          (ligne) => (
                                            <tr
                                              key={ligne.id_ligne}
                                            >
                                              <td>
                                                {noms[
                                                  ligne.id_produit
                                                ] ??
                                                  ligne.id_produit}
                                              </td>

                                              <td>
                                                {ligne.id_lot}
                                              </td>

                                              <td>
                                                {ligne.quantite}
                                              </td>

                                              <td>
                                                {montant.format(
                                                  Number(
                                                    ligne.prix_unitaire
                                                  )
                                                )}
                                              </td>

                                              <td>
                                                {montant.format(
                                                  Number(
                                                    ligne.sous_total
                                                  )
                                                )}
                                              </td>
                                            </tr>
                                          )
                                        )}
                                      </tbody>
                                    </table>
                                  </td>
                                </tr>
                              )}
                            </Fragment>
                          ))}
                      </tbody>
                    </table>
                  </div>
                )}

                {pages > 1 && (
                  <nav
                    className="sj-pagination"
                    aria-label="Pagination des ventes"
                  >
                    <button
                      disabled={actuelle === 1}
                      onClick={() => setPage(actuelle - 1)}
                    >
                      Précédent
                    </button>

                    <span>
                      {actuelle} sur {pages}
                    </span>

                    <button
                      disabled={actuelle === pages}
                      onClick={() => setPage(actuelle + 1)}
                    >
                      Suivant
                    </button>
                  </nav>
                )}
              </section>
            </>
          )}
        </div>
      </main>
    </div>
  );
}


from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.produit import Produit
from app.features.gestion_produits.service import lister_produits


def serialiser_produit(produit: Produit) -> dict:
    """Préparer les informations destinées à l'assistant."""

    return {
        "id_produit": str(produit.id_produit),
        "code_produit": produit.code_produit,
        "nom_produit": produit.nom_produit,
        "categorie": produit.categorie,
        "marque": produit.marque,
        "prix_vente": float(produit.prix_vente),
        "seuil_minimal": produit.seuil_minimal,
        "est_perissable": produit.est_perissable,
        "est_actif": produit.est_actif,
    }


def rechercher_produits(
    db: Session,
    id_commerce: UUID,
    recherche: str | None = None,
    categorie: str | None = None,
    est_perissable: bool | None = None,
    limite: int = 30,
) -> list[dict]:

    # Réutilisation du service existant
    produits = lister_produits(
        db=db,
        id_commerce=id_commerce,
        inclure_archives=False,
    )

    # Filtrage par nom, code ou marque
    if recherche and recherche.strip():
        terme = recherche.strip().casefold()

        produits = [
            p for p in produits
            if terme in p.nom_produit.casefold()
            or terme in p.code_produit.casefold()
            or terme in (p.marque or "").casefold()
        ]

    # Filtrage par catégorie
    if categorie and categorie.strip():
        terme = categorie.strip().casefold()

        produits = [
            p for p in produits
            if terme in p.categorie.casefold()
        ]

    # Filtrage des produits périssables
    if est_perissable is not None:
        produits = [
            p for p in produits
            if p.est_perissable == est_perissable
        ]

    produits.sort(
        key=lambda p: p.nom_produit.casefold()
    )

    limite = max(1, min(limite, 100))

    return [
        serialiser_produit(p)
        for p in produits[:limite]
    ]


def obtenir_produit(
    db: Session,
    id_commerce: UUID,
    id_produit: UUID,
) -> dict | None:

    requete = select(Produit).where(
        Produit.id_produit == id_produit,
        Produit.id_commerce == id_commerce,
        Produit.est_actif.is_(True),
    )

    produit = db.scalar(requete)

    if produit is None:
        return None

    return serialiser_produit(produit)

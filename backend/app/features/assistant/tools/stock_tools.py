
from uuid import UUID
from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.produit import Produit
from app.models.lot_stock import LotStock


def date_actuelle() -> date:
    """Date locale du commerce au Maroc."""
    return datetime.now(
        ZoneInfo("Africa/Casablanca")
    ).date()


def serialiser_lot(
    lot: LotStock,
    produit: Produit,
    aujourd_hui: date,
) -> dict:
    """Préparer les informations du lot pour l'assistant."""

    jours_restants = None

    if lot.date_peremption is not None:
        jours_restants = (
            lot.date_peremption - aujourd_hui
        ).days

    valeur_stock = (
        Decimal(str(produit.prix_vente))
        * lot.quantite_restante
    )

    return {
        "id_lot": str(lot.id_lot),
        "id_produit": str(produit.id_produit),
        "numero_lot": lot.numero_lot,
        "nom_produit": produit.nom_produit,
        "categorie": produit.categorie,
        "est_perissable": produit.est_perissable,
        "est_actif": produit.est_actif,
        "prix_vente": float(produit.prix_vente),
        "quantite_recue": lot.quantite_recue,
        "quantite_restante": lot.quantite_restante,
        "date_production": (
            lot.date_production.isoformat()
            if lot.date_production else None
        ),
        "date_reception": lot.date_reception.isoformat(),
        "date_peremption": (
            lot.date_peremption.isoformat()
            if lot.date_peremption else None
        ),
        "jours_restants": jours_restants,
        "valeur_stock_mad": float(valeur_stock),
    }


def requete_lots(id_commerce: UUID):
    """Requête commune avec filtrage obligatoire par commerce."""

    return (
        select(LotStock, Produit)
        .join(
            Produit,
            LotStock.id_produit == Produit.id_produit,
        )
        .where(Produit.id_commerce == id_commerce)
    )


def rechercher_lots(
    db: Session,
    id_commerce: UUID,
    id_produit: UUID | None = None,
    uniquement_disponibles: bool = True,
    limite: int = 100,
) -> list[dict]:
    """Consulter les lots du commerce."""

    limite = max(1, min(limite, 500))
    aujourd_hui = date_actuelle()

    requete = requete_lots(id_commerce)

    if id_produit is not None:
        requete = requete.where(
            LotStock.id_produit == id_produit
        )

    if uniquement_disponibles:
        requete = requete.where(
            LotStock.quantite_restante > 0
        )

    requete = requete.order_by(
        LotStock.date_peremption.asc().nulls_last(),
        LotStock.date_reception.asc(),
        LotStock.id_lot.asc(),
    ).limit(limite)

    resultats = db.execute(requete).all()

    return [
        serialiser_lot(lot, produit, aujourd_hui)
        for lot, produit in resultats
    ]


def obtenir_lot(
    db: Session,
    id_commerce: UUID,
    id_lot: UUID,
) -> dict | None:
    """Récupérer les détails d'un lot du commerce."""

    requete = requete_lots(id_commerce).where(
        LotStock.id_lot == id_lot
    )

    resultat = db.execute(requete).first()

    if resultat is None:
        return None

    lot, produit = resultat

    return serialiser_lot(
        lot, produit, date_actuelle()
    )


def rechercher_lots_a_risque(
    db: Session,
    id_commerce: UUID,
    jours: int = 7,
    inclure_perimes: bool = True,
    limite: int = 100,
) -> list[dict]:
    """
    Identifier les lots non épuisés dont la date
    de péremption est proche ou dépassée.
    """

    jours = max(0, min(jours, 90))
    limite = max(1, min(limite, 500))

    aujourd_hui = date_actuelle()
    date_limite = aujourd_hui + timedelta(days=jours)

    requete = requete_lots(id_commerce).where(
        LotStock.quantite_restante > 0,
        LotStock.date_peremption.is_not(None),
        LotStock.date_peremption <= date_limite,
    )

    if not inclure_perimes:
        requete = requete.where(
            LotStock.date_peremption >= aujourd_hui
        )

    requete = requete.order_by(
        LotStock.date_peremption.asc(),
        LotStock.date_reception.asc(),
        LotStock.id_lot.asc(),
    ).limit(limite)

    resultats = db.execute(requete).all()

    return [
        serialiser_lot(lot, produit, aujourd_hui)
        for lot, produit in resultats
    ]

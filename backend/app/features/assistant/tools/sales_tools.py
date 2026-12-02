
from uuid import UUID
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.produit import Produit
from app.models.lot_stock import LotStock
from app.models.vente import Vente
from app.models.ligne_vente import LigneVente


FUSEAU = ZoneInfo("Africa/Casablanca")


def requete_ventes(id_commerce: UUID):
    """Requete commune : uniquement les ventes validees."""

    return (
        select(
            func.coalesce(
                func.sum(LigneVente.quantite), 0
            ).label("quantite_vendue"),

            func.coalesce(
                func.sum(LigneVente.sous_total), 0
            ).label("chiffre_affaires"),

            func.count(
                func.distinct(Vente.id_vente)
            ).label("nombre_ventes"),
        )
        .select_from(LigneVente)
        .join(
            Vente,
            LigneVente.id_vente == Vente.id_vente,
        )
        .join(
            Produit,
            LigneVente.id_produit == Produit.id_produit,
        )
        .join(
            LotStock,
            LigneVente.id_lot == LotStock.id_lot,
        )
        .where(
            Vente.id_commerce == id_commerce,
            Produit.id_commerce == id_commerce,
            LotStock.id_produit == Produit.id_produit,
            Vente.statut == "VALIDEE",
        )
    )


def bilan_ventes_produit(
    db: Session,
    id_commerce: UUID,
    id_produit: UUID,
    jours: int = 30,
    date_fin: date | None = None,
) -> dict | None:
    """
    Analyser les ventes d'un produit sur les derniers
    jours calendaires complets.
    """

    if not 1 <= jours <= 90:
        raise ValueError("La periode doit etre comprise entre 1 et 90 jours.")

    produit = db.scalar(
        select(Produit).where(
            Produit.id_produit == id_produit,
            Produit.id_commerce == id_commerce,
        )
    )

    if produit is None:
        return None

    fin = date_fin or datetime.now(FUSEAU).date()
    debut = fin - timedelta(days=jours)

    debut_dt = datetime.combine(
        debut, time.min, tzinfo=FUSEAU
    )

    fin_dt = datetime.combine(
        fin, time.min, tzinfo=FUSEAU
    )

    requete = requete_ventes(id_commerce).where(
        LigneVente.id_produit == id_produit,
        Vente.date_vente >= debut_dt,
        Vente.date_vente < fin_dt,
    )

    resultat = db.execute(requete).one()

    quantite = int(resultat.quantite_vendue)
    nombre_ventes = int(resultat.nombre_ventes)

    return {
        "id_produit": str(id_produit),
        "nom_produit": produit.nom_produit,
        "periode_jours": jours,
        "date_debut": debut.isoformat(),
        "date_fin_exclue": fin.isoformat(),
        "quantite_vendue": quantite,
        "nombre_ventes": nombre_ventes,
        "chiffre_affaires_mad": float(
            resultat.chiffre_affaires
        ),
        "moyenne_ventes_jour": round(
            quantite / jours, 4
        ),
        "ventes_enregistrees": nombre_ventes > 0,
    }


def bilan_ventes_lot(
    db: Session,
    id_commerce: UUID,
    id_lot: UUID,
    debut: datetime,
    fin: datetime,
) -> dict | None:
    """
    Analyser les ventes d'un lot entre deux instants.
    Utile pour le suivi des strategies anti-gaspillage.
    """

    if debut.utcoffset() is None or fin.utcoffset() is None:
        raise ValueError("Les dates doivent inclure un fuseau horaire.")

    if debut >= fin:
        raise ValueError("La date de debut doit preceder la date de fin.")

    resultat_lot = db.execute(
        select(LotStock, Produit)
        .join(
            Produit,
            LotStock.id_produit == Produit.id_produit,
        )
        .where(
            LotStock.id_lot == id_lot,
            Produit.id_commerce == id_commerce,
        )
    ).first()

    if resultat_lot is None:
        return None

    lot, produit = resultat_lot

    requete = requete_ventes(id_commerce).where(
        LigneVente.id_lot == id_lot,
        Vente.date_vente >= debut,
        Vente.date_vente < fin,
    )

    resultat = db.execute(requete).one()

    return {
        "id_lot": str(id_lot),
        "numero_lot": lot.numero_lot,
        "id_produit": str(produit.id_produit),
        "nom_produit": produit.nom_produit,
        "date_debut": debut.isoformat(),
        "date_fin_exclue": fin.isoformat(),
        "quantite_vendue": int(
            resultat.quantite_vendue
        ),
        "nombre_ventes": int(
            resultat.nombre_ventes
        ),
        "chiffre_affaires_mad": float(
            resultat.chiffre_affaires
        ),
    }

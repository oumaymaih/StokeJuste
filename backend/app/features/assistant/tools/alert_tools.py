
from uuid import UUID

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.models.lot_stock import LotStock

from app.features.assistant.tools.product_tools import (
    obtenir_produit,
)

from app.features.assistant.tools.stock_tools import (
    obtenir_lot,
)

from app.features.assistant.tools.sales_tools import (
    bilan_ventes_produit,
)


def obtenir_contexte_alerte(
    db: Session,
    id_commerce: UUID,
    type_alerte: str,
    id_produit: UUID,
    id_lot: UUID | None = None,
    jours: int = 7,
) -> dict | None:
    """
    Construire le contexte actualise d'une alerte.

    Aucune modification des donnees.
    """

    types_valides = {
        "peremption",
        "perime",
        "stock_faible",
    }

    if type_alerte not in types_valides:
        raise ValueError("Type d'alerte invalide.")

    if not 1 <= jours <= 90:
        raise ValueError("Horizon invalide.")

    # CAS 1 : Alertes liees a la peremption
    if type_alerte in {"peremption", "perime"}:

        if id_lot is None:
            raise ValueError("L'identifiant du lot est obligatoire.")

        lot = obtenir_lot(
            db, id_commerce, id_lot
        )

        if lot is None:
            return None

        # Verifier la correspondance produit-lot
        if lot["id_produit"] != str(id_produit):
            return None

        jours_restants = lot["jours_restants"]
        quantite = lot["quantite_restante"]

        type_actuel = None

        if quantite > 0 and jours_restants is not None:

            if jours_restants < 0:
                type_actuel = "perime"

            elif jours_restants <= jours:
                type_actuel = "peremption"

        return {
            "type_alerte_initial": type_alerte,
            "type_alerte_actuel": type_actuel,
            "alerte_active": type_actuel is not None,
            "alerte_modifiee": type_actuel != type_alerte,
            "lot": lot,
            "ventes_30_jours": bilan_ventes_produit(
                db,
                id_commerce,
                id_produit,
                jours=30,
            ),
        }

    # CAS 2 : Alerte de stock faible
    produit = obtenir_produit(
        db, id_commerce, id_produit
    )

    if produit is None:
        return None

    quantite = db.scalar(
        select(
            func.coalesce(
                func.sum(LotStock.quantite_restante),
                0,
            )
        ).where(
            LotStock.id_produit == id_produit
        )
    )

    quantite = int(quantite)

    seuil = produit["seuil_minimal"]
    alerte_active = quantite < seuil

    return {
        "type_alerte_initial": type_alerte,
        "type_alerte_actuel": (
            "stock_faible" if alerte_active else None
        ),
        "alerte_active": alerte_active,
        "alerte_modifiee": not alerte_active,
        "produit": produit,
        "quantite_restante_totale": quantite,
        "seuil_minimal": seuil,
        "quantite_manquante": max(0, seuil - quantite),
        "ventes_30_jours": bilan_ventes_produit(
            db,
            id_commerce,
            id_produit,
            jours=30,
        ),
    }

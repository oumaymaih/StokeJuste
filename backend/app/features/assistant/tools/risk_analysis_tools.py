
from uuid import UUID

from sqlalchemy import select, func, and_, or_
from sqlalchemy.orm import Session

from app.models.produit import Produit
from app.models.lot_stock import LotStock

from app.features.assistant.tools.stock_tools import (
    date_actuelle,
    obtenir_lot,
    rechercher_lots_a_risque,
)

from app.features.assistant.tools.sales_tools import (
    bilan_ventes_produit,
)

from app.features.assistant.tools.risk_tools import (
    calculer_risque_lot,
)


def calculer_quantite_fefo_prioritaire(
    db: Session,
    id_commerce: UUID,
    id_lot: UUID,
) -> int | None:
    """Calculer le stock prioritaire par rapport au lot cible."""

    lot = db.scalar(
        select(LotStock)
        .join(
            Produit,
            LotStock.id_produit == Produit.id_produit,
        )
        .where(
            LotStock.id_lot == id_lot,
            Produit.id_commerce == id_commerce,
        )
    )

    if lot is None:
        return None

    aujourd_hui = date_actuelle()

    if (
        lot.date_peremption is None
        or lot.date_peremption <= aujourd_hui
    ):
        return 0

    requete = (
        select(
            func.coalesce(
                func.sum(LotStock.quantite_restante), 0
            )
        )
        .join(
            Produit,
            LotStock.id_produit == Produit.id_produit,
        )
        .where(
            Produit.id_commerce == id_commerce,
            Produit.est_actif.is_(True),
            LotStock.id_produit == lot.id_produit,
            LotStock.id_lot != id_lot,
            LotStock.quantite_restante > 0,
            LotStock.date_peremption >= aujourd_hui,

            # Priorite FEFO
            or_(
                LotStock.date_peremption
                < lot.date_peremption,

                and_(
                    LotStock.date_peremption
                    == lot.date_peremption,

                    LotStock.date_reception
                    < lot.date_reception,
                ),

                and_(
                    LotStock.date_peremption
                    == lot.date_peremption,

                    LotStock.date_reception
                    == lot.date_reception,

                    LotStock.id_lot < lot.id_lot,
                ),
            ),
        )
    )

    return int(db.scalar(requete))


def analyser_risque_lot(
    db: Session,
    id_commerce: UUID,
    id_lot: UUID,
    periode_ventes: int = 30,
) -> dict | None:
    """Construire une analyse complete du risque d'un lot."""

    lot = obtenir_lot(
        db, id_commerce, id_lot
    )

    if lot is None:
        return None

    id_produit = UUID(lot["id_produit"])

    bilan = bilan_ventes_produit(
        db,
        id_commerce,
        id_produit,
        jours=periode_ventes,
    )

    priorite_fefo = calculer_quantite_fefo_prioritaire(
        db,
        id_commerce,
        id_lot,
    )

    if priorite_fefo is None:
        return None

    risque = calculer_risque_lot(
        lot,
        bilan,
        quantite_fefo_prioritaire=priorite_fefo,
    )

    return {
        "lot": lot,
        "historique_ventes": bilan,
        "analyse_risque": risque,
    }


def diagnostiquer_risques_commerce(
    db: Session,
    id_commerce: UUID,
    jours: int = 7,
    periode_ventes: int = 30,
    limite: int = 100,
) -> dict:
    """Analyser les lots proches de l'echeance ou perimes."""

    if not 0 <= jours <= 90:
        raise ValueError("Horizon invalide.")

    if not 1 <= periode_ventes <= 90:
        raise ValueError("Periode de ventes invalide.")

    limite = max(1, min(limite, 100))

    lots = rechercher_lots_a_risque(
        db,
        id_commerce,
        jours=jours,
        inclure_perimes=True,
        limite=limite + 1,
    )

    tronque = len(lots) > limite
    analyses = []

    for lot in lots[:limite]:

        analyse = analyser_risque_lot(
            db,
            id_commerce,
            UUID(lot["id_lot"]),
            periode_ventes=periode_ventes,
        )

        if analyse is not None:
            analyses.append(analyse)

    priorites = {
        "CRITIQUE": 0,
        "ELEVE": 1,
        "INDETERMINE": 2,
        "MODERE": 3,
        "FAIBLE": 4,
        "AUCUN": 5,
    }

    analyses.sort(
        key=lambda a: (
            priorites[
                a["analyse_risque"]["niveau_risque"]
            ],
            a["lot"]["jours_restants"],
        )
    )

    synthese = {
        niveau: 0
        for niveau in priorites
    }

    quantite_a_risque = 0.0
    valeur_a_risque = 0.0
    lots_indetermines = 0

    for analyse in analyses:

        risque = analyse["analyse_risque"]

        synthese[risque["niveau_risque"]] += 1

        if risque["quantite_a_risque"] is None:
            lots_indetermines += 1

        else:
            quantite_a_risque += risque["quantite_a_risque"]
            valeur_a_risque += risque["valeur_a_risque_mad"]

    return {
        "id_commerce": str(id_commerce),
        "date_diagnostic": date_actuelle().isoformat(),
        "horizon_jours": jours,
        "periode_ventes_jours": periode_ventes,

        "nombre_lots_analyses": len(analyses),
        "resultats_tronques": tronque,
        "lots_risque_indetermine": lots_indetermines,

        "repartition_risques": synthese,

        "quantite_a_risque_estimee_partielle": round(
            quantite_a_risque, 2
        ),

        "valeur_a_risque_estimee_partielle_mad": round(
            valeur_a_risque, 2
        ),

        "analyses": analyses,
    }

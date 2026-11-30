from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.features.auth.router import get_current_user

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])

SEUIL_JOURS = 7  # valeur par défaut de "proche de la péremption"


@router.get("")
def dashboard(
    jours: int = Query(SEUIL_JOURS, ge=1, le=90),
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    id_commerce = settings.DEMO_COMMERCE_ID or user.get("id_commerce")
    if not id_commerce:
        raise HTTPException(400, "Aucun commerce associé à ce compte.")
    p = {"c": id_commerce, "j": jours}

    nb_produits = db.execute(
        text("SELECT COUNT(*) FROM produits WHERE id_commerce = :c AND est_actif IS NOT FALSE"),
        p,
    ).scalar_one()

    stock_total = db.execute(
        text(
            """
            SELECT COALESCE(SUM(l.quantite_restante), 0)
            FROM lots_stock l JOIN produits pr ON pr.id_produit = l.id_produit
            WHERE pr.id_commerce = :c AND pr.est_actif IS NOT FALSE
            """
        ),
        p,
    ).scalar_one()

    stock_faible = db.execute(
        text(
            """
            SELECT pr.nom_produit AS produit,
                   COALESCE(SUM(l.quantite_restante), 0) AS quantite
            FROM produits pr LEFT JOIN lots_stock l ON l.id_produit = pr.id_produit
            WHERE pr.id_commerce = :c AND pr.est_actif IS NOT FALSE
                  AND pr.seuil_minimal IS NOT NULL
            GROUP BY pr.id_produit, pr.nom_produit, pr.seuil_minimal
            HAVING COALESCE(SUM(l.quantite_restante), 0) < pr.seuil_minimal
            ORDER BY COALESCE(SUM(l.quantite_restante), 0) ASC
            LIMIT 50
            """
        ),
        p,
    ).all()

    lots = db.execute(
        text(
            """
            SELECT pr.nom_produit AS produit, l.quantite_restante AS quantite,
                   l.date_peremption AS date_peremption,
                   (l.date_peremption - CURRENT_DATE) AS jours
            FROM lots_stock l JOIN produits pr ON pr.id_produit = l.id_produit
            WHERE pr.id_commerce = :c AND l.quantite_restante > 0
                  AND l.date_peremption IS NOT NULL
                  AND l.date_peremption <= CURRENT_DATE + CAST(:j AS integer)
            ORDER BY l.date_peremption ASC
            LIMIT 100
            """
        ),
        p,
    ).all()

    evolution = db.execute(
        text(
            """
            SELECT to_char(m, 'YYYY-MM') AS mois,
                   (SELECT COALESCE(SUM(ms.variation_quantite), 0)
                    FROM mouvements_stock ms
                    JOIN lots_stock l ON l.id_lot = ms.id_lot
                    JOIN produits pr ON pr.id_produit = l.id_produit
                    WHERE pr.id_commerce = :c
                      AND ms.date_mouvement < m + interval '1 month') AS stock
            FROM generate_series(
                   date_trunc('month', CURRENT_DATE) - interval '5 months',
                   date_trunc('month', CURRENT_DATE),
                   interval '1 month') AS m
            ORDER BY m
            """
        ),
        p,
    ).all()

    repartition = db.execute(
        text(
            """
            SELECT COALESCE(pr.categorie, 'Autre') AS categorie,
                   SUM(l.quantite_restante) AS quantite
            FROM lots_stock l JOIN produits pr ON pr.id_produit = l.id_produit
            WHERE pr.id_commerce = :c AND pr.est_actif IS NOT FALSE
            GROUP BY COALESCE(pr.categorie, 'Autre')
            HAVING SUM(l.quantite_restante) > 0
            ORDER BY SUM(l.quantite_restante) DESC
            """
        ),
        p,
    ).all()

    quantite_produits = db.execute(
        text(
            """
            SELECT pr.nom_produit AS produit,
                   COALESCE(SUM(l.quantite_restante), 0) AS quantite
            FROM produits pr LEFT JOIN lots_stock l ON l.id_produit = pr.id_produit
            WHERE pr.id_commerce = :c AND pr.est_actif IS NOT FALSE
            GROUP BY pr.id_produit, pr.nom_produit
            ORDER BY COALESCE(SUM(l.quantite_restante), 0) DESC
            LIMIT 10
            """
        ),
        p,
    ).all()

    ventes = db.execute(
        text(
            """
            SELECT pr.nom_produit AS produit,
                   COALESCE(SUM(lv.quantite) FILTER (WHERE v.statut = 'VALIDEE'), 0) AS vendus
            FROM produits pr
            LEFT JOIN lignes_vente lv ON lv.id_produit = pr.id_produit
            LEFT JOIN ventes v ON v.id_vente = lv.id_vente
            WHERE pr.id_commerce = :c AND pr.est_actif IS NOT FALSE
            GROUP BY pr.id_produit, pr.nom_produit
            ORDER BY vendus DESC
            """
        ),
        p,
    ).all()
    plus_vendus = [r for r in ventes if r.vendus > 0][:5]
    moins_vendus = list(reversed(ventes))[:5]

    perimes = [r for r in lots if r.jours < 0]
    proches = [r for r in lots if r.jours >= 0]

    def lot_dict(r):
        return {
            "produit": r.produit,
            "quantite": float(r.quantite),
            "date_peremption": r.date_peremption.isoformat(),
            "jours": int(r.jours),
        }

    def vente_dict(r):
        return {"produit": r.produit, "quantite": float(r.vendus)}

    alertes = (
        [{"type": "perime", **lot_dict(r)} for r in perimes]
        + [{"type": "peremption", **lot_dict(r)} for r in proches]
        + [{"type": "stock_faible", "produit": r.produit, "quantite": float(r.quantite)}
           for r in stock_faible]
    )

    return {
        "cards": {
            "produits": int(nb_produits),
            "stock_total": float(stock_total),
            "alertes": len(stock_faible) + len(proches),
            "perimes": len(perimes),
        },
        "evolution": [{"mois": r.mois, "stock": float(r.stock)} for r in evolution],
        "alertes_recentes": alertes[:6],
        "proches_peremption": [lot_dict(r) for r in (proches + perimes)[:8]],
        "repartition": [{"categorie": r.categorie, "quantite": float(r.quantite)} for r in repartition],
        "quantite_produits": [{"produit": r.produit, "quantite": float(r.quantite)} for r in quantite_produits],
        "plus_vendus": [vente_dict(r) for r in plus_vendus],
        "moins_vendus": [vente_dict(r) for r in moins_vendus],
    }
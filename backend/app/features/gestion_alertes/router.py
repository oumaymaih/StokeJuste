from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import get_db
from app.features.auth.router import get_current_user
from app.features.assistant.api_security import commerce_authentifie
from app.features.assistant.database import get_readonly_session

router = APIRouter(prefix="/alertes", tags=["Alertes"])


@router.get("")
def lister_alertes(
    jours: int = Query(7, ge=1, le=90),
    user: dict = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    id_commerce = settings.DEMO_COMMERCE_ID or user.get("id_commerce")
    if not id_commerce:
        raise HTTPException(400, "Aucun commerce associé à ce compte.")
    return _lister_alertes(jours, id_commerce, db)


@router.get("/mon-commerce")
def lister_mes_alertes(
    jours: int = Query(7, ge=1, le=90),
    id_commerce: UUID = Depends(commerce_authentifie),
):
    """Vue personnelle : JWT + appartenance SQL, aucune identité fournie par le client."""
    with get_readonly_session() as db:
        return _lister_alertes(jours, str(id_commerce), db, inclure_contexte=True)


def _lister_alertes(jours, id_commerce, db, *, inclure_contexte=False):
    p = {"c": id_commerce, "j": jours}

    stock_faible = db.execute(
        text(
            """
            SELECT pr.nom_produit AS produit, pr.categorie AS categorie,
                   pr.seuil_minimal AS seuil,
                   COALESCE(SUM(l.quantite_restante), 0) AS quantite
            FROM produits pr LEFT JOIN lots_stock l ON l.id_produit = pr.id_produit
            WHERE pr.id_commerce = :c AND pr.est_actif IS NOT FALSE
                  AND pr.seuil_minimal IS NOT NULL
            GROUP BY pr.id_produit, pr.nom_produit, pr.categorie, pr.seuil_minimal
            HAVING COALESCE(SUM(l.quantite_restante), 0) < pr.seuil_minimal
            ORDER BY COALESCE(SUM(l.quantite_restante), 0) ASC
            LIMIT 300
            """
        ),
        p,
    ).all()

    lots = db.execute(
        text(
            """
            SELECT pr.id_produit AS id_produit, l.id_lot AS id_lot,
                   pr.nom_produit AS produit, pr.categorie AS categorie,
                   l.numero_lot AS lot, l.quantite_restante AS quantite,
                   l.date_peremption AS date_peremption,
                   (l.date_peremption - CURRENT_DATE) AS jours
            FROM lots_stock l JOIN produits pr ON pr.id_produit = l.id_produit
            WHERE pr.id_commerce = :c AND l.quantite_restante > 0
                  AND l.date_peremption IS NOT NULL
                  AND l.date_peremption <= CURRENT_DATE + CAST(:j AS integer)
            ORDER BY l.date_peremption ASC
            LIMIT 500
            """
        ),
        p,
    ).all()

    items = []
    for r in lots:
        j = int(r.jours)
        items.append(
            {
                "type": "perime" if j < 0 else "peremption",
                **({"id_produit": str(r.id_produit), "id_lot": str(r.id_lot)} if inclure_contexte else {}),
                "produit": r.produit,
                "categorie": r.categorie,
                "lot": r.lot,
                "quantite": float(r.quantite),
                "date_peremption": r.date_peremption.isoformat(),
                "jours": j,
                "urgent": j < 0 or j <= 2,
            }
        )
    for r in stock_faible:
        q = float(r.quantite)
        items.append(
            {
                "type": "stock_faible",
                "produit": r.produit,
                "categorie": r.categorie,
                "quantite": q,
                "seuil": float(r.seuil),
                "urgent": q <= 0,
            }
        )

    ordre = {"perime": 0, "stock_faible": 1, "peremption": 2}
    items.sort(key=lambda a: (ordre[a["type"]], a.get("jours", 0), a["quantite"]))

    return {
        "counts": {
            "total": len(items),
            "perime": sum(1 for a in items if a["type"] == "perime"),
            "peremption": sum(1 for a in items if a["type"] == "peremption"),
            "stock_faible": sum(1 for a in items if a["type"] == "stock_faible"),
        },
        "items": items,
    }
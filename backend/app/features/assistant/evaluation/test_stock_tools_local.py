
from uuid import uuid4, UUID
from datetime import timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models.commerce import Commerce, Commercant
from app.models.produit import Produit
from app.models.lot_stock import LotStock

from app.features.assistant.tools.stock_tools import (
    date_actuelle,
    rechercher_lots,
    obtenir_lot,
    rechercher_lots_a_risque,
)


def test_stock_tools_local():

    # Base temporaire, indépendante de Railway
    engine = create_engine("sqlite:///:memory:")

    Base.metadata.create_all(
        engine,
        tables=[
            Commercant.__table__,
            Commerce.__table__,
            Produit.__table__,
            LotStock.__table__,
        ],
    )

    try:
        with Session(engine) as db:

            aujourd_hui = date_actuelle()

            id_commercant = uuid4()
            id_commerce = uuid4()
            autre_commerce = uuid4()

            id_produit = uuid4()
            id_autre_produit = uuid4()

            # Commerçant fictif
            db.add(Commercant(
                id_commercant=id_commercant,
                nom_complet="Commercant Test",
                email="test@example.com",
                telephone="0600000000",
                mot_de_passe_hash="test-local",
            ))
            db.flush()

            # Deux commerces fictifs
            for identifiant in [id_commerce, autre_commerce]:
                db.add(Commerce(
                    id_commerce=identifiant,
                    id_commercant=id_commercant,
                    nom_commercial="Commerce Test",
                    type_commerce="Epicerie",
                    adresse="Adresse Test",
                    ville="Al Hoceima",
                ))

            db.flush()

            # Produits fictifs
            for identifiant, commerce in [
                (id_produit, id_commerce),
                (id_autre_produit, autre_commerce),
            ]:
                db.add(Produit(
                    id_produit=identifiant,
                    id_commerce=commerce,
                    code_produit="TEST-001",
                    nom_produit="Yaourt Test",
                    categorie="Produits laitiers",
                    prix_vente=10.50,
                    est_perissable=False,
                    est_actif=True,
                ))

            db.flush()

            # Lots fictifs
            scenarios = [
                ("LOT-001", id_produit, 12, 3),
                ("LOT-002", id_produit, 8, 20),
                ("LOT-003", id_produit, 5, -2),
                ("LOT-004", id_produit, 0, 2),
                ("LOT-005", id_produit, 15, None),
                ("LOT-006", id_autre_produit, 10, 1),
            ]

            for numero, produit, quantite, jours in scenarios:

                db.add(LotStock(
                    id_lot=uuid4(),
                    id_produit=produit,
                    numero_lot=numero,
                    quantite_recue=20,
                    quantite_restante=quantite,
                    date_peremption=(
                        aujourd_hui + timedelta(days=jours)
                        if jours is not None else None
                    ),
                ))

            db.commit()

            # TEST 1 : lots disponibles
            lots = rechercher_lots(db, id_commerce)

            assert len(lots) == 4
            assert all(
                lot["quantite_restante"] > 0
                for lot in lots
            )

            print("TEST 1 : Lots disponibles - OK")

            # TEST 2 : lots a risque
            risques = rechercher_lots_a_risque(
                db, id_commerce, jours=7
            )

            assert {
                lot["numero_lot"] for lot in risques
            } == {"LOT-001", "LOT-003"}

            print("TEST 2 : Lots a risque - OK")

            # TEST 3 : exclusion des lots perimes
            non_perimes = rechercher_lots_a_risque(
                db,
                id_commerce,
                jours=7,
                inclure_perimes=False,
            )

            assert len(non_perimes) == 1
            assert non_perimes[0]["numero_lot"] == "LOT-001"

            print("TEST 3 : Lots non perimes - OK")

            # TEST 4 : details d'un lot
            id_lot = UUID(non_perimes[0]["id_lot"])

            lot = obtenir_lot(db, id_commerce, id_lot)

            assert lot is not None
            assert lot["quantite_restante"] == 12
            assert lot["jours_restants"] == 3
            assert lot["valeur_stock_mad"] == 126.0

            print("TEST 4 : Details et valeur du lot - OK")

            # TEST 5 : filtrage par produit
            lots_produit = rechercher_lots(
                db,
                id_commerce,
                id_produit=id_produit,
            )

            assert len(lots_produit) == 4

            assert all(
                l["id_produit"] == str(id_produit)
                for l in lots_produit
            )

            print("TEST 5 : Filtrage produit - OK")

            # TEST 6 : isolation des commerces
            assert obtenir_lot(
                db, autre_commerce, id_lot
            ) is None

            assert rechercher_lots(
                db,
                id_commerce,
                id_produit=id_autre_produit,
            ) == []

            assert all(
                l["numero_lot"] != "LOT-006"
                for l in lots
            )

            print("TEST 6 : Isolation des commerces - OK")

            # TEST 7 : consultation des lots epuises
            tous_lots = rechercher_lots(
                db,
                id_commerce,
                uniquement_disponibles=False,
            )

            assert len(tous_lots) == 5

            print("TEST 7 : Lots epuises - OK")

    finally:
        engine.dispose()


if __name__ == "__main__":
    test_stock_tools_local()
    print("\nTous les tests locaux sont valides.")

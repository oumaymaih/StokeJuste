
from uuid import UUID, uuid4
from pprint import pprint

from sqlalchemy import text

from app.features.assistant.database import (
    get_readonly_session,
)

from app.features.assistant.tools.stock_tools import (
    rechercher_lots,
    obtenir_lot,
    rechercher_lots_a_risque,
)


def main():

    id_commerce = UUID(
        input("ID du commerce autorise : ").strip()
    )

    with get_readonly_session() as db:

        print("\n=== TEST 1 : LECTURE SEULE ===")

        mode = db.execute(
            text("SHOW transaction_read_only")
        ).scalar()

        assert mode == "on"
        print("Mode lecture seule :", mode)

        print("\n=== TEST 2 : LOTS DISPONIBLES ===")

        lots = rechercher_lots(db, id_commerce)

        print("Nombre de lots retournes :", len(lots))
        pprint(lots[:5])

        assert all(
            lot["quantite_restante"] > 0
            for lot in lots
        )

        print("\n=== TEST 3 : LOTS A RISQUE (7 JOURS) ===")

        lots_risque = rechercher_lots_a_risque(
            db, id_commerce, jours=7
        )

        print("Nombre de lots retournes :", len(lots_risque))
        pprint(lots_risque[:5])

        assert all(
            lot["jours_restants"] is not None
            and lot["jours_restants"] <= 7
            and lot["quantite_restante"] > 0
            for lot in lots_risque
        )

        print("\n=== TEST 4 : LOTS NON PERIMES A RISQUE ===")

        lots_non_perimes = rechercher_lots_a_risque(
            db,
            id_commerce,
            jours=7,
            inclure_perimes=False,
        )

        pprint(lots_non_perimes[:5])

        assert all(
            0 <= lot["jours_restants"] <= 7
            for lot in lots_non_perimes
        )

        if lots:

            id_lot = UUID(lots[0]["id_lot"])
            id_produit = UUID(lots[0]["id_produit"])

            print("\n=== TEST 5 : DETAILS D'UN LOT ===")

            lot = obtenir_lot(
                db, id_commerce, id_lot
            )

            assert lot is not None
            pprint(lot)

            print("\n=== TEST 6 : LOTS D'UN PRODUIT ===")

            lots_produit = rechercher_lots(
                db,
                id_commerce,
                id_produit=id_produit,
            )

            pprint(lots_produit[:5])

            assert all(
                lot["id_produit"] == str(id_produit)
                for lot in lots_produit
            )

            print("\n=== TEST 7 : FILTRAGE COMMERCE ===")

            assert obtenir_lot(
                db, uuid4(), id_lot
            ) is None

            print("Filtrage par commerce OK")

        else:
            print("Tests 5, 6 et 7 non executes : aucun lot.")

        if not lots_risque:
            print("Aucun lot a risque trouve : cas positif non teste.")

        print("\nTests executes avec succes.")


if __name__ == "__main__":
    main()

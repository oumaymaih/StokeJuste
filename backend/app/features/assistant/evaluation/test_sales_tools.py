
from uuid import UUID, uuid4
from pprint import pprint

from sqlalchemy import text

from app.features.assistant.database import (
    get_readonly_session,
)

from app.features.assistant.tools.product_tools import (
    rechercher_produits,
)

from app.features.assistant.tools.sales_tools import (
    bilan_ventes_produit,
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

        produits = rechercher_produits(
            db, id_commerce, limite=5
        )

        print("\n=== TEST 2 : VENTES DES 7 DERNIERS JOURS ===")

        for produit in produits:

            bilan = bilan_ventes_produit(
                db,
                id_commerce,
                UUID(produit["id_produit"]),
                jours=7,
            )

            assert bilan is not None
            assert bilan["quantite_vendue"] >= 0

            pprint(bilan)

        if produits:

            id_produit = UUID(
                produits[0]["id_produit"]
            )

            print("\n=== TEST 3 : VENTES SUR 30 JOURS ===")

            pprint(bilan_ventes_produit(
                db,
                id_commerce,
                id_produit,
                jours=30,
            ))

            print("\n=== TEST 4 : FILTRAGE COMMERCE ===")

            assert bilan_ventes_produit(
                db,
                uuid4(),
                id_produit,
            ) is None

            print("Filtrage par commerce OK")

        else:
            print("Aucun produit : tests 3 et 4 non executes.")

        print("\nTests executes avec succes.")


if __name__ == "__main__":
    main()

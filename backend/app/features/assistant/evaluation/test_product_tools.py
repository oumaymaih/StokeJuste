
from uuid import UUID, uuid4
from pprint import pprint

from sqlalchemy import text

from app.features.assistant.database import (
    get_readonly_session,
)

from app.features.assistant.tools.product_tools import (
    rechercher_produits,
    obtenir_produit,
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

        print("\n=== TEST 2 : PRODUITS ACTIFS ===")

        produits = rechercher_produits(
            db, id_commerce
        )

        print("Nombre de produits :", len(produits))
        pprint(produits)

        assert all(p["est_actif"] for p in produits)

        print("\n=== TEST 3 : PRODUITS PERISSABLES ===")

        perissables = rechercher_produits(
            db,
            id_commerce,
            est_perissable=True,
        )

        pprint(perissables)

        assert all(
            p["est_perissable"] for p in perissables
        )

        print("\n=== TEST 4 : RECHERCHE YAOURT ===")

        pprint(rechercher_produits(
            db,
            id_commerce,
            recherche="Yaourt",
        ))

        if produits:

            id_produit = UUID(
                produits[0]["id_produit"]
            )

            print("\n=== TEST 5 : DETAILS PRODUIT ===")

            produit = obtenir_produit(
                db, id_commerce, id_produit
            )

            assert produit is not None
            pprint(produit)

            print("\n=== TEST 6 : FILTRAGE COMMERCE ===")

            assert obtenir_produit(
                db, uuid4(), id_produit
            ) is None

            print("Filtrage par commerce OK")

        else:
            print("Tests 5 et 6 non executes.")

        print("\nTests executes avec succes.")


if __name__ == "__main__":
    main()

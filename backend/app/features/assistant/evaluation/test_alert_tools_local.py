
from uuid import uuid4
from datetime import timedelta

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models.commerce import Commerce, Commercant
from app.models.produit import Produit
from app.models.lot_stock import LotStock
from app.models.vente import Vente
from app.models.ligne_vente import LigneVente

from app.features.assistant.tools.stock_tools import (
    date_actuelle,
)

from app.features.assistant.tools.alert_tools import (
    obtenir_contexte_alerte,
)


def test_alert_tools_local():

    engine = create_engine("sqlite:///:memory:")

    Base.metadata.create_all(
        engine,
        tables=[
            Commercant.__table__,
            Commerce.__table__,
            Produit.__table__,
            LotStock.__table__,
            Vente.__table__,
            LigneVente.__table__,
        ],
    )

    try:
        with Session(engine) as db:

            aujourd_hui = date_actuelle()

            id_commercant = uuid4()
            id_commerce = uuid4()
            autre_commerce = uuid4()

            id_produit = uuid4()

            id_lot_proche = uuid4()
            id_lot_perime = uuid4()
            id_lot_epuise = uuid4()
            id_lot_non_urgent = uuid4()

            # 1. Commercant fictif
            db.add(Commercant(
                id_commercant=id_commercant,
                nom_complet="Commercant Test",
                email="test@example.com",
                telephone="0600000000",
                mot_de_passe_hash="test-local",
            ))

            db.flush()

            # 2. Commerce fictif
            db.add(Commerce(
                id_commerce=id_commerce,
                id_commercant=id_commercant,
                nom_commercial="Commerce Test",
                type_commerce="Epicerie",
                adresse="Adresse Test",
                ville="Al Hoceima",
            ))

            db.flush()

            # 3. Produit fictif
            db.add(Produit(
                id_produit=id_produit,
                id_commerce=id_commerce,
                code_produit="TEST-001",
                nom_produit="Yaourt Test",
                categorie="Produits laitiers",
                prix_vente=10.50,
                seuil_minimal=30,
                est_perissable=True,
                est_actif=True,
            ))

            db.flush()

            # 4. Lots fictifs
            scenarios = [
                (id_lot_proche, "LOT-001", 12, 3),
                (id_lot_perime, "LOT-002", 5, -2),
                (id_lot_epuise, "LOT-003", 0, 2),
                (id_lot_non_urgent, "LOT-004", 8, 20),
            ]

            for identifiant, numero, quantite, jours in scenarios:

                db.add(LotStock(
                    id_lot=identifiant,
                    id_produit=id_produit,
                    numero_lot=numero,
                    quantite_recue=20,
                    quantite_restante=quantite,
                    date_peremption=(
                        aujourd_hui + timedelta(days=jours)
                    ),
                ))

            db.commit()

            # TEST 1 : peremption proche
            contexte = obtenir_contexte_alerte(
                db,
                id_commerce,
                "peremption",
                id_produit,
                id_lot_proche,
            )

            assert contexte is not None
            assert contexte["alerte_active"] is True
            assert contexte["type_alerte_actuel"] == "peremption"
            assert contexte["lot"]["quantite_restante"] == 12

            print("TEST 1 : Peremption proche - OK")

            # TEST 2 : lot devenu perime
            contexte = obtenir_contexte_alerte(
                db,
                id_commerce,
                "peremption",
                id_produit,
                id_lot_perime,
            )

            assert contexte["type_alerte_actuel"] == "perime"
            assert contexte["alerte_modifiee"] is True

            print("TEST 2 : Actualisation de l'alerte - OK")

            # TEST 3 : lot epuise
            contexte = obtenir_contexte_alerte(
                db,
                id_commerce,
                "peremption",
                id_produit,
                id_lot_epuise,
            )

            assert contexte["alerte_active"] is False

            print("TEST 3 : Lot epuise - OK")

            # TEST 4 : lot non urgent
            contexte = obtenir_contexte_alerte(
                db,
                id_commerce,
                "peremption",
                id_produit,
                id_lot_non_urgent,
            )

            assert contexte["alerte_active"] is False

            print("TEST 4 : Lot non urgent - OK")

            # TEST 5 : stock faible
            contexte = obtenir_contexte_alerte(
                db,
                id_commerce,
                "stock_faible",
                id_produit,
            )

            assert contexte["alerte_active"] is True
            assert contexte["quantite_restante_totale"] == 25
            assert contexte["quantite_manquante"] == 5

            print("TEST 5 : Stock faible - OK")

            # TEST 6 : isolation des commerces
            assert obtenir_contexte_alerte(
                db,
                autre_commerce,
                "peremption",
                id_produit,
                id_lot_proche,
            ) is None

            print("TEST 6 : Isolation des commerces - OK")

            # TEST 7 : produit et lot incompatibles
            assert obtenir_contexte_alerte(
                db,
                id_commerce,
                "peremption",
                uuid4(),
                id_lot_proche,
            ) is None

            print("TEST 7 : Correspondance produit-lot - OK")

            # TEST 8 : absence d'historique de ventes
            contexte = obtenir_contexte_alerte(
                db,
                id_commerce,
                "peremption",
                id_produit,
                id_lot_proche,
            )

            assert (
                contexte["ventes_30_jours"]["ventes_enregistrees"]
                is False
            )

            print("TEST 8 : Integration Sales Tools - OK")

    finally:
        engine.dispose()


if __name__ == "__main__":
    test_alert_tools_local()

    print("\nTous les tests locaux sont valides.")

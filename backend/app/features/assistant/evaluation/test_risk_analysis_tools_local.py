
from uuid import uuid4
from datetime import datetime, time, timedelta, timezone
from decimal import Decimal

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

from app.features.assistant.tools.risk_analysis_tools import (
    calculer_quantite_fefo_prioritaire,
    analyser_risque_lot,
    diagnostiquer_risques_commerce,
)


def test_risk_analysis_tools_local():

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
            id_produit = uuid4()

            id_lot_1 = uuid4()
            id_lot_2 = uuid4()
            id_lot_perime = uuid4()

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
                est_perissable=True,
                est_actif=True,
            ))

            db.flush()

            # 4. Lots fictifs
            scenarios = [
                (id_lot_1, "LOT-001", 6, 1),
                (id_lot_2, "LOT-002", 24, 3),
                (id_lot_perime, "LOT-003", 5, -2),
            ]

            for identifiant, numero, quantite, jours in scenarios:

                db.add(LotStock(
                    id_lot=identifiant,
                    id_produit=id_produit,
                    numero_lot=numero,
                    quantite_recue=50,
                    quantite_restante=quantite,

                    date_reception=datetime.combine(
                        aujourd_hui - timedelta(days=15),
                        time(12),
                        tzinfo=timezone.utc,
                    ),

                    date_peremption=(
                        aujourd_hui + timedelta(days=jours)
                    ),
                ))

            db.flush()

            # 5. Historique fictif : 28 unites vendues
            id_vente = uuid4()

            db.add(Vente(
                id_vente=id_vente,
                id_commerce=id_commerce,

                date_vente=datetime.combine(
                    aujourd_hui - timedelta(days=3),
                    time(12),
                    tzinfo=timezone.utc,
                ),

                statut="VALIDEE",
                montant_total=Decimal("294.00"),
            ))

            db.flush()

            db.add(LigneVente(
                id_ligne=uuid4(),
                id_vente=id_vente,
                id_produit=id_produit,
                id_lot=id_lot_1,
                quantite=28,
                prix_unitaire=Decimal("10.50"),
                sous_total=Decimal("294.00"),
            ))

            db.commit()

            # TEST 1 : priorite FEFO
            priorite = calculer_quantite_fefo_prioritaire(
                db, id_commerce, id_lot_2
            )

            assert priorite == 6

            print("TEST 1 : Priorite FEFO - OK")

            # TEST 2 : analyse complete du lot
            analyse = analyser_risque_lot(
                db,
                id_commerce,
                id_lot_2,
                periode_ventes=7,
            )

            risque = analyse["analyse_risque"]

            assert risque["vitesse_vente_jour"] == 4
            assert risque["ventes_estimees"] == 6
            assert risque["quantite_a_risque"] == 18
            assert risque["taux_stock_a_risque"] == 75
            assert risque["valeur_a_risque_mad"] == 189
            assert risque["niveau_risque"] == "CRITIQUE"

            print("TEST 2 : Analyse complete du lot - OK")

            # TEST 3 : lot perime
            analyse_perime = analyser_risque_lot(
                db,
                id_commerce,
                id_lot_perime,
                periode_ventes=7,
            )

            assert (
                analyse_perime["analyse_risque"]["niveau_risque"]
                == "CRITIQUE"
            )

            assert (
                analyse_perime["analyse_risque"]["ventes_estimees"]
                == 0
            )

            print("TEST 3 : Traitement du lot perime - OK")

            # TEST 4 : diagnostic global
            diagnostic = diagnostiquer_risques_commerce(
                db,
                id_commerce,
                jours=7,
                periode_ventes=7,
            )

            assert diagnostic["nombre_lots_analyses"] == 3
            assert diagnostic["repartition_risques"]["CRITIQUE"] == 2
            assert diagnostic["repartition_risques"]["MODERE"] == 1

            print("TEST 4 : Diagnostic global - OK")

            # TEST 5 : synthese quantitative
            assert (
                diagnostic["quantite_a_risque_estimee_partielle"]
                == 25
            )

            assert (
                diagnostic["valeur_a_risque_estimee_partielle_mad"]
                == 262.50
            )

            print("TEST 5 : Synthese quantitative - OK")

            # TEST 6 : classement par priorite
            assert (
                diagnostic["analyses"][0]["lot"]["id_lot"]
                == str(id_lot_perime)
            )

            print("TEST 6 : Classement des risques - OK")

            # TEST 7 : isolation des commerces
            assert analyser_risque_lot(
                db, uuid4(), id_lot_2
            ) is None

            print("TEST 7 : Isolation des commerces - OK")

            # TEST 8 : commerce sans lots
            vide = diagnostiquer_risques_commerce(
                db, uuid4()
            )

            assert vide["nombre_lots_analyses"] == 0
            assert vide["analyses"] == []

            print("TEST 8 : Absence de lots - OK")

            # TEST 9 : limitation des resultats
            limite = diagnostiquer_risques_commerce(
                db,
                id_commerce,
                periode_ventes=7,
                limite=1,
            )

            assert limite["nombre_lots_analyses"] == 1
            assert limite["resultats_tronques"] is True

            print("TEST 9 : Limitation des resultats - OK")

    finally:
        engine.dispose()


if __name__ == "__main__":
    test_risk_analysis_tools_local()

    print("\nTous les tests d'integration sont valides.")

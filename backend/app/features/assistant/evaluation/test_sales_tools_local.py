
from uuid import uuid4
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.base import Base
from app.models.commerce import Commerce, Commercant
from app.models.produit import Produit
from app.models.lot_stock import LotStock
from app.models.vente import Vente
from app.models.ligne_vente import LigneVente

from app.features.assistant.tools.sales_tools import (
    bilan_ventes_produit,
    bilan_ventes_lot,
)


def test_sales_tools_local():

    # Base SQLite temporaire, indépendante de Railway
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

            id_commercant = uuid4()
            id_commerce = uuid4()
            autre_commerce = uuid4()

            id_produit = uuid4()
            id_autre_produit = uuid4()

            id_lot_1 = uuid4()
            id_lot_2 = uuid4()
            id_autre_lot = uuid4()

            # 1. Commerçant fictif
            db.add(Commercant(
                id_commercant=id_commercant,
                nom_complet="Commercant Test",
                email="test@example.com",
                telephone="0600000000",
                mot_de_passe_hash="test-local",
            ))

            db.flush()

            # 2. Commerces fictifs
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

            # 3. Produits fictifs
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
                    prix_vente=10.0,
                    est_perissable=True,
                    est_actif=True,
                ))

            db.flush()

            # 4. Lots fictifs
            for identifiant, produit, numero, restant in [
                (id_lot_1, id_produit, "LOT-001", 12),
                (id_lot_2, id_produit, "LOT-002", 26),
                (id_autre_lot, id_autre_produit, "LOT-003", 21),
            ]:

                db.add(LotStock(
                    id_lot=identifiant,
                    id_produit=produit,
                    numero_lot=numero,
                    quantite_recue=30,
                    quantite_restante=restant,
                    date_peremption=date(2026, 12, 10),
                ))

            db.flush()

            # 5. Fonction de création des ventes fictives
            def ajouter_vente(
                commerce, date_vente, statut, articles
            ):

                id_vente = uuid4()

                total = sum(
                    Decimal(str(prix)) * quantite
                    for _, _, quantite, prix in articles
                )

                db.add(Vente(
                    id_vente=id_vente,
                    id_commerce=commerce,
                    date_vente=date_vente,
                    statut=statut,
                    montant_total=total,
                ))

                db.flush()

                for produit, lot, quantite, prix in articles:

                    prix = Decimal(str(prix))

                    db.add(LigneVente(
                        id_ligne=uuid4(),
                        id_vente=id_vente,
                        id_produit=produit,
                        id_lot=lot,
                        quantite=quantite,
                        prix_unitaire=prix,
                        sous_total=prix * quantite,
                    ))

            # Vente hors de la période de 7 jours
            ajouter_vente(
                id_commerce,
                datetime(
                    2026, 11, 15, 12,
                    tzinfo=timezone.utc
                ),
                "VALIDEE",
                [(id_produit, id_lot_1, 7, 10)],
            )

            # Une transaction contenant deux lignes
            ajouter_vente(
                id_commerce,
                datetime(
                    2026, 11, 25, 12,
                    tzinfo=timezone.utc
                ),
                "VALIDEE",
                [
                    (id_produit, id_lot_1, 6, 10),
                    (id_produit, id_lot_2, 4, 10),
                ],
            )

            # Vente avec un prix réduit
            ajouter_vente(
                id_commerce,
                datetime(
                    2026, 11, 28, 12,
                    tzinfo=timezone.utc
                ),
                "VALIDEE",
                [(id_produit, id_lot_1, 2, 8)],
            )

            # Vente annulée
            ajouter_vente(
                id_commerce,
                datetime(
                    2026, 11, 29, 12,
                    tzinfo=timezone.utc
                ),
                "ANNULEE",
                [(id_produit, id_lot_1, 5, 10)],
            )

            # Vente du jour exclu de la période
            ajouter_vente(
                id_commerce,
                datetime(
                    2026, 12, 1, 12,
                    tzinfo=timezone.utc
                ),
                "VALIDEE",
                [(id_produit, id_lot_1, 3, 10)],
            )

            # Vente appartenant à un autre commerce
            ajouter_vente(
                autre_commerce,
                datetime(
                    2026, 11, 26, 12,
                    tzinfo=timezone.utc
                ),
                "VALIDEE",
                [(id_autre_produit, id_autre_lot, 9, 10)],
            )

            db.commit()

            # TEST 1 : bilan sur 7 jours
            bilan = bilan_ventes_produit(
                db,
                id_commerce,
                id_produit,
                jours=7,
                date_fin=date(2026, 12, 1),
            )

            assert bilan is not None
            assert bilan["quantite_vendue"] == 12
            assert bilan["ventes_enregistrees"] is True

            print("TEST 1 : Quantite vendue - OK")

            # TEST 2 : chiffre d'affaires réel
            assert bilan["chiffre_affaires_mad"] == 116.0

            print("TEST 2 : Chiffre d'affaires - OK")

            # TEST 3 : nombre de transactions distinctes
            assert bilan["nombre_ventes"] == 2

            print("TEST 3 : Nombre de transactions - OK")

            # TEST 4 : vitesse d'écoulement
            assert bilan["moyenne_ventes_jour"] == round(
                12 / 7, 4
            )

            print("TEST 4 : Vitesse d'ecoulement - OK")

            # TEST 5 : bilan sur 30 jours
            bilan_30 = bilan_ventes_produit(
                db,
                id_commerce,
                id_produit,
                jours=30,
                date_fin=date(2026, 12, 1),
            )

            assert bilan_30["quantite_vendue"] == 19
            assert bilan_30["chiffre_affaires_mad"] == 186.0

            print("TEST 5 : Filtrage temporel - OK")

            # TEST 6 : suivi des ventes par lot
            debut = datetime(
                2026, 11, 24,
                tzinfo=timezone.utc
            )

            fin = datetime(
                2026, 12, 1,
                tzinfo=timezone.utc
            )

            lot_1 = bilan_ventes_lot(
                db, id_commerce, id_lot_1, debut, fin
            )

            lot_2 = bilan_ventes_lot(
                db, id_commerce, id_lot_2, debut, fin
            )

            assert lot_1["quantite_vendue"] == 8
            assert lot_2["quantite_vendue"] == 4

            assert lot_1["chiffre_affaires_mad"] == 76.0
            assert lot_2["chiffre_affaires_mad"] == 40.0

            print("TEST 6 : Suivi des ventes par lot - OK")

            # TEST 7 : exclusion des ventes annulées
            annulees = bilan_ventes_produit(
                db,
                id_commerce,
                id_produit,
                jours=1,
                date_fin=date(2026, 11, 30),
            )

            assert annulees["quantite_vendue"] == 0
            assert annulees["nombre_ventes"] == 0

            print("TEST 7 : Exclusion des ventes annulees - OK")

            # TEST 8 : isolation des commerces
            assert bilan_ventes_produit(
                db,
                autre_commerce,
                id_produit,
                jours=7,
                date_fin=date(2026, 12, 1),
            ) is None

            assert bilan_ventes_lot(
                db,
                autre_commerce,
                id_lot_1,
                debut,
                fin,
            ) is None

            print("TEST 8 : Isolation des commerces - OK")

            # TEST 9 : absence d'historique
            bilan_vide = bilan_ventes_produit(
                db,
                id_commerce,
                id_produit,
                jours=7,
                date_fin=date(2026, 11, 10),
            )

            assert bilan_vide["quantite_vendue"] == 0
            assert bilan_vide["ventes_enregistrees"] is False

            print("TEST 9 : Absence d'historique - OK")

    finally:
        engine.dispose()


if __name__ == "__main__":
    test_sales_tools_local()

    print("\nTous les tests locaux sont valides.")


from app.features.assistant.tools.risk_tools import (
    calculer_risque_lot,
)


def test_risk_tools_local():

    lot = {
        "id_lot": "lot-test-001",
        "id_produit": "produit-test-001",
        "nom_produit": "Yaourt Test",
        "quantite_restante": 24,
        "jours_restants": 3,
        "prix_vente": 10.50,
        "est_actif": True,
    }

    bilan = {
        "id_produit": "produit-test-001",
        "periode_jours": 7,
        "quantite_vendue": 28,
        "ventes_enregistrees": True,
    }

    # TEST 1 : estimation normale
    r = calculer_risque_lot(lot, bilan)

    assert r["vitesse_vente_jour"] == 4
    assert r["ventes_estimees"] == 12
    assert r["quantite_a_risque"] == 12
    assert r["taux_stock_a_risque"] == 50
    assert r["valeur_a_risque_mad"] == 126
    assert r["niveau_risque"] == "ELEVE"

    print("TEST 1 : Calcul du risque - OK")

    # TEST 2 : lot perime
    r = calculer_risque_lot(
        {**lot, "jours_restants": -2},
        bilan,
    )

    assert r["niveau_risque"] == "CRITIQUE"
    assert r["ventes_estimees"] == 0
    assert r["quantite_a_risque"] == 24

    print("TEST 2 : Lot perime - OK")

    # TEST 3 : lot epuise
    r = calculer_risque_lot(
        {**lot, "quantite_restante": 0},
        bilan,
    )

    assert r["niveau_risque"] == "AUCUN"
    assert r["quantite_a_risque"] == 0

    print("TEST 3 : Lot epuise - OK")

    # TEST 4 : date inconnue
    r = calculer_risque_lot(
        {**lot, "jours_restants": None},
        bilan,
    )

    assert r["niveau_risque"] == "INDETERMINE"
    assert r["quantite_a_risque"] is None

    print("TEST 4 : Date inconnue - OK")

    # TEST 5 : absence d'historique
    r = calculer_risque_lot(lot, None)

    assert r["niveau_risque"] == "INDETERMINE"
    assert r["ventes_estimees"] is None

    print("TEST 5 : Historique absent - OK")

    # TEST 6 : ecoulement complet
    r = calculer_risque_lot(
        {**lot, "quantite_restante": 8},
        bilan,
    )

    assert r["quantite_a_risque"] == 0
    assert r["ventes_estimees"] == 8
    assert r["niveau_risque"] == "FAIBLE"

    print("TEST 6 : Ecoulement complet - OK")

    # TEST 7 : priorite FEFO
    r = calculer_risque_lot(
        lot,
        bilan,
        quantite_fefo_prioritaire=6,
    )

    assert r["ventes_estimees"] == 6
    assert r["quantite_a_risque"] == 18
    assert r["taux_stock_a_risque"] == 75
    assert r["niveau_risque"] == "CRITIQUE"

    print("TEST 7 : Priorite FEFO - OK")

    # TEST 8 : produit archive
    r = calculer_risque_lot(
        {**lot, "est_actif": False},
        bilan,
    )

    assert r["niveau_risque"] == "INDETERMINE"
    assert r["vente_autorisee_par_moteur"] is False

    print("TEST 8 : Produit archive - OK")

    # TEST 9 : echeance aujourd'hui
    r = calculer_risque_lot(
        {**lot, "jours_restants": 0},
        bilan,
    )

    assert r["niveau_risque"] == "CRITIQUE"
    assert r["ventes_estimees"] == 0

    print("TEST 9 : Echeance aujourd'hui - OK")

    # TEST 10 : historique sans ventes
    r = calculer_risque_lot(
        lot,
        {
            **bilan,
            "quantite_vendue": 0,
            "ventes_enregistrees": False,
        },
    )

    assert r["niveau_risque"] == "INDETERMINE"
    assert r["quantite_a_risque"] is None

    print("TEST 10 : Historique sans ventes - OK")


if __name__ == "__main__":
    test_risk_tools_local()

    print("\nTous les tests locaux sont valides.")


def calculer_risque_lot(
    lot: dict,
    bilan_ventes: dict | None,
    quantite_fefo_prioritaire: int = 0,
) -> dict:
    """
    Estimer le risque de gaspillage d'un lot.

    Fonction de calcul pure :
    - aucune connexion a PostgreSQL ;
    - aucune modification des donnees ;
    - aucun appel au LLM.
    """

    quantite = lot["quantite_restante"]
    jours = lot["jours_restants"]
    prix = lot["prix_vente"]

    if quantite < 0 or prix < 0:
        raise ValueError("Donnees de stock invalides.")

    if quantite_fefo_prioritaire < 0:
        raise ValueError("Quantite FEFO invalide.")

    resultat = {
        "id_lot": lot["id_lot"],
        "id_produit": lot["id_produit"],
        "nom_produit": lot["nom_produit"],
        "quantite_restante": quantite,
        "jours_restants": jours,
        "prix_vente": prix,

        "vitesse_vente_jour": None,
        "quantite_fefo_prioritaire": quantite_fefo_prioritaire,

        "ventes_estimees": None,
        "quantite_a_risque": None,
        "taux_stock_a_risque": None,
        "valeur_a_risque_mad": None,

        "niveau_risque": "INDETERMINE",
        "motif": None,
        "vente_autorisee_par_moteur": False,
    }

    def finaliser(ventes, niveau, motif):

        risque = max(0, quantite - ventes)

        resultat.update({
            "ventes_estimees": round(ventes, 2),
            "quantite_a_risque": round(risque, 2),

            "taux_stock_a_risque": round(
                risque / quantite * 100, 2
            ) if quantite > 0 else 0.0,

            "valeur_a_risque_mad": round(
                risque * prix, 2
            ),

            "niveau_risque": niveau,
            "motif": motif,
        })

        return resultat

    # CAS 1 : lot epuise
    if quantite == 0:

        return finaliser(
            0,
            "AUCUN",
            "Le lot est epuise.",
        )

    # CAS 2 : date depassee
    if jours is not None and jours < 0:

        return finaliser(
            0,
            "CRITIQUE",
            "La date de peremption est depassee.",
        )

    # CAS 3 : produit archive
    if not lot["est_actif"]:

        resultat["motif"] = (
            "Produit archive. Vente non recommandee."
        )

        return resultat

    # CAS 4 : date de peremption inconnue
    if jours is None:

        resultat["motif"] = (
            "Date de peremption non renseignee."
        )

        return resultat

    # CAS 5 : echeance aujourd'hui
    if jours == 0:

        return finaliser(
            0,
            "CRITIQUE",
            "Echeance aujourd'hui. Verification necessaire.",
        )

    # CAS 6 : historique de ventes insuffisant
    if (
        bilan_ventes is None
        or not bilan_ventes["ventes_enregistrees"]
    ):

        resultat["motif"] = (
            "Historique de ventes insuffisant "
            "pour estimer les invendus."
        )

        return resultat

    # Verifier la correspondance produit
    if bilan_ventes["id_produit"] != lot["id_produit"]:

        raise ValueError(
            "Le bilan des ventes concerne un autre produit."
        )

    periode = bilan_ventes["periode_jours"]

    if periode <= 0:
        raise ValueError("Periode de ventes invalide.")

    vitesse = (
        bilan_ventes["quantite_vendue"] / periode
    )

    if vitesse < 0:
        raise ValueError("Vitesse de vente invalide.")

    resultat["vitesse_vente_jour"] = round(vitesse, 4)

    # Estimation de la demande avant echeance
    demande_estimee = vitesse * jours

    # Prise en compte conservative des lots FEFO
    demande_disponible = max(
        0,
        demande_estimee - quantite_fefo_prioritaire,
    )

    ventes_estimees = min(
        quantite,
        demande_disponible,
    )

    risque = quantite - ventes_estimees
    taux = risque / quantite

    # Classification heuristique du risque
    if taux >= 0.75:
        niveau = "CRITIQUE"

    elif taux >= 0.50:
        niveau = "ELEVE"

    elif taux >= 0.25:
        niveau = "MODERE"

    else:
        niveau = "FAIBLE"

    resultat = finaliser(
        ventes_estimees,
        niveau,
        "Estimation basee sur la vitesse historique "
        "des ventes et la priorite FEFO.",
    )

    # Le moteur ne certifie jamais la securite sanitaire.
    return resultat

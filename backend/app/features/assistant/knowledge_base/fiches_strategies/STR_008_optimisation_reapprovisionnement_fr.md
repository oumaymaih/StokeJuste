# STR-008 — Optimisation du réapprovisionnement

## Identification
- Identifiant : STR-008
- Catégorie : prevention
- Langue : fr
- Type : fiche opérationnelle StockJuste (proposition MVP)
- Objectif : Limiter les excédents futurs sans provoquer de ruptures.

## Situation d'application
Surstocks récurrents, faibles ventes ou commandes mal adaptées.

## Données nécessaires
Stock physique et commercialisable, seuil minimal, ventes récentes, échéances; délai fournisseur et commandes en cours à confirmer.

## Conditions et contre-indications
Historique suffisant et représentatif; absence de ventes ne signifie pas absence de demande. Ne pas utiliser les prévisions du module séparé tant que son intégration n’est pas validée.

Règle commune : aucune action de vente ou de don ne doit être recommandée pour un produit dangereux, non conforme, archivé ou dont l'échéance est dépassée dans le MVP. Le commerçant doit vérifier le type de date, l'état du produit et les conditions de conservation. Les SQL Tools ne certifient pas la sécurité sanitaire.

## Plan d'action
1. Analyser les ventes et les ruptures observées.
2. Distinguer stock utilisable et stock à retirer.
3. Demander le délai de livraison et les commandes déjà prévues.
4. Proposer une quantité prudente à valider, sans promesse de précision.
5. Suivre les ruptures et excédents sur des périodes comparables.

## Suivi et évaluation
Quantités reçues et vendues, pertes, jours de rupture si observés, stock restant.

Pour le suivi StockJuste, figer le stock initial ciblé et la date d'adoption, observer les ventes validées par lot et enregistrer séparément les autres sorties confirmées. Les ajustements, dons et retours ne sont pas automatiquement des ventes ni des pertes. Ne pas modifier le stock une seconde fois. Une comparaison avant/après n'établit pas un effet causal de la stratégie.

## Stratégies associées
STR-002, STR-009.

## Sources de référence
- ReFED, refed_retail_food_waste_guide_en.pdf, p. PDF 18 et 38 (prévision de demande et gestion du stock).
- Pour le suivi : ReFED, refed_measurement_reporting_en.pdf, p. PDF 12–15 (mesure, destinations et causes); FLW Standard, flw_measurement_standard_en.pdf, chapitre 14 (suivi dans le temps).

## Adaptation et limites StockJuste
Le calcul de réapprovisionnement reste indicatif; aucune commande automatique. Les paramètres fournisseurs ne sont pas disponibles dans les SQL Tools actuels.

Les actions et indicateurs de cette fiche sont une adaptation au MVP, non une reproduction des sources. Vérifier la réglementation marocaine en vigueur avant utilisation opérationnelle. Toute donnée manquante doit être signalée; aucune information ne doit être inventée.

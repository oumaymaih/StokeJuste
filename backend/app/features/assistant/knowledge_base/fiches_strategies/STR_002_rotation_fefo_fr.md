# STR-002 — Rotation FEFO

## Identification
- Identifiant : STR-002
- Catégorie : gestion_stock
- Langue : fr
- Type : fiche opérationnelle StockJuste (proposition MVP)
- Objectif : Faire sortir en priorité les lots dont l’échéance est la plus proche.

## Situation d'application
Plusieurs lots d’un même produit, avec dates connues.

## Données nécessaires
Identifiants des lots, dates de péremption et de réception, quantités restantes, statut du produit.

## Conditions et contre-indications
Seuls les lots encore commercialisables sont éligibles. En l’absence de date, demander une vérification; ne pas inventer une échéance.

Règle commune : aucune action de vente ou de don ne doit être recommandée pour un produit dangereux, non conforme, archivé ou dont l'échéance est dépassée dans le MVP. Le commerçant doit vérifier le type de date, l'état du produit et les conditions de conservation. Les SQL Tools ne certifient pas la sécurité sanitaire.

## Plan d'action
1. Identifier les lots et contrôler leurs étiquettes.
2. Écarter les lots non commercialisables.
3. Classer les lots par échéance croissante puis réception et identifiant en cas d’égalité.
4. Placer les lots prioritaires à portée des clients sans compromettre leur conservation.
5. Contrôler quotidiennement la rotation.

## Suivi et évaluation
Quantités vendues par lot, quantités restantes à échéance, pertes déclarées.

Pour le suivi StockJuste, figer le stock initial ciblé et la date d'adoption, observer les ventes validées par lot et enregistrer séparément les autres sorties confirmées. Les ajustements, dons et retours ne sont pas automatiquement des ventes ni des pertes. Ne pas modifier le stock une seconde fois. Une comparaison avant/après n'établit pas un effet causal de la stratégie.

## Stratégies associées
STR-001, STR-003, STR-009.

## Sources de référence
- RetailSafe, retailsafe_manual_en.pdf, p. PDF 45–46 (FIFO, contrôle des dates); ReFED, refed_retail_food_waste_guide_en.pdf, p. PDF 38 (suivi de la durée de vie restante).
- Pour le suivi : ReFED, refed_measurement_reporting_en.pdf, p. PDF 12–15 (mesure, destinations et causes); FLW Standard, flw_measurement_standard_en.pdf, chapitre 14 (suivi dans le temps).

## Adaptation et limites StockJuste
FEFO et le départage des lots sont des adaptations StockJuste cohérentes avec la gestion des ventes existante; RetailSafe recommande explicitement FIFO, pas FEFO.

Les actions et indicateurs de cette fiche sont une adaptation au MVP, non une reproduction des sources. Vérifier la réglementation marocaine en vigueur avant utilisation opérationnelle. Toute donnée manquante doit être signalée; aucune information ne doit être inventée.

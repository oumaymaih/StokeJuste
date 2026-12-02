# STR-007 — Retour fournisseur

## Identification
- Identifiant : STR-007
- Catégorie : logistique
- Langue : fr
- Type : fiche opérationnelle StockJuste (proposition MVP)
- Objectif : Limiter les pertes lorsque le fournisseur accepte une reprise.

## Situation d'application
Excédent, erreur de livraison ou lot concerné par une procédure de retour.

## Données nécessaires
Lot, quantité, date de réception, échéance; fournisseur, contrat, facture et autorisation de reprise à fournir.

## Conditions et contre-indications
Retour commercial soumis à accord; un lot dangereux relève d’une procédure de retrait sécurisée, pas d’une revente ordinaire.

Règle commune : aucune action de vente ou de don ne doit être recommandée pour un produit dangereux, non conforme, archivé ou dont l'échéance est dépassée dans le MVP. Le commerçant doit vérifier le type de date, l'état du produit et les conditions de conservation. Les SQL Tools ne certifient pas la sécurité sanitaire.

## Plan d'action
1. Consulter les conditions contractuelles.
2. Contacter le fournisseur et obtenir son accord.
3. Vérifier la procédure de transport et de traçabilité.
4. Confirmer les quantités réellement reprises et conserver les justificatifs.
5. Enregistrer la destination séparément; ne pas déclarer un avoir non confirmé.

## Suivi et évaluation
Quantités reprises, date, avoir confirmé si disponible, quantités restantes, pertes.

Pour le suivi StockJuste, figer le stock initial ciblé et la date d'adoption, observer les ventes validées par lot et enregistrer séparément les autres sorties confirmées. Les ajustements, dons et retours ne sont pas automatiquement des ventes ni des pertes. Ne pas modifier le stock une seconde fois. Une comparaison avant/après n'établit pas un effet causal de la stratégie.

## Stratégies associées
STR-006, STR-010, STR-008.

## Sources de référence
- ONSSA, onssa_loi_28_07_fr.pdf, art. 10–12, p. PDF 7–8 (sécurité et traçabilité).
- Pour le suivi : ReFED, refed_measurement_reporting_en.pdf, p. PDF 12–15 (mesure, destinations et causes); FLW Standard, flw_measurement_standard_en.pdf, chapitre 14 (suivi dans le temps).

## Adaptation et limites StockJuste
Le retour commercial est une proposition StockJuste conditionnée au contrat. La loi citée ne garantit aucun droit de reprise ou remboursement; la base actuelle ne fournit pas ces informations.

Les actions et indicateurs de cette fiche sont une adaptation au MVP, non une reproduction des sources. Vérifier la réglementation marocaine en vigueur avant utilisation opérationnelle. Toute donnée manquante doit être signalée; aucune information ne doit être inventée.

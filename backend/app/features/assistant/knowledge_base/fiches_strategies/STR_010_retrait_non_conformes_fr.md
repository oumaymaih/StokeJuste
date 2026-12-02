# STR-010 — Retrait des produits non conformes

## Identification
- Identifiant : STR-010
- Catégorie : securite
- Langue : fr
- Type : fiche opérationnelle StockJuste (proposition MVP)
- Objectif : Empêcher la vente ou la redistribution de produits potentiellement dangereux.

## Situation d'application
DLC dépassée, rappel, emballage compromis, rupture de chaîne du froid ou suspicion de danger.

## Données nécessaires
Produit, lot, quantité restante, échéance, statut; motif, étiquette, rappel et état sanitaire à confirmer.

## Conditions et contre-indications
Priorité absolue à la sécurité. Le champ date_peremption ne distingue pas DLC et DDM : ne pas autoriser la vente ni le don lorsque la date est dépassée sans clarification appropriée.

Règle commune : aucune action de vente ou de don ne doit être recommandée pour un produit dangereux, non conforme, archivé ou dont l'échéance est dépassée dans le MVP. Le commerçant doit vérifier le type de date, l'état du produit et les conditions de conservation. Les SQL Tools ne certifient pas la sécurité sanitaire.

## Plan d'action
1. Suspendre la mise en vente et isoler les lots concernés.
2. Vérifier l’identité du lot, l’étiquette et le motif du retrait.
3. Informer les autorités compétentes sans délai lorsque la sécurité du produit est en cause, selon la loi applicable.
4. Suivre la procédure de rappel, de retour sécurisé ou d’élimination appropriée selon les instructions compétentes.
5. Enregistrer les quantités et le motif; ne déclarer une perte qu’après confirmation de la destination réelle.

## Suivi et évaluation
Unités isolées, retirées, reprises ou éliminées; motif et date. Ne pas confondre retrait temporaire et perte définitive.

Pour le suivi StockJuste, figer le stock initial ciblé et la date d'adoption, observer les ventes validées par lot et enregistrer séparément les autres sorties confirmées. Les ajustements, dons et retours ne sont pas automatiquement des ventes ni des pertes. Ne pas modifier le stock une seconde fois. Une comparaison avant/après n'établit pas un effet causal de la stratégie.

## Stratégies associées
STR-009, STR-007 (uniquement selon procédure autorisée).

## Sources de référence
- ONSSA, onssa_loi_28_07_fr.pdf, art. 10–12, p. PDF 7–8; onssa_decret_etiquetage_fr.pdf, art. 24, p. PDF 10–11.
- Pour le suivi : ReFED, refed_measurement_reporting_en.pdf, p. PDF 12–15 (mesure, destinations et causes); FLW Standard, flw_measurement_standard_en.pdf, chapitre 14 (suivi dans le temps).

## Adaptation et limites StockJuste
Procédure de sécurité, pas une stratégie d’écoulement. La règle conservatrice liée au champ date_peremption est propre au MVP; le moteur ne certifie pas la conformité sanitaire.

Les actions et indicateurs de cette fiche sont une adaptation au MVP, non une reproduction des sources. Vérifier la réglementation marocaine en vigueur avant utilisation opérationnelle. Toute donnée manquante doit être signalée; aucune information ne doit être inventée.

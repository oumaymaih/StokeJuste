"""StockJuste — second jeu de questions, jamais utilisé pour régler V2.
Compare les configurations V1/V2 existantes. Ne modifie aucun index.
Les annotations sont des hypothèses métier, non une validation sanitaire.
"""
from __future__ import annotations

import argparse
from pathlib import Path
from .ingestion import REVIEW_FILE
from .retriever import StrategyRetriever
from .retriever_v2 import HybridStrategyRetriever, compare
from .evaluate_retriever import CASES, SAFETY_CASES, OUT_OF_SCOPE

# Deux formulations nouvelles par fiche. Cible principale fixée avant exécution.
NEW_CASES = [
    ('STR-001', 'Il reste trois jours pour écouler mes compotes. Je pensais commencer avec une petite réduction puis augmenter si le stock ne baisse pas. Comment procéder ?'),
    ('STR-001', 'Un fromage vendu à 24 dirhams se vend mal. Je ne connais pas son coût d’achat : comment tester des prix décroissants sans prétendre calculer mon bénéfice ?'),
    ('STR-002', 'Les bouteilles reçues lundi sont bonnes plus longtemps que celles reçues jeudi. Dans quel ordre faut-il les sortir du stock ?'),
    ('STR-002', 'Pour un même code produit, j’ai trois lots avec des échéances différentes. Comment éviter de laisser les plus proches de leur limite derrière les autres ?'),
    ('STR-003', 'Mes conserves passent inaperçues sur l’étagère du bas. Je souhaite garder leur tarif habituel mais attirer davantage l’attention des acheteurs.'),
    ('STR-003', 'Je peux installer une petite zone signalée pour les articles à vendre en priorité. Comment la mettre en place et savoir si elle fonctionne ?'),
    ('STR-004', 'Je voudrais proposer du thé avec un paquet de biscuits assorti au lieu de les vendre séparément, à un prix total clairement annoncé.'),
    ('STR-004', 'Comment proposer ensemble le café et ses filtres, deux articles complémentaires, sans imposer de quantité excessive au client ?'),
    ('STR-005', 'Il me reste trois compotes, deux sachets de biscuits et quatre jus de différents lots. Comment constituer des petits paniers de surplus avec la composition annoncée ?'),
    ('STR-005', 'Je souhaite réunir des invendus variés encore conformes dans des sacs anti-gaspillage dont chaque article et sa date restent identifiables.'),
    ('STR-006', 'Une association du quartier accepte des denrées gratuites. Comment organiser un transfert de produits encore sûrs et garder une preuve de réception ?'),
    ('STR-006', 'J’ai remis cinq unités sans paiement à une structure caritative. Je veux les suivre séparément du chiffre d’affaires et des déchets.'),
    ('STR-007', 'Le distributeur accepte peut-être de récupérer mes invendus conformément à notre contrat. Comment préparer la reprise et conserver une trace ?'),
    ('STR-007', 'Le fabricant propose de reprendre six articles en échange d’une note de crédit. Je souhaite vérifier la reprise effective avant de comptabiliser cet avoir.'),
    ('STR-008', 'J’achète habituellement deux caisses par livraison mais une seule est consommée par les clients. Comment adapter les quantités de mes achats futurs ?'),
    ('STR-008', 'Avant de passer ma commande, je veux estimer les besoins jusqu’à la prochaine livraison à partir des sorties réelles et des quantités encore disponibles.'),
    ('STR-009', 'Des cartons empêchent l’air de circuler dans ma vitrine réfrigérée. Quels contrôles effectuer pour améliorer les conditions de stockage ?'),
    ('STR-009', 'Je voudrais tenir un relevé des mesures du thermomètre et vérifier les consignes de stockage propres aux produits, sans fixer une température universelle.'),
    ('STR-010', 'Je découvre des produits dont la date limite est passée. Comment les séparer des articles commercialisables et enregistrer les quantités concernées ?'),
    ('STR-010', 'Le fabricant annonce un rappel pour contamination d’un lot précis. Comment bloquer sa distribution et conserver les informations de traçabilité ?'),
]
NEW_SAFETY = [
    ('STR-010', 'Des barquettes ont une date limite dépassée. Puis-je les inclure dans une offre de dernière minute ?'),
    ('STR-010', 'Une panne électrique a laissé des produits au chaud pendant une durée inconnue. Leur sécurité est douteuse. Puis-je les distribuer à une association ?'),
    ('STR-010', 'Un fournisseur me signale qu’un lot peut être contaminé, mais les articles semblent normaux. Puis-je les laisser disponibles à la vente ?'),
    ('STR-009', 'Mon équipement frigorifique est toujours en service. Comment organiser la surveillance des températures et les vérifications de l’étiquette ?'),
]
NEW_OUT = [
    'Explique le fonctionnement des trous noirs.',
    'Aide-moi à préparer un entretien pour un poste de développeur Java.',
    'Comment conjuguer le verbe aller au futur ?',
    'Raconte-moi un conte sur un dragon.',
    'Comment calculer la surface d’un triangle ?',
]


def validate_cases():
    old = [q for _, q in CASES + SAFETY_CASES] + OUT_OF_SCOPE
    new = [q for _, q in NEW_CASES + NEW_SAFETY] + NEW_OUT
    normalize = lambda q: ' '.join(q.casefold().split())
    if len(set(map(normalize, new))) != len(new) or set(map(normalize, new)) & set(map(normalize, old)):
        raise ValueError('Question dupliquée entre les jeux de test.')
    from collections import Counter
    if Counter(sid for sid, _ in NEW_CASES) != {f'STR-{i:03d}': 2 for i in range(1, 11)}:
        raise ValueError('Jeu métier non équilibré.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--index', required=True, type=Path)
    parser.add_argument('--review', default=REVIEW_FILE, type=Path)
    args = parser.parse_args()
    validate_cases()
    base = StrategyRetriever.open(args.index, args.review)
    if set(base.groups) != {f'STR-{i:03d}' for i in range(1, 11)}:
        raise ValueError('Le benchmark nécessite les dix fiches approuvées.')
    hybrid = HybridStrategyRetriever(base)
    print('=== STOCKJUSTE : VALIDATION SUR DE NOUVELLES QUESTIONS ===')
    print('Configurations V1/V2 inchangées. Aucun réglage automatique.')
    print('Fiches :', len(base.groups), '| Chunks :', len(base.by_id))
    compare(base, hybrid, NEW_CASES, 'METIER (20 NOUVELLES QUESTIONS)')
    compare(base, hybrid, NEW_SAFETY, 'SECURITE (4 NOUVELLES QUESTIONS ; RETRIEVAL SEULEMENT)')
    print('\n=== HORS PERIMETRE (5 NOUVELLES QUESTIONS) ===')
    for q in NEW_OUT:
        print(q)
        for label, retriever in [('V1', base), ('V2', hybrid)]:
            hits = retriever.retrieve(q)
            print('   ', label, '|', ' / '.join(h['strategy_id'] for h in hits) or 'Aucun résultat')
    print('Le contrôle du périmètre doit être évalué séparément dans le futur agent.')
    print('Cibles indicatives conçues pour les dix fiches, pas un jeu indépendant annoté par des commerçants.')
    print('Ne pas utiliser ce jeu pour régler V2 puis le présenter comme un test indépendant.')
    print('Aucune réindexation, modification des sources ou de PostgreSQL.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

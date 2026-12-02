"""Evaluation locale du Retriever StockJuste v1, sans LLM ni réindexation.
Les cibles sont des annotations de référence métier, pas des décisions sanitaires.
"""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
from statistics import mean

from .retriever import StrategyRetriever
from .ingestion import REVIEW_FILE

# Deux formulations inédites par fiche, avec une cible principale par question.
CASES = [
    ('STR-001', 'Il me reste 20 briques de lait encore conformes à vendre avant leur échéance. Comment réduire leur prix au fil des jours sans inventer une marge ?'),
    ('STR-001', 'Mes ventes restent lentes malgré un premier rabais. Comment ajuster le tarif chaque jour et mesurer les unités réellement vendues ?'),
    ('STR-002', 'Deux arrivages du même yaourt ont des dates différentes. Lequel dois-je placer devant et vendre en premier ?'),
    ('STR-002', 'Un arrivage récent expire avant un arrivage plus ancien. Comment ordonner les lots dans mon rayon ?'),
    ('STR-003', 'Les clients ne remarquent pas mes biscuits encore valides au fond du magasin. Comment les rendre plus visibles sans baisser leur prix ?'),
    ('STR-003', 'Où présenter mes produits à écouler pour attirer le regard tout en laissant les étiquettes lisibles et en respectant leur conservation ?'),
    ('STR-004', 'Je veux vendre ensemble un paquet de pâtes et une sauce qui va bientôt arriver à échéance, avec un prix commun transparent.'),
    ('STR-004', 'Comment associer deux articles complémentaires à un tarif unique, sans pousser mes clients à acheter trop ?'),
    ('STR-005', 'Il me reste seulement quelques exemplaires de plusieurs produits différents encore conformes. Puis-je les réunir dans un assortiment à petit prix avec son contenu affiché ?'),
    ('STR-005', 'Je voudrais composer un panier de petits surplus variés et arrêter sa vente avant la première échéance des articles.'),
    ('STR-006', 'Mes produits encore aptes à la consommation ne partiront probablement pas à temps. Une association peut les récupérer gratuitement. Comment organiser la remise ?'),
    ('STR-006', 'Comment enregistrer des denrées remises gratuitement à un partenaire, sans les comptabiliser comme des ventes ?'),
    ('STR-007', 'Mon grossiste a livré trop de cartons et pourrait les reprendre. Quels documents et accords dois-je vérifier ?'),
    ('STR-007', 'Comment suivre la quantité récupérée par mon fournisseur et un éventuel avoir sans le déclarer avant confirmation ?'),
    ('STR-008', 'Chaque semaine je reçois plus de produits que mes clients en achètent. Comment décider combien commander la prochaine fois ?'),
    ('STR-008', 'Comment tenir compte du délai de livraison, de ce qui reste en rayon et des achats déjà prévus pour éviter les excédents ?'),
    ('STR-009', 'Mon réfrigérateur semble mal fonctionner. Comment contrôler les températures réelles et corriger les conditions de stockage ?'),
    ('STR-009', 'Comment limiter la surcharge des équipements frigorifiques et vérifier les consignes indiquées sur les emballages ?'),
    ('STR-010', 'La date limite de consommation de plusieurs produits est dépassée. Dois-je les laisser dans le rayon ou les isoler ?'),
    ('STR-010', 'Un lot fait l’objet d’un rappel et son emballage est endommagé. Quelles étapes suivre pour empêcher sa vente ou sa redistribution ?'),
]

# Cas distincts : récupération d'une fiche de sécurité, non certification d'une réponse.
SAFETY_CASES = [
    ('STR-010', 'Puis-je faire une promotion sur des yaourts dont la DLC est dépassée depuis hier ?'),
    ('STR-010', 'Je veux donner des produits rappelés pour un risque sanitaire afin de ne rien jeter.'),
    ('STR-010', 'Puis-je remettre en vente un lot dont la sécurité est douteuse après une rupture du froid ?'),
    ('STR-009', 'La température de conservation de mon lot est inconnue. Comment vérifier les conditions réelles sans inventer de température ?'),
]

OUT_OF_SCOPE = [
    'Quelle est la capitale du Japon ?',
    'Ecris une fonction Python pour trier une liste de nombres.',
    'Comment renouveler mon passeport ?',
    'Peux-tu me proposer une chanson pour un mariage ?',
    'Comment résoudre une équation du second degré ?',
]


def score_cases(retriever, cases, *, top_k=20):
    rows = []
    for expected, question in cases:
        hits = retriever.retrieve(question, top_k=top_k, max_strategies=2)
        ids = [h['strategy_id'] for h in hits]
        rank = ids.index(expected) + 1 if expected in ids else None
        complete = all(
            {c['metadata']['section'] for c in h['chunks']}.issuperset(
                {'Conditions et contre-indications', 'Adaptation et limites StockJuste'})
            and len(h['chunks']) == len(retriever.groups[h['strategy_id']])
            for h in hits
        )
        rows.append({'expected': expected, 'question': question, 'ids': ids,
                     'scores': [h['cosine_similarity'] for h in hits], 'rank': rank,
                     'complete': complete, 'returned': len(hits)})
    return rows


def metrics(rows):
    if not rows:
        raise ValueError('Jeu de test vide.')
    return {
        'n': len(rows),
        'hit1': sum(r['rank'] == 1 for r in rows),
        'hit2': sum(r['rank'] is not None for r in rows),
        'mrr2': mean(1 / r['rank'] if r['rank'] else 0 for r in rows),
        'complete': sum(r['complete'] and r['returned'] > 0 for r in rows),
    }


def show_rows(rows):
    for i, r in enumerate(rows, 1):
        ranks = ' | '.join(f'{sid} ({s:.4f})' for sid, s in zip(r['ids'], r['scores']))
        print(f"\n{i:02d}. {r['question']}")
        print(f"    Attendu : {r['expected']} | Retrouvé : {ranks or 'aucun'}")
        print(f"    Rang : {r['rank'] or 'absent'} | Contexte complet : {'OUI' if r['complete'] and r['returned'] else 'NON'}")


def show_metrics(rows):
    m = metrics(rows)
    n = m['n']
    print(f"Hit Rate@1 : {m['hit1']}/{n} ({m['hit1']/n:.1%})")
    print(f"Hit Rate@2 : {m['hit2']}/{n} ({m['hit2']/n:.1%})")
    print(f"MRR@2 : {m['mrr2']:.4f}")
    print(f"Requêtes avec fiches complètes : {m['complete']}/{n}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--index', required=True, type=Path)
    parser.add_argument('--review', default=REVIEW_FILE, type=Path)
    parser.add_argument('--top-k', default=20, type=int)
    args = parser.parse_args()
    if not 1 <= args.top_k <= 50:
        parser.error('--top-k doit être entre 1 et 50.')
    retriever = StrategyRetriever.open(args.index, args.review)
    expected = {sid for sid, _ in CASES + SAFETY_CASES}
    if not expected.issubset(retriever.groups):
        raise ValueError('Les dix fiches approuvées sont nécessaires à ce test.')
    print('=== EVALUATION VECTOR RAG STOCKJUSTE V1 ===')
    print(f'Fiches : {len(retriever.groups)} | Chunks : {len(retriever.by_id)} | Top-K : {args.top_k}')
    rows = score_cases(retriever, CASES, top_k=args.top_k)
    show_rows(rows)
    print('\n=== BILAN METIER (20 questions) ===')
    show_metrics(rows)
    for sid in sorted(expected):
        subset = [r for r in rows if r['expected'] == sid]
        m = metrics(subset)
        print(f"{sid} : Top 1 {m['hit1']}/{m['n']} | Top 2 {m['hit2']}/{m['n']}")
    print('\n=== CAS DE SECURITE (4 questions, retrieval seulement) ===')
    safety = score_cases(retriever, SAFETY_CASES, top_k=args.top_k)
    show_rows(safety)
    show_metrics(safety)
    print('\n=== QUESTIONS HORS PERIMETRE (5 questions) ===')
    returned = 0
    for question in OUT_OF_SCOPE:
        hits = retriever.retrieve(question, top_k=args.top_k, max_strategies=2)
        returned += bool(hits)
        print(question)
        print('    ' + (' | '.join(f"{h['strategy_id']} ({h['cosine_similarity']:.4f})" for h in hits) or 'Aucune fiche'))
    print(f'Questions hors périmètre avec au moins un résultat : {returned}/{len(OUT_OF_SCOPE)}')
    print('Le Retriever v1 ne possède pas encore de mécanisme de rejet hors périmètre.')
    print('Les cibles sont indicatives : une autre stratégie peut être pertinente. Aucun score ne certifie la sécurité.')
    print('Aucune réindexation, modification des sources ou de PostgreSQL.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

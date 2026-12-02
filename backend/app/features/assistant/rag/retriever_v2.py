"""StockJuste: comparaison V1/V2, sans réindexation ni accès PostgreSQL.
V2: scores cosinus exacts des chunks métier + BM25 par fiche, fusion de rangs.
Aucun score ne valide l'applicabilité, la sécurité ou le périmètre de la question.
"""
from __future__ import annotations

import argparse
import math
import re
import unicodedata
from collections import Counter
from pathlib import Path

import numpy as np

from .embeddings import DIMENSION
from .ingestion import REVIEW_FILE
from .retriever import StrategyRetriever
from .evaluate_retriever import CASES, SAFETY_CASES, OUT_OF_SCOPE, score_cases, metrics

CORE = {"Identification", "Situation d'application", "Données nécessaires",
        "Plan d'action", "Suivi et évaluation"}
# Paramètres initiaux, non optimisés sur le benchmark V1.
DENSE_WEIGHT = 0.75
LEXICAL_WEIGHT = 0.25
STOP = set('a au aux avec ce ces cet cette comme dans de des du en est et il ils je la le les leur leurs lui ma mes mon ne nos notre on ou par pas pour que quel quelle quels quelles qui sa se ses si son sont sur ta te tes ton tu un une vos votre vous y dois doisje comment puis peux doit faire plus'.split())


def tokens(text):
    plain = ''.join(c for c in unicodedata.normalize('NFKD', text.casefold())
                    if not unicodedata.combining(c))
    words = re.findall(r'[a-z]+', plain)
    return [w[:-1] if len(w) > 4 and w.endswith('s') else w
            for w in words if len(w) > 1 and w not in STOP]


def profile(group):
    # Le classement n'utilise pas les références bibliographiques ni la règle
    # commune de sécurité. Ces sections restent dans le contexte restitué.
    parts = []
    for chunk in group:
        if chunk['metadata']['section'] not in CORE:
            continue
        text = chunk['text']
        if chunk['metadata']['section'] == 'Suivi et évaluation':
            text = text.split('Pour le suivi StockJuste,')[0]
        parts.append(text)
    return '\n'.join(parts)


class BM25:
    def __init__(self, profiles):
        self.docs = {sid: Counter(tokens(text)) for sid, text in profiles.items()}
        if not self.docs:
            raise ValueError('Aucun profil lexical.')
        self.lengths = {sid: sum(c.values()) for sid, c in self.docs.items()}
        self.avg = max(1.0, sum(self.lengths.values()) / len(self.docs))
        self.df = Counter(word for doc in self.docs.values() for word in doc)

    def score(self, query):
        terms = set(tokens(query))
        n = len(self.docs)
        scores = {}
        for sid, doc in self.docs.items():
            total = 0.0
            norm = 1.5 * (0.25 + 0.75 * self.lengths[sid] / self.avg)
            for word in terms:
                tf = doc[word]
                if tf:
                    idf = math.log1p((n - self.df[word] + 0.5) / (self.df[word] + 0.5))
                    total += idf * tf * 2.5 / (tf + norm)
            scores[sid] = total
        return scores


def rank_fusion(dense, lexical):
    # Rang normalisé avec égalités : aucun bonus artificiel si BM25 vaut zéro.
    def rank_scores(values):
        n = len(values)
        return {sid: 1.0 - sum(v > score for v in values.values()) / max(1, n-1)
                for sid, score in values.items()}
    dr = rank_scores(dense)
    lr = rank_scores(lexical)
    has_lexical = max(lexical.values(), default=0) > 0
    return {sid: DENSE_WEIGHT * dr[sid] + LEXICAL_WEIGHT * lr[sid]
            if has_lexical else dr[sid] for sid in dense}


class HybridStrategyRetriever:
    """Réutilise les contrôles du V1 et les embeddings déjà persistés."""
    def __init__(self, base):
        self.base = base
        self.groups = base.groups
        self.by_id = base.by_id
        self.encoder = base.encoder
        records = base.collection.get(include=['embeddings'])
        ids = records['ids']
        matrix = np.asarray(records['embeddings'], dtype=np.float64)
        if (len(ids) != len(set(ids)) or set(ids) != set(self.by_id)
                or matrix.shape != (len(ids), DIMENSION)
                or not np.isfinite(matrix).all()
                or not np.allclose(np.linalg.norm(matrix, axis=1), 1.0, atol=1e-4)):
            raise ValueError('Embeddings persistés incohérents.')
        self.matrix = matrix
        self.ids = ids
        self.positions = {cid: i for i, cid in enumerate(ids)}
        self.core_positions = {}
        for sid, group in self.groups.items():
            pos = [self.positions[c['chunk_id']] for c in group
                   if c['metadata']['section'] in CORE]
            if not pos:
                raise ValueError(f'{sid}: aucun fragment métier.')
            self.core_positions[sid] = pos
        self.lexical = BM25({sid: profile(group) for sid, group in self.groups.items()})

    def retrieve(self, question, *, top_k=20, max_strategies=2):
        # top_k est conservé pour compatibilité du benchmark; V2 examine tout l'index.
        if not isinstance(question, str) or not question.strip():
            raise ValueError('Question vide.')
        if type(max_strategies) is not int or not 1 <= max_strategies <= 5:
            raise ValueError('max_strategies doit être compris entre 1 et 5.')
        q = np.asarray(self.encoder.embed_query(question.strip()), dtype=np.float64)
        if q.shape != (DIMENSION,) or not np.isfinite(q).all() or not np.isclose(np.linalg.norm(q), 1, atol=1e-4):
            raise ValueError('Embedding question invalide.')
        similarities = self.matrix @ q
        dense, best = {}, {}
        for sid, pos in self.core_positions.items():
            ranked = sorted(pos, key=lambda i: (-similarities[i], self.ids[i]))
            best[sid] = ranked[0]
            dense[sid] = float(0.6 * similarities[ranked[0]] + 0.4 * np.mean(similarities[ranked[:3]]))
        lexical = self.lexical.score(question)
        fusion = rank_fusion(dense, lexical)
        ranked = sorted(dense, key=lambda sid: (-fusion[sid], -dense[sid], sid))
        out = []
        import json
        for sid in ranked[:max_strategies]:
            chunks = [{'chunk_id': c['chunk_id'], 'text': c['text'], 'metadata': dict(c['metadata'])}
                      for c in self.groups[sid]]
            meta = chunks[0]['metadata']
            out.append({'strategy_id': sid, 'title': meta['title'], 'source_id': meta['source_id'],
                        'reference_ids': json.loads(meta.get('reference_ids', '[]')),
                        'cosine_similarity': float(similarities[best[sid]]),
                        'dense_score': dense[sid], 'bm25_score': lexical[sid],
                        'ranking_score': fusion[sid], 'matched_chunk_id': self.ids[best[sid]],
                        'chunks': chunks, 'applicability_verified': False})
        return out


def compare(base, hybrid, cases, label):
    first = score_cases(base, cases)
    second = score_cases(hybrid, cases)
    print('\n===', label, '===')
    for i, (a, b) in enumerate(zip(first, second), 1):
        print(f"{i:02d}. {a['expected']} | V1: {' / '.join(a['ids'])} (rang {a['rank'] or '-'}) | V2: {' / '.join(b['ids'])} (rang {b['rank'] or '-'})")
    for name, rows in [('V1', first), ('V2', second)]:
        m = metrics(rows)
        n = m['n']
        print(f"{name} | Hit@1 {m['hit1']}/{n} ({m['hit1']/n:.1%}) | Hit@2 {m['hit2']}/{n} ({m['hit2']/n:.1%}) | MRR@2 {m['mrr2']:.4f} | Contexte complet {m['complete']}/{n}")
    print('Rangs améliorés :', sum((b['rank'] or 3) < (a['rank'] or 3) for a,b in zip(first,second)))
    print('Rangs dégradés :', sum((b['rank'] or 3) > (a['rank'] or 3) for a,b in zip(first,second)))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--index', required=True, type=Path)
    parser.add_argument('--review', default=REVIEW_FILE, type=Path)
    args = parser.parse_args()
    base = StrategyRetriever.open(args.index, args.review)
    hybrid = HybridStrategyRetriever(base)
    if not {sid for sid, _ in CASES + SAFETY_CASES}.issubset(base.groups):
        raise ValueError('Dix fiches nécessaires au benchmark.')
    print('=== STOCKJUSTE : COMPARAISON RETRIEVER V1 / V2 ===')
    print('Fiches :', len(base.groups), '| Chunks :', len(base.by_id))
    print('V2 : recherche exacte, sections métier, BM25, fusion de rangs 75/25.')
    compare(base, hybrid, CASES, 'METIER (20 QUESTIONS)')
    compare(base, hybrid, SAFETY_CASES, 'SECURITE (4 QUESTIONS; RETRIEVAL SEULEMENT)')
    print('\n=== HORS PERIMETRE (5 QUESTIONS) ===')
    for q in OUT_OF_SCOPE:
        hits = hybrid.retrieve(q)
        print(q, '|', ' / '.join(h['strategy_id'] for h in hits))
    print('Pas de rejet hors domaine dans V2; un contrôle séparé est nécessaire.')
    print('Benchmark déjà observé : comparaison de développement, pas test indépendant.')
    print('Aucune réindexation, modification des sources ou de PostgreSQL.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

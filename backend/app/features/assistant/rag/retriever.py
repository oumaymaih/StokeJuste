"""Retriever StockJuste v1 : recherche par chunks et restitution des fiches complètes.
Lecture de l'index local approuvé, sans indexation ni accès PostgreSQL.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

from .embeddings import E5Embeddings, DEFAULT_MODEL, DIMENSION
from .ingestion import REVIEW_FILE, CHECKS, sha_json
from .vector_store import COLLECTION_PRODUCTION

STRATEGY_ID = re.compile(r'STR-(?:00[1-9]|010)')


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding='utf-8-sig'))


def approved_strategy_rows(review: dict) -> dict:
    if review.get('schema_version') != 1 or review.get('scope') != 'stockjuste_local_mvp':
        raise ValueError('Registre de revue incompatible.')
    rows = review['sources']
    if len({r['source_id'] for r in rows}) != len(rows):
        raise ValueError('Sources dupliquées.')
    approved = {}
    for row in rows:
        if row['decision'] != 'valide':
            continue
        sid = row['source_id']
        if not STRATEGY_ID.fullmatch(sid):
            raise ValueError('Retriever v1 limité aux fiches STR; utiliser un index de fiches uniquement.')
        if (set(row['checks']) != set(CHECKS) or not all(v is True for v in row['checks'].values())
                or row['excluded_chunk_ids'] or row['deferred_documents']
                or not row['reviewed_by'].strip() or not row['review_note'].strip()):
            raise ValueError(f'{sid} : revue incomplète ou fiche partielle.')
        approved[sid] = row
    if not approved:
        raise ValueError('Aucune fiche approuvée.')
    return approved


class StrategyRetriever:
    """Les scores classent les fiches, sans attester leur applicabilité.

    Les fragments d'une fiche retenue sont tous restitués, dans leur ordre
    original. L'agent devra encore vérifier la situation réelle et les règles.
    """
    def __init__(self, collection, encoder, marker: dict, review: dict):
        self.collection = collection
        self.encoder = encoder
        approved = approved_strategy_rows(review)
        digest = sha_json(review)
        if (marker.get('scope') != 'stockjuste_local_mvp'
                or marker.get('collection') != COLLECTION_PRODUCTION
                or marker.get('model') != DEFAULT_MODEL
                or marker.get('review_sha256') != digest):
            raise ValueError('Index incompatible ou registre de revue modifié; reconstruire l’index.')
        expected = {sid: row['chunk_count'] for sid, row in approved.items()}
        if marker.get('source_counts') != expected or marker.get('count') != sum(expected.values()):
            raise ValueError('Périmètre de l’index incohérent.')
        if collection.metadata != {'model': DEFAULT_MODEL, 'dimension': DIMENSION,
                'mode': 'production', 'metric': 'cosine'}:
            raise ValueError('Métadonnées Chroma incompatibles.')
        if collection.configuration.get('hnsw', {}).get('space') != 'cosine':
            raise ValueError('Métrique Chroma incompatible.')
        records = collection.get(include=['documents', 'metadatas'])
        ids = records['ids']
        texts, metas = records['documents'], records['metadatas']
        if (len(ids) != marker['count'] or len(set(ids)) != len(ids)
                or len(texts) != len(ids) or len(metas) != len(ids)
                or collection.count() != len(ids)
                or sha_json(sorted(ids)) != marker['chunk_ids_sha256']):
            raise ValueError('Index incomplet ou identifiants modifiés.')
        self.groups = defaultdict(list)
        self.by_id = {}
        for cid, text, meta in zip(ids, texts, metas):
            sid = meta.get('strategy_id')
            row = approved.get(sid)
            if (not row or meta.get('source_id') != sid or meta.get('chunk_id') != cid
                    or meta.get('validation_status') != 'valide'
                    or meta.get('indexable') is not True or meta.get('requires_review') is not False
                    or meta.get('requires_strategy_conditions') is not True
                    or meta.get('review_sha256') != digest or meta.get('path') != row['path']
                    or meta.get('title') != row['title']
                    or not isinstance(text, str) or not text.strip()
                    or hashlib.sha256(text.encode('utf-8')).hexdigest() != meta.get('content_sha256')):
                raise ValueError(f'Fragment non admissible ou incohérent : {cid}')
            chunk = {'chunk_id': cid, 'text': text, 'metadata': meta}
            self.groups[sid].append(chunk)
            self.by_id[cid] = chunk
        if dict(Counter({sid: len(group) for sid, group in self.groups.items()})) != expected:
            raise ValueError('Nombre de fragments par fiche incohérent.')
        for sid, group in self.groups.items():
            group.sort(key=lambda c: c['metadata']['chunk_index'])
            if ([c['metadata']['chunk_index'] for c in group] != list(range(1, len(group)+1))
                    or not any(c['metadata']['section'] == 'Conditions et contre-indications' for c in group)
                    or not any(c['metadata']['section'] == 'Adaptation et limites StockJuste' for c in group)):
                raise ValueError(f'{sid} : fiche incomplète, conditions ou limites absentes.')

    @classmethod
    def open(cls, index: Path, review_path: Path = REVIEW_FILE):
        # Pas de get_or_create_collection : ne jamais créer un index manquant.
        index = Path(index).resolve()
        if not (index / 'READY.json').is_file() or not (index / 'chroma.sqlite3').is_file():
            raise ValueError('Index absent ou non terminé (READY.json et chroma.sqlite3 requis).')
        marker, review = read_json(index / 'READY.json'), read_json(Path(review_path))
        if marker.get('review_sha256') != sha_json(review):
            raise ValueError('Registre différent de celui utilisé pour construire l’index.')
        import chromadb
        client = chromadb.PersistentClient(path=str(index))
        collection = client.get_collection(name=COLLECTION_PRODUCTION, embedding_function=None)
        obj = cls(collection, E5Embeddings(), marker, review)
        obj.client = client
        return obj

    def retrieve(self, question: str, *, top_k: int = 20, max_strategies: int = 2) -> list[dict]:
        if not isinstance(question, str) or not question.strip():
            raise ValueError('Question vide.')
        if type(top_k) is not int or not 1 <= top_k <= 50:
            raise ValueError('top_k doit être compris entre 1 et 50.')
        if type(max_strategies) is not int or not 1 <= max_strategies <= 5:
            raise ValueError('max_strategies doit être compris entre 1 et 5.')
        raw = self.collection.query(query_embeddings=[self.encoder.embed_query(question.strip())],
            n_results=min(top_k, len(self.by_id)), where={'$and': [
                {'validation_status': 'valide'}, {'indexable': True}, {'requires_review': False}]},
            include=['distances'])
        hits = raw['ids'][0]
        distances = raw['distances'][0]
        if len(hits) != len(distances):
            raise ValueError('Résultat vectoriel incohérent.')
        best = {}
        for cid, distance in zip(hits, distances):
            if cid not in self.by_id or not math.isfinite(float(distance)):
                raise ValueError('Résultat inconnu ou score invalide.')
            chunk = self.by_id[cid]
            sid = chunk['metadata']['strategy_id']
            score = 1.0 - float(distance)
            if sid not in best or score > best[sid]['score']:
                best[sid] = {'score': score, 'matched_chunk_id': cid}
        output = []
        for sid, hit in sorted(best.items(), key=lambda item: (-item[1]['score'], item[0]))[:max_strategies]:
            group = self.groups[sid]
            # Retourne des copies pour éviter qu'un appelant modifie le cache.
            chunks = [{'chunk_id': c['chunk_id'], 'text': c['text'],
                       'metadata': dict(c['metadata'])} for c in group]
            meta = chunks[0]['metadata']
            output.append({'strategy_id': sid, 'title': meta['title'],
                'source_id': meta['source_id'], 'reference_ids': json.loads(meta.get('reference_ids', '[]')),
                'cosine_similarity': hit['score'], 'matched_chunk_id': hit['matched_chunk_id'],
                'chunks': chunks, 'applicability_verified': False})
        return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--index', required=True, type=Path)
    parser.add_argument('--review', type=Path, default=REVIEW_FILE)
    parser.add_argument('--question')
    parser.add_argument('--full', action='store_true', help='Afficher tous les fragments des fiches retenues')
    args = parser.parse_args()
    try:
        retriever = StrategyRetriever.open(args.index, args.review)
        print('=== RETRIEVER STOCKJUSTE V1 ===')
        print('Index et registre de revue cohérents : OK')
        print('Chunks disponibles :', len(retriever.by_id))
        print('Fiches complètes disponibles :', len(retriever.groups))
        cases = [(args.question, None)] if args.question else [
            ('Comment appliquer une remise progressive sur un lot proche de sa date limite ?', 'STR-001'),
            ('Comment organiser la rotation FEFO dans mon rayon ?', 'STR-002'),
            ('Comment optimiser les prochaines commandes pour éviter le surstock ?', 'STR-008'),
        ]
        found = 0
        for question, expected in cases:
            print('\nQuestion :', question)
            results = retriever.retrieve(question)
            for rank, hit in enumerate(results, 1):
                chunks = hit['chunks']
                print(f"{rank}. {hit['title']} | cosinus={hit['cosine_similarity']:.4f} | {len(chunks)} fragments")
                print('   Conditions et limites incluses : OUI')
                print('   Fragment trouvé :', hit['matched_chunk_id'])
                if args.full:
                    for c in chunks:
                        print(f"\n[{c['chunk_id']}]\n{c['text']}")
            if expected:
                ok = expected in [h['strategy_id'] for h in results]
                found += int(ok)
                print('Fiche attendue :', expected, '|', 'trouvée' if ok else 'non trouvée')
        if not args.question:
            print(f'\nFiches attendues dans le top 2 : {found}/{len(cases)}')
        print('Scores de similarité, pas une validation de pertinence ni de sécurité.')
        print('Aucune réindexation, modification des sources ou de PostgreSQL.')
        return 0
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print('ERREUR :', exc)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())

"""Indexation StockJuste : revue explicite puis création d'un index local neuf.
Sans --build, aucune vectorisation ni ouverture de ChromaDB.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from .audit_chunks import audit
from .chunking import prepare_chunks
from .document_loader import Document, KNOWLEDGE_BASE, read_registry, source_path

REVIEW_FILE = Path('reports_local/validation_sources.json')
INDEX_ROOT = Path('reports_local/chroma_knowledge')
CHECKS = ('contenu_et_extraction', 'provenance_et_references', 'droits_reutilisation')


def sha_json(value):
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))
    return hashlib.sha256(data.encode('utf-8')).hexdigest()


def snapshot(base, sources, result):
    groups = defaultdict(list)
    for doc in result.chunks:
        groups[doc.metadata['source_id']].append(doc)
    entries = []
    for source in sources:
        sid = source['source_id']
        docs = groups[sid]
        deferred = sorted(d.metadata['document_id'] for d, _ in result.deferred
                          if d.metadata['source_id'] == sid)
        checks = dict.fromkeys(CHECKS, False)
        if source['source_type'] == 'reglementation':
            checks['actualite_reglementaire'] = False
        entries.append({
            'source_id': sid, 'title': source['title'], 'path': source['path'],
            'source_sha256': hashlib.sha256(source_path(base, source).read_bytes()).hexdigest(),
            'registry_sha256': sha_json(source),
            'chunks_sha256': sha_json(sorted((d.metadata['chunk_id'],
                sha_json({'text': d.page_content, 'metadata': d.metadata})) for d in docs)),
            'chunk_count': len(docs), 'deferred_documents': deferred,
            'decision': 'a_valider', 'checks': checks,
            'reviewed_by': '', 'review_note': '', 'excluded_chunk_ids': [],
        })
    return {'schema_version': 1, 'scope': 'stockjuste_local_mvp', 'sources': entries}


def select_approved(current, reviewed, chunks):
    """Refuse une revue périmée ou incomplète avant toute écriture vectorielle."""
    if reviewed.get('schema_version') != 1 or reviewed.get('scope') != current['scope']:
        raise ValueError('Registre de revue incompatible.')
    actual = {s['source_id']: s for s in current['sources']}
    rows = reviewed['sources']
    saved = {s['source_id']: s for s in rows}
    if len(saved) != len(rows) or saved.keys() != actual.keys():
        raise ValueError('Liste des sources modifiée ou dupliquée.')
    groups = defaultdict(list)
    for doc in chunks:
        groups[doc.metadata['source_id']].append(doc)
    selected = []
    review_digest = sha_json(reviewed)
    for sid, entry in saved.items():
        original = actual[sid]
        for key in ('source_id', 'title', 'path', 'source_sha256', 'registry_sha256',
                    'chunks_sha256', 'chunk_count', 'deferred_documents'):
            if entry.get(key) != original[key]:
                raise ValueError(f'{sid} : revue périmée ({key}). Générer une nouvelle revue.')
        decision = entry.get('decision')
        if decision not in ('a_valider', 'valide', 'exclu'):
            raise ValueError(f'{sid} : décision inconnue.')
        if decision != 'valide':
            continue
        checks = entry.get('checks', {})
        if set(checks) != set(original['checks']) or not all(v is True for v in checks.values()):
            raise ValueError(f'{sid} : contrôles de revue non terminés.')
        if not all(isinstance(entry.get(k), str) and entry[k].strip()
                   for k in ('reviewed_by', 'review_note')):
            raise ValueError(f'{sid} : indiquer le relecteur et sa note de revue.')
        # Les annexes différées ne peuvent pas être incluses dans cette version.
        if original['deferred_documents']:
            raise ValueError(f'{sid} : documents différés; maintenir la source en attente.')
        excluded = entry.get('excluded_chunk_ids')
        if not isinstance(excluded, list) or any(not isinstance(x, str) for x in excluded):
            raise ValueError(f'{sid} : exclusions invalides.')
        known = {d.metadata['chunk_id'] for d in groups[sid]}
        if set(excluded) - known or len(set(excluded)) != len(excluded):
            raise ValueError(f'{sid} : exclusions inconnues ou dupliquées.')
        if known == set(excluded):
            raise ValueError(f'{sid} : aucun chunk retenu; utiliser exclu.')
        for doc in groups[sid]:
            if doc.metadata['chunk_id'] in excluded:
                continue
            meta = dict(doc.metadata)
            meta.update(original_validation_status=meta['validation_status'],
                        validation_status='valide', indexable=True, requires_review=False,
                        review_sha256=review_digest, reviewed_by=entry['reviewed_by'],
                        review_note=entry['review_note'])
            selected.append(Document(doc.page_content, meta))
    return selected


def write_new(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as out:
        json.dump(data, out, ensure_ascii=False, indent=2)
        out.write('\n')


def build_index(selected, reviewed, root):
    from .vector_store import VectorStore, require_approved, COLLECTION_PRODUCTION
    from .embeddings import E5Embeddings, DEFAULT_MODEL
    require_approved(selected)
    encoder = E5Embeddings()
    path = root / uuid4().hex
    path.mkdir(parents=True, exist_ok=False)
    store = VectorStore(path, encoder)
    count = store.add_approved(selected)
    expected_ids = {d.metadata['chunk_id'] for d in selected}
    actual_ids = set(store.collection.get(include=[])['ids'])
    if count != len(expected_ids) or store.count() != count or actual_ids != expected_ids:
        raise ValueError('Index incomplet. Aucun marqueur READY.json créé.')
    write_new(path / 'READY.json', {
        'scope': 'stockjuste_local_mvp', 'collection': COLLECTION_PRODUCTION,
        'model': DEFAULT_MODEL, 'count': count,
        'created_at': datetime.now(timezone.utc).isoformat(),
        'review_sha256': sha_json(reviewed),
        'chunk_ids_sha256': sha_json(sorted(expected_ids)),
        'source_counts': dict(Counter(d.metadata['source_id'] for d in selected)),
    })
    return path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=KNOWLEDGE_BASE)
    parser.add_argument('--review', type=Path, default=REVIEW_FILE)
    parser.add_argument('--index-root', type=Path, default=INDEX_ROOT)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument('--init-review', action='store_true')
    modes.add_argument('--build', action='store_true')
    args = parser.parse_args()
    base, review, root = (p.resolve() for p in (args.base, args.review, args.index_root))
    if review.is_relative_to(base) or root.is_relative_to(base):
        parser.error('Les sorties doivent être hors du corpus.')
    if args.init_review and review.exists():
        parser.error('Le registre de revue existe déjà; ne pas écraser les décisions.')
    if args.build and not review.is_file():
        parser.error('Créer et remplir le registre de revue avant --build.')
    try:
        sources = read_registry(base)
        result = prepare_chunks(base)
        _, errors, duplicates = audit(result, sources)
        if errors or duplicates:
            raise ValueError(f'Audit bloquant : {len(errors)} erreurs, {len(duplicates)} doublons.')
        current = snapshot(base, sources, result)
        print('=== INGESTION STOCKJUSTE ===')
        print('Sources :', len(sources))
        print('Chunks candidats :', len(result.chunks))
        print('Pages différées :', len(result.deferred))
        if args.init_review:
            write_new(review, current)
            print('Registre de revue créé :', review)
            reviewed = current
        elif review.is_file():
            reviewed = json.loads(review.read_text(encoding='utf-8-sig'))
        else:
            reviewed = current
        selected = select_approved(current, reviewed, result.chunks)
        print('Sources approuvées :', len({d.metadata['source_id'] for d in selected}))
        print('Chunks admissibles :', len(selected))
        for sid, n in sorted(Counter(d.metadata['source_id'] for d in selected).items()):
            print(f'{sid} : {n}')
        if args.build:
            if not selected:
                raise ValueError('Aucun chunk approuvé. Indexation bloquée.')
            path = build_index(selected, reviewed, root)
            print('Index local créé :', path)
            print('Vecteurs stockés :', len(selected))
            print('Marqueur de fin : READY.json')
        else:
            print('Mode préparation : aucune vectorisation ni indexation.')
        print('Aucune modification de sources.json, des PDF ou de PostgreSQL.')
        return 0
    except (ValueError, KeyError, TypeError, OSError) as exc:
        print('ERREUR :', exc)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())

"""Audit des candidats RAG et rapport de revue local. Aucun accès DB/index.
python -m app.features.assistant.rag.audit_chunks
"""
from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from html import escape

from .chunking import prepare_chunks, CHUNK_SIZE
from .document_loader import KNOWLEDGE_BASE, read_registry, selected_pages


def audit(result, sources):
    registry = {s['source_id']: s for s in sources}
    errors, groups, identical = [], defaultdict(list), defaultdict(list)
    ids = set()
    for doc in result.chunks:
        m, text = doc.metadata, doc.page_content
        cid, sid = m.get('chunk_id'), m.get('source_id')
        issues = []
        source = registry.get(sid)
        if not cid or cid in ids:
            errors.append(f'Identifiant absent ou dupliqué : {cid}')
        ids.add(cid)
        if not text.strip() or len(text) > CHUNK_SIZE:
            errors.append(f'{cid} : texte vide ou taille hors budget')
        if m.get('char_count') != len(text) or m.get('content_sha256') != hashlib.sha256(text.encode('utf-8')).hexdigest():
            errors.append(f'{cid} : taille ou empreinte incohérente')
        if source is None:
            errors.append(f'{cid} : source inconnue')
        else:
            for key in ('path', 'title', 'language', 'category', 'source_type', 'validation_status'):
                if m.get(key) != source.get(key):
                    errors.append(f'{cid} : métadonnée {key} incohérente')
            if source['path'].lower().endswith('.pdf'):
                if m.get('page') not in selected_pages(source.get('page_ranges'), source['pdf_page_count']):
                    errors.append(f'{cid} : page hors sélection')
            elif 'page' in m:
                errors.append(f'{cid} : page inattendue pour Markdown')
        if m.get('indexable') is not False or m.get('requires_review') is not True:
            errors.append(f'{cid} : statut de candidat inattendu')
        if m.get('chunking_method') == 'table_atomic':
            for key in ('food_category', 'food_product', 'duration_text', 'storage_condition_text'):
                value = m.get(key)
                if not value or value not in text:
                    errors.append(f'{cid} : champ atomique absent : {key}')
        if '\ufffd' in text or '\x00' in text:
            issues.append('Encodage suspect')
        if len(' '.join(text.split())) < 150:
            issues.append('Fragment court à examiner')
        if m.get('quality_flags'):
            issues.append(m['quality_flags'])
        if m.get('section', '').lower() in {'source', 'sources de référence', 'identification'}:
            issues.append('Section surtout descriptive : intérêt retrieval à examiner')
        groups[sid].append((doc, issues))
        identical[' '.join(text.split()).casefold()].append(cid)
    for sid in registry:
        if not groups.get(sid):
            errors.append(f'Source sans candidat : {sid}')
    duplicates = [v for v in identical.values() if len(v) > 1]
    return groups, errors, duplicates


def report_html(result, sources, groups, errors, duplicates):
    e = lambda v: escape(str(v))
    parts = ['''<!doctype html><html lang="fr"><meta charset="utf-8"><title>StockJuste – Revue des chunks</title><style>
body{font:15px/1.5 system-ui,sans-serif;max-width:1050px;margin:32px auto;padding:0 20px;color:#182536;background:#f6f8fa}h1,h2{color:#173b5a}section,details{background:white;border:1px solid #d8e0e7;border-radius:8px;padding:12px;margin:10px 0}summary{cursor:pointer;font-weight:600}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:14px/1.55 system-ui}small{color:#58687a}.warning{color:#934b09}a{color:#174f80}table{border-collapse:collapse;width:100%;background:white}td,th{text-align:left;padding:7px;border-bottom:1px solid #ddd}code{overflow-wrap:anywhere}</style><body><h1>StockJuste — Revue documentaire</h1><p>Rapport local de candidats. Ne vaut pas validation juridique, documentaire ni sanitaire. Aucun changement de statut.</p>''']
    parts.append(f'<p><b>{len(result.chunks)} chunks</b> · {len(result.deferred)} pages différées · {len(errors)} erreurs techniques · {len(duplicates)} groupes de doublons textuels exacts</p>')
    parts.append('<h2>Critères de revue</h2><p>Comparer les passages aux originaux : cohérence du texte, contexte et références, pertinence pour le commerce, conditions et contre-indications. Vérifier la provenance, les droits de réutilisation et, pour les textes marocains, la version applicable. Une source étrangère ne définit pas une obligation au Maroc.</p>')
    parts.append('<h2>Sources</h2><table><tr><th>Identifiant</th><th>Titre</th><th>Chunks</th><th>Statut</th></tr>')
    for s in sources:
        sid = s['source_id']
        parts.append(f'<tr><td><a href="#{e(sid)}">{e(sid)}</a></td><td>{e(s["title"])}</td><td>{len(groups.get(sid, []))}</td><td>{e(s["validation_status"])}</td></tr>')
    parts.append('</table><h2>Pages différées</h2>')
    for d, reason in result.deferred:
        parts.append(f'<p>{e(d.metadata["document_id"])} — {e(reason)}</p>')
    if errors:
        parts.append('<h2>Erreurs techniques</h2><pre>'+e('\n'.join(errors))+'</pre>')
    if duplicates:
        parts.append('<h2>Doublons exacts à examiner</h2><pre>'+e('\n'.join(' | '.join(v) for v in duplicates))+'</pre>')
    for s in sources:
        sid = s['source_id']
        parts.append(f'<section id="{e(sid)}"><h2>{e(sid)} — {e(s["title"])}</h2><p>{e(s.get("notes", ""))}</p><small>{e(s["path"])} · {e(s.get("jurisdiction", ""))} · {e(s["language"])}<br>{e(s.get("url") or "Source interne")}<br>Références : {e(", ".join(s.get("reference_ids", [])))}</small>')
        for d, issues in groups.get(sid, []):
            m = d.metadata
            label = f'{m.get("section", "")} | page {m["page"]}' if 'page' in m else m.get('section', '')
            parts.append(f'<details><summary>{e(label)} · {len(d.page_content)} caractères</summary><small>{e(m["chunk_id"])}</small>')
            if issues:
                parts.append('<p class="warning">'+e(' ; '.join(issues))+'</p>')
            parts.append('<pre>'+e(d.page_content)+'</pre></details>')
        parts.append('</section>')
    parts.append('</body></html>')
    return '\n'.join(parts)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=KNOWLEDGE_BASE)
    parser.add_argument('--output', type=Path, default=Path('reports_local/revue_chunks.html'))
    args = parser.parse_args()
    base, output = args.base.resolve(), args.output.resolve()
    if output.is_relative_to(base) or output.suffix.lower() != '.html':
        parser.error('Le rapport doit être un fichier HTML hors du corpus.')
    if output.exists():
        parser.error('Le rapport existe déjà. Choisir un autre --output ou supprimer l’ancien rapport.')
    sources = read_registry(base)
    result = prepare_chunks(base)
    groups, errors, duplicates = audit(result, sources)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x', encoding='utf-8') as f:
        f.write(report_html(result, sources, groups, errors, duplicates))
    print('=== AUDIT DES CHUNKS ===')
    print('Sources :', len(groups))
    print('Chunks contrôlés :', len(result.chunks))
    print('Pages différées :', len(result.deferred))
    print('Chunks atomiques :', sum(d.metadata.get('chunking_method') == 'table_atomic' for d in result.chunks))
    print('Erreurs techniques :', len(errors))
    print('Groupes de doublons exacts :', len(duplicates))
    for err in errors:
        print('ERREUR :', err)
    print('Chunks indexables :', sum(bool(d.metadata.get('indexable')) for d in result.chunks))
    print('Rapport :', output)
    print('Revue humaine obligatoire. Aucune indexation, modification des sources ou de PostgreSQL.')
    return int(bool(errors))


if __name__ == '__main__':
    raise SystemExit(main())

"""Préparation de chunks candidats StockJuste, sans embeddings ni indexation."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path

from .document_loader import Document, KNOWLEDGE_BASE, load_corpus
from .regulatory_tables import replace_annex

# Budgets en caractères (pas en tokens). À contrôler avec le tokenizer E5
# avant l'indexation. Les tableaux atomiques ne sont jamais tronqués.
CHUNK_SIZE = 1200
CHUNK_OVERLAP = 150
ARTICLE = re.compile(r'^\s*(?:Article\s+|ART\.\s*)(premier|\d+(?:\s+(?:bis|ter|quater))?)(?=\s|\.|$)', re.I)
ANNEX = re.compile(r'^\s*ANNEXE\s+([IVXLCDM]+)\s*$', re.I)
HEADING = re.compile(r'^#{2,6}\s+(.+?)\s*$')


@dataclass
class ChunkResult:
    chunks: list[Document] = field(default_factory=list)
    deferred: list[tuple[Document, str]] = field(default_factory=list)
    prepared_count: int = 0


def split_text(text: str, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    """Fenêtres avec coupure préférentielle aux paragraphes, lignes, mots.
    Aucun caractère non blanc du texte source n'est perdu.
    """
    if not 0 <= overlap < size // 2 or size < 100:
        raise ValueError('Budget de découpage invalide')
    text = text.strip()
    chunks = []
    start = 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            floor = start + size // 2
            for sep in ('\n\n', '\n', ' '):
                pos = text.rfind(sep, floor, end)
                if pos >= floor:
                    end = pos + len(sep)
                    break
        part = text[start:end].strip()
        if part:
            chunks.append(part)
        if end == len(text):
            break
        next_start = end - overlap if overlap else end
        # Éviter de commencer au milieu d'un mot si une frontière existe.
        if overlap and next_start > start and not text[next_start-1].isspace():
            while next_start < end and not text[next_start-1].isspace():
                next_start += 1
        start = next_start
    return chunks


def sections(text: str, pattern: re.Pattern, initial: str, label) -> tuple[list[tuple[str, str]], str]:
    """Sépare sur les titres, sans retirer les lignes originales."""
    current = initial
    lines = []
    output = []
    for line in text.splitlines():
        match = pattern.match(line)
        if match:
            if any(s.strip() for s in lines):
                # Un titre Markdown seul n'est pas un chunk utile.
                if not all(not s.strip() or re.match(r'^#\s+', s) for s in lines):
                    output.append((current, '\n'.join(lines)))
                    lines = []
            current = label(match)
        lines.append(line)
    if any(s.strip() for s in lines):
        output.append((current, '\n'.join(lines)))
    return output, current


def legal_sections(text: str, initial: str) -> tuple[list[tuple[str, str]], str]:
    current = initial
    lines = []
    output = []
    for line in text.splitlines():
        # ARTICLE est ancré en début de ligne; exclut le mot « articles ».
        article, annex = ARTICLE.match(line), ANNEX.match(line)
        if article or annex:
            if any(s.strip() for s in lines):
                output.append((current, '\n'.join(lines)))
            current = ('Article ' + article.group(1).lower()) if article else ('Annexe ' + annex.group(1).upper())
            lines = []
        lines.append(line)
    if any(s.strip() for s in lines):
        output.append((current, '\n'.join(lines)))
    return output, current


def build_chunks(documents: list[Document]) -> ChunkResult:
    result = ChunkResult(prepared_count=len(documents))
    legal_context: dict[str, str] = {}
    ids = set()
    for doc in documents:
        m = doc.metadata
        sid, parent = m['source_id'], m['document_id']
        page = m.get('page')
        # Ces pages du décret comportent des tableaux ou un schéma :
        # pas de découpage arbitraire avant revue. Elles restent disponibles
        # dans le corpus original et sont signalées comme différées.
        if sid == 'ONSSA-002' and page in (16, 17, 18, 19):
            result.deferred.append((doc, 'annexe_tableau_ou_schema_a_structurer'))
            continue
        if m.get('atomic_chunk'):
            blocks = [(m.get('food_category', 'Tableau réglementaire'), doc.page_content)]
            method = 'table_atomic'
        elif sid in ('ONSSA-001', 'ONSSA-002'):
            # Le label de l'article est repris sur la page suivante.
            # Ne pas fusionner les pages : citation exacte de la page PDF.
            text = doc.page_content
            if page is not None:
                text = re.sub(r'^\s*'+str(page)+r'\s*\n', '', text, count=1)
            initial = legal_context.get(sid, 'Préambule')
            blocks, legal_context[sid] = legal_sections(text, initial)
            method = 'article_page'
        elif m.get('extractor') == 'utf8':
            blocks, _ = sections(doc.page_content, HEADING, 'Introduction', lambda x: x.group(1).strip())
            method = 'markdown_section'
        else:
            blocks = [('Texte', doc.page_content)]
            method = 'paragraph_page'
        index = 0
        for section, text in blocks:
            if method == 'table_atomic':
                parts = [text]
            else:
                # Titre + section répétés pour maintenir le contexte de retrieval.
                prefix = f"{m['title']}\nSection : {section}\n\n"
                budget = CHUNK_SIZE - len(prefix)
                parts = [prefix+p for p in split_text(text, budget, min(CHUNK_OVERLAP, budget//3))]
            for content in parts:
                index += 1
                cm = dict(m)
                digest = hashlib.sha256(content.encode('utf-8')).hexdigest()
                chunk_id = f'{parent}:c{index:03d}:{digest[:12]}'
                if chunk_id in ids:
                    raise ValueError(f'Identifiant de chunk dupliqué : {chunk_id}')
                ids.add(chunk_id)
                cm.update(chunk_id=chunk_id, parent_document_id=parent,
                          chunk_index=index, chunking_method=method, section=section,
                          char_count=len(content), content_sha256=digest,
                          # Aucun chunk candidat ne peut être indexé par défaut.
                          indexable=False, requires_review=True)
                if m.get('strategy_id'):
                    cm['requires_strategy_conditions'] = True
                result.chunks.append(Document(content, cm))
        if not index:
            raise ValueError(f'Aucun chunk pour {parent}')
    return result


def prepare_chunks(base: Path = KNOWLEDGE_BASE) -> ChunkResult:
    loaded = load_corpus(base)
    if loaded.errors:
        raise ValueError('Erreurs de chargement : ' + '; '.join(loaded.errors))
    return build_chunks(replace_annex(loaded, base))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=KNOWLEDGE_BASE)
    parser.add_argument('--source', help='Afficher les aperçus pour un source_id donné')
    args = parser.parse_args()
    try:
        result = prepare_chunks(args.base)
    except Exception as exc:
        print(f'ERREUR : {exc}')
        return 1
    print('=== CHUNKING STOCKJUSTE ===')
    print(f'Documents préparés : {result.prepared_count}')
    print('Documents différés :', len(result.deferred))
    for d, reason in result.deferred:
        print(f"DIFFÉRÉ : {d.metadata['document_id']} | {reason}")
    print('\nChunks par source :')
    for sid, count in sorted(Counter(c.metadata['source_id'] for c in result.chunks).items()):
        print(f'{sid} : {count}')
    print('\nChunks par méthode :')
    for method, count in sorted(Counter(c.metadata['chunking_method'] for c in result.chunks).items()):
        print(f'{method} : {count}')
    print('\n=== APERÇUS ===')
    seen = set()
    for d in result.chunks:
        method = d.metadata['chunking_method']
        if args.source:
            if d.metadata['source_id'] != args.source:
                continue
        elif method in seen:
            continue
        seen.add(method)
        print(d.metadata['chunk_id'], '|', d.metadata['section'])
        print(d.page_content[:500], '\n')
    print('=== BILAN ===')
    print('Chunks candidats :', len(result.chunks))
    print('Chunks atomiques :', sum(c.metadata['chunking_method']=='table_atomic' for c in result.chunks))
    print('Identifiants uniques :', len({c.metadata['chunk_id'] for c in result.chunks}))
    print('Taille maximale (caractères) :', max((len(c.page_content) for c in result.chunks), default=0))
    print('Chunks indexables :', sum(c.metadata['indexable'] for c in result.chunks))
    print('Aucune indexation ni modification de PostgreSQL ou des sources.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

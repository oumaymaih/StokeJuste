"""Préparation documentaire StockJuste, en lecture seule et sans indexation.

Les documents retournés sont des candidats à la préparation, pas des sources
validées. Conserver les métadonnées de validation et les alertes au chunking.
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pdfplumber
from pypdf import PdfReader

KNOWLEDGE_BASE = Path(__file__).resolve().parents[1] / "knowledge_base"


@dataclass
class Document:
    """Texte et métadonnées simples, convertibles en LangChain Document."""
    page_content: str
    metadata: dict[str, Any]


@dataclass
class LoadResult:
    documents: list[Document] = field(default_factory=list)
    sources_loaded: int = 0
    pdf_pages_read: int = 0
    warnings: list[str] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)


def clean_text(text: str) -> str:
    # Ne pas fusionner les colonnes, les paragraphes ou les titres Markdown.
    text = unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n"))
    text = text.removeprefix("\ufeff")
    return "\n".join(line.rstrip() for line in text.split("\n")).strip()


def selected_pages(ranges: list | None, total: int) -> list[int]:
    if ranges is None:
        return list(range(1, total + 1))
    if not isinstance(ranges, list) or not ranges:
        raise ValueError("Plages de pages vides ou invalides")
    pages = []
    for pair in ranges:
        if not isinstance(pair, list) or len(pair) != 2:
            raise ValueError(f"Plage invalide : {pair}")
        start, end = pair
        if type(start) is not int or type(end) is not int or not 1 <= start <= end <= total:
            raise ValueError(f"Plage hors limites : {pair}, total={total}")
        pages.extend(range(start, end + 1))
    if len(pages) != len(set(pages)):
        raise ValueError("Plages de pages chevauchantes")
    return sorted(pages)


def read_registry(base: Path) -> list[dict]:
    registry = json.loads((base / "sources.json").read_text(encoding="utf-8-sig"))
    sources = registry["sources"]
    if not isinstance(sources, list) or not sources:
        raise ValueError("Registre vide ou invalide")
    ids = [s["source_id"] for s in sources]
    paths = [s["path"] for s in sources]
    if len(set(ids)) != len(ids) or len(set(paths)) != len(paths):
        raise ValueError("Identifiants ou chemins dupliqués")
    for s in sources:
        for key in ("source_id", "path", "title", "language", "category", "source_type", "validation_status"):
            if not isinstance(s.get(key), str) or not s[key].strip():
                raise ValueError(f"Champ manquant ou invalide : {s.get('source_id')} / {key}")
        if set(s.get("reference_ids", [])) - set(ids):
            raise ValueError(f"Références inconnues : {s['source_id']}")
    return sources


def source_path(base: Path, source: dict) -> Path:
    path = (base / source["path"]).resolve()
    if not path.is_relative_to(base):
        raise ValueError("Chemin hors de la base documentaire")
    if not path.is_file() or path.stat().st_size == 0:
        raise ValueError("Fichier absent ou vide")
    return path


def build_document(source: dict, text: str, extractor: str, result: LoadResult,
                   page: int | None = None) -> Document | None:
    sid = source["source_id"]
    location = sid if page is None else f"{sid}, page {page}"
    content = clean_text(text)
    # Mesurer la quantité de texte indépendamment de la mise en page.
    char_count = len(" ".join(content.split()))
    if not content:
        result.warnings.append(f"{location} : aucun texte extrait; revue visuelle requise")
        return None
    flags = []
    if char_count < 100:
        flags.append("texte_court")
    if "\ufffd" in content or "\x00" in content:
        flags.append("encodage_suspect")
    if source["source_id"] == "ONSSA-003":
        flags.append("structure_reglementaire_a_verifier")
    if flags:
        result.warnings.append(f"{location} : {', '.join(flags)}")
    metadata = {k: source[k] for k in (
        "source_id", "path", "title", "organization", "language", "category",
        "source_type", "jurisdiction", "url", "publication_year", "validation_status"
    ) if isinstance(source.get(k), (str, int, float, bool))}
    metadata.update({
        "document_id": f"{sid}:p{page:04d}" if page is not None else sid,
        "extractor": extractor,
        "reference_ids": json.dumps(source.get("reference_ids", []), ensure_ascii=False),
        "quality_flags": ",".join(flags),
        "requires_review": bool(flags) or source["validation_status"] != "valide",
    })
    if page is not None:
        metadata["page"] = page
    if sid.startswith("STR-"):
        metadata["strategy_id"] = sid
    return Document(page_content=content, metadata=metadata)


def load_corpus(base: Path = KNOWLEDGE_BASE) -> LoadResult:
    base = Path(base).resolve()
    result = LoadResult()
    sources = read_registry(base)
    for source in sources:
        sid = source["source_id"]
        pending = []
        try:
            path = source_path(base, source)
            if path.suffix.lower() == ".pdf":
                reader = PdfReader(path)
                total = len(reader.pages)
                if source.get("pdf_page_count", total) != total:
                    raise ValueError(f"Nombre de pages inattendu : {total}")
                pages = selected_pages(source.get("page_ranges"), total)
                if sid == "FLW-001":
                    with pdfplumber.open(path) as pdf:
                        for page in pages:
                            text = pdf.pages[page - 1].extract_text(use_text_flow=True) or ""
                            result.pdf_pages_read += 1
                            doc = build_document(source, text, "pdfplumber_text_flow", result, page)
                            if doc is not None:
                                pending.append(doc)
                else:
                    for page in pages:
                        if sid == "ONSSA-003":
                            text = reader.pages[page - 1].extract_text(extraction_mode="layout") or ""
                            extractor = "pypdf_layout"
                        else:
                            text = reader.pages[page - 1].extract_text() or ""
                            extractor = "pypdf"
                        result.pdf_pages_read += 1
                        doc = build_document(source, text, extractor, result, page)
                        if doc is not None:
                            pending.append(doc)
            elif path.suffix.lower() == ".md":
                if source.get("page_ranges") is not None:
                    raise ValueError("Plages de pages non applicables au Markdown")
                doc = build_document(source, path.read_text(encoding="utf-8-sig"), "utf8", result)
                if doc is not None:
                    pending.append(doc)
            else:
                raise ValueError(f"Format non pris en charge : {path.suffix}")
            if not pending:
                raise ValueError("Aucun texte exploitable")
            result.documents.extend(pending)
            result.sources_loaded += 1
        except Exception as exc:
            result.errors.append(f"{sid} : {exc}")
    registered = {(base / s["path"]).resolve() for s in sources}
    for path in sorted(base.rglob("*")):
        if path.is_file() and path.suffix.lower() in {".md", ".pdf"} and path.resolve() not in registered:
            result.warnings.append(f"Fichier non référencé (ignoré) : {path.relative_to(base)}")
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, default=KNOWLEDGE_BASE)
    args = parser.parse_args()
    try:
        result = load_corpus(args.base)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f"ERREUR REGISTRE : {exc}")
        return 1
    print("=== DOCUMENT LOADER STOCKJUSTE ===")
    print(f"Corpus : {args.base.resolve()}")
    for sid in dict.fromkeys(doc.metadata["source_id"] for doc in result.documents):
        docs = [d for d in result.documents if d.metadata["source_id"] == sid]
        preview = next((d for d in docs if len(" ".join(d.page_content.split())) >= 100), docs[0])
        print(f"\n{sid} | {len(docs)} documents | {preview.metadata['extractor']}")
        print("Aperçu : " + " ".join(preview.page_content.split())[:220])
    print("\n=== BILAN ===")
    print(f"Sources chargees : {result.sources_loaded}")
    print(f"Pages PDF lues : {result.pdf_pages_read}")
    print(f"Documents textuels non vides : {len(result.documents)}")
    print(f"Documents necessitant une revue : {sum(d.metadata['requires_review'] for d in result.documents)}")
    print(f"Erreurs : {len(result.errors)} | Avertissements : {len(result.warnings)}")
    for warning in result.warnings:
        print(f"AVERTISSEMENT : {warning}")
    for error in result.errors:
        print(f"ERREUR : {error}")
    print("Preparation uniquement : aucune indexation ni modification du corpus ou de PostgreSQL.")
    return int(bool(result.errors))


if __name__ == "__main__":
    raise SystemExit(main())

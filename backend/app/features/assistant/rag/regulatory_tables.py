"""Extraction contrôlée de l'annexe ONSSA-003 (préparation uniquement).

Ne valide ni l'actualité du texte, ni l'aptitude sanitaire d'un lot.
Les autres PDF et le Document Loader restent inchangés.
"""
from __future__ import annotations

import argparse
import hashlib
import re
from collections import Counter
from pathlib import Path

import pdfplumber

from .document_loader import (
    Document, KNOWLEDGE_BASE, LoadResult,
    read_registry, selected_pages, source_path,
)

SOURCE_ID = "ONSSA-003"
# Empreinte du PDF de référence effectivement examiné. Une autre version
# nécessite une nouvelle revue des tableaux, même si le nom est identique.
EXPECTED_SHA256 = "16cc99003e4053893c0ec8299775f483f52fc666ddae3ff84949b2c5d7be02a4"
CATEGORIES = {
    "Viandes", "Laits et produits laitiers", "Produits de la Pêche",
    "Plats cuisinés", "Œufs et ovoproduits", "Produits d'épicerie",
    "Eaux et boissons",
}
SUBGROUP = "Semi conserves de poissons"
DURATION = re.compile(r"(?:≤\s*)?\d+\s+(?:jours?|mois)")


def normalize(text: str | None) -> str:
    return " ".join((text or "").split())


def split_variants(cell: str) -> tuple[str, list[str]]:
    # Une variante commence par un tiret en début de ligne; les lignes
    # suivantes sans tiret appartiennent à la même variante.
    pieces = re.split(r"(?m)^\s*-\s+", cell)
    return normalize(pieces[0]), [normalize(p) for p in pieces[1:]]


def temperature_values(cell: str, count: int) -> list[str]:
    if count == 1:
        return [normalize(cell)]
    # Seule formulation multiligne répétée dans les cellules à variantes
    # de cette annexe; ne jamais couper les conditions pH sur un saut de ligne.
    cell = re.sub(r"Selon les spécifications\s+du fabricant", "Selon les spécifications du fabricant", cell)
    return [normalize(line) for line in cell.splitlines() if line.strip()]


def extract_annex(base: Path = KNOWLEDGE_BASE) -> list[Document]:
    base = Path(base).resolve()
    source = next(s for s in read_registry(base) if s["source_id"] == SOURCE_ID)
    path = source_path(base, source)
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    if digest != EXPECTED_SHA256:
        raise ValueError("Version du PDF différente de la référence examinée; revue manuelle obligatoire.")
    docs: list[Document] = []
    category = subgroup = ""
    with pdfplumber.open(path) as pdf:
        if len(pdf.pages) != 4 or selected_pages(source.get("page_ranges"), 4) != [1, 2, 3, 4]:
            raise ValueError("L'arrêté de référence doit conserver ses quatre pages.")
        for page_no in (2, 3, 4):
            tables = pdf.pages[page_no - 1].extract_tables()
            if len(tables) != 1:
                raise ValueError(f"Page {page_no}: structure du tableau inattendue.")
            rows = tables[0]
            # Le PDF possède 3 colonnes utiles, mais pdfplumber détecte
            # également des colonnes techniques issues des cellules fusionnées.
            if len(rows) < 3 or normalize(rows[0][0]) != "Produits Alimentaires":
                raise ValueError(f"Page {page_no}: en-tête inattendu.")
            for row_no, row in enumerate(rows[2:], start=1):
                if len(row) != 7 or any(normalize(row[j]) for j in (2, 3, 5, 6)):
                    raise ValueError(f"Page {page_no}, ligne {row_no}: colonnes inattendues.")
                product, duration, temp = (row[j] or "" for j in (0, 1, 4))
                label = normalize(product).rstrip(":").strip()
                if not normalize(duration) and not normalize(temp):
                    if label in CATEGORIES:
                        category, subgroup = label, ""
                    elif label == SUBGROUP and category == "Produits de la Pêche":
                        subgroup = label
                    else:
                        raise ValueError(f"Rubrique inattendue: {label}")
                    continue
                if not category or not normalize(duration) or not normalize(temp):
                    raise ValueError(f"Page {page_no}, ligne {row_no}: donnée manquante.")
                parent, variants = split_variants(product)
                if variants:
                    names = [f"{parent.rstrip(':').strip()} — {v}" if parent else v for v in variants]
                else:
                    names = [normalize(product)]
                if subgroup:
                    if not parent and variants:
                        names = [f"{subgroup} — {n}" for n in names]
                    else:
                        subgroup = ""
                durations = [normalize(v) for v in duration.splitlines() if v.strip()]
                temperatures = temperature_values(temp, len(names))
                if len(names) != len(durations) or len(names) != len(temperatures):
                    raise ValueError(f"Page {page_no}, ligne {row_no}: variantes non alignées.")
                if not all(DURATION.fullmatch(d) for d in durations) or not all(temperatures):
                    raise ValueError(f"Page {page_no}, ligne {row_no}: valeurs inattendues.")
                for variant, (name, dlc, temperature) in enumerate(zip(names, durations, temperatures), 1):
                    # Texte fidèle au tableau, sans conversion de durée ni
                    # calcul de DLC à partir de la date de réception.
                    content = (
                        f"Arrêté conjoint n°1289-22 — annexe modifiée par n°2759-23\n"
                        f"Catégorie : {category}\nProduit : {name}\n"
                        f"Date limite de consommation (durée figurant dans le tableau) : {dlc}\n"
                        f"Température de conservation (libellé du tableau) : {temperature}\n"
                        "Document à valider. Ne pas prolonger la DLC indiquée sur le produit."
                    )
                    metadata = {k: source[k] for k in (
                        "source_id", "path", "title", "organization", "language", "category",
                        "source_type", "jurisdiction", "url", "publication_year", "validation_status"
                    ) if isinstance(source.get(k), (str, int, float, bool))}
                    metadata.update({
                        "document_id": f"{SOURCE_ID}:p{page_no:04d}:r{row_no:02d}:v{variant:02d}",
                        "page": page_no, "table_row": row_no, "variant": variant,
                        "food_category": category, "food_product": name,
                        "duration_text": dlc, "storage_condition_text": temperature,
                        "extractor": "pdfplumber_regulatory_table", "reference_ids": "[]",
                        "quality_flags": "revue_table_reglementaire_requise",
                        "requires_review": True, "atomic_chunk": True,
                        "source_sha256": digest,
                    })
                    docs.append(Document(page_content=content, metadata=metadata))
    expected = {2: 30, 3: 36, 4: 12}
    counts = dict(Counter(d.metadata["page"] for d in docs))
    if counts != expected or len({d.metadata['document_id'] for d in docs}) != len(docs):
        raise ValueError(f"Nombre d'entrées inattendu : {counts}")
    return docs


def replace_annex(result: LoadResult, base: Path = KNOWLEDGE_BASE) -> list[Document]:
    """Retourne des candidats, sans modifier le résultat d'origine ni le PDF.

    Les pages brutes 2-4 sont remplacées, la page 1 reste intacte. Une erreur
    d'extraction bloque l'opération; aucun repli vers les tableaux bruts.
    """
    if result.errors:
        raise ValueError("Le Document Loader contient des erreurs.")
    originals = [d for d in result.documents if d.metadata['source_id'] == SOURCE_ID]
    if sorted(d.metadata.get('page', 0) for d in originals) != [1, 2, 3, 4]:
        raise ValueError("Quatre pages ONSSA-003 attendues dans le Document Loader.")
    rows = extract_annex(base)
    prepared = []
    for d in result.documents:
        if d.metadata['source_id'] != SOURCE_ID:
            prepared.append(d)
        elif d.metadata.get('page') == 1:
            prepared.append(d)
            prepared.extend(rows)
    return prepared


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=KNOWLEDGE_BASE)
    parser.add_argument('--all', action='store_true', help='Afficher toutes les entrées pour revue')
    args = parser.parse_args()
    try:
        docs = extract_annex(args.base)
    except (ValueError, OSError, KeyError, StopIteration) as exc:
        print(f"ERREUR : {exc}")
        return 1
    print("=== TABLEAUX ONSSA-003 ===")
    for page, count in sorted(Counter(d.metadata['page'] for d in docs).items()):
        print(f"Page {page} : {count} entrées")
    for category, count in Counter(d.metadata['food_category'] for d in docs).items():
        print(f"{category} : {count}")
    print("\n=== APERÇUS POUR REVUE ===")
    for d in docs:
        if args.all or d.metadata['food_category'] == 'Eaux et boissons' or 'marinades' in d.metadata['food_product']:
            print(d.metadata['document_id'])
            print(d.page_content, '\n')
    print(f"Entrées structurées : {len(docs)}")
    print("Entrées à valider :", sum(d.metadata['requires_review'] for d in docs))
    print("Aucune indexation; aucun changement de fichier ou de PostgreSQL.")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

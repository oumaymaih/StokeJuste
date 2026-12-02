"""Diagnostic technique en lecture seule du corpus StockJuste."""
import argparse
import json
from pathlib import Path

from pypdf import PdfReader


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=Path(__file__).resolve().parents[1] / 'knowledge_base')
    args = parser.parse_args()
    base = args.base.resolve()
    errors, warnings = [], []
    successful = 0
    selected_total = 0
    try:
        sources = json.loads((base / 'sources.json').read_text(encoding='utf-8-sig'))['sources']
        ids = [s['source_id'] for s in sources]
        paths = [s['path'] for s in sources]
        if not sources:
            raise ValueError('Registre vide')
        if len(ids) != len(set(ids)) or len(paths) != len(set(paths)):
            raise ValueError('Identifiants ou chemins dupliqués')
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f'ERREUR registre : {exc}')
        return 1

    print(f'Corpus : {base}\nSources : {len(sources)}')
    for source in sources:
        sid = source['source_id']
        print(f'\n--- {sid} | {source["path"]} ---')
        try:
            path = (base / source['path']).resolve()
            if not path.is_relative_to(base):
                raise ValueError('Chemin hors du corpus')
            if not path.is_file() or path.stat().st_size == 0:
                raise ValueError('Fichier absent ou vide')
            if set(source.get('reference_ids', [])) - set(ids):
                raise ValueError('Références inconnues dans le registre')
            if path.suffix.lower() == '.pdf':
                reader = PdfReader(path)
                total = len(reader.pages)
                expected = source.get('pdf_page_count')
                if expected is not None and expected != total:
                    raise ValueError(f'Nombre de pages : {total}, attendu : {expected}')
                ranges = source.get('page_ranges')
                if ranges is None:
                    pages = list(range(1, total + 1))
                else:
                    pages = []
                    for start, end in ranges:
                        if not (1 <= start <= end <= total):
                            raise ValueError(f'Plage invalide : {start}-{end}')
                        pages.extend(range(start, end + 1))
                    if not pages or len(set(pages)) != len(pages):
                        raise ValueError('Plages vides ou chevauchantes')
                short_pages, suspect_pages, preview = [], [], ''
                char_count = 0
                for number in pages:
                    content = reader.pages[number - 1].extract_text() or ''
                    clean = ' '.join(content.split())
                    char_count += len(clean)
                    if len(clean) < 100:
                        short_pages.append(number)
                    if '\ufffd' in content or '\x00' in content:
                        suspect_pages.append(number)
                    if not preview and len(clean) >= 100:
                        preview = f'p. {number} : {clean[:220]}'
                if char_count == 0:
                    raise ValueError('Aucun texte extrait des pages sélectionnées')
                print(f'PDF : {total} pages | sélection : {len(pages)} | caractères : {char_count}')
                print(f'Aperçu : {preview or "aucune page avec au moins 100 caractères"}')
                if short_pages:
                    warnings.append(f'{sid} : pages peu textuelles (<100 caractères) : {short_pages}')
                if suspect_pages:
                    warnings.append(f'{sid} : caractères suspects aux pages {suspect_pages}')
                selected_total += len(pages)
            elif path.suffix.lower() == '.md':
                content = path.read_text(encoding='utf-8-sig').strip()
                if not content:
                    raise ValueError('Markdown vide ou uniquement composé d’espaces')
                print(f'Markdown UTF-8 : {len(content)} caractères')
                print(f'Aperçu : {" ".join(content.split())[:160]}')
                if '\ufffd' in content or '\x00' in content:
                    warnings.append(f'{sid} : caractères suspects')
            else:
                raise ValueError('Format non pris en charge')
            successful += 1
            print('OK technique')
        except Exception as exc:
            errors.append(f'{sid} : {exc}')
            print(f'ERREUR : {exc}')

    registered = { (base / p).resolve() for p in paths }
    extras = [str(p.relative_to(base)) for p in base.rglob('*') if p.is_file() and p.suffix.lower() in {'.pdf', '.md'} and p.resolve() not in registered]
    if extras:
        warnings.append(f'Documents non référencés : {extras}')
    print('\n=== BILAN ===')
    print(f'Documents lus : {successful}/{len(sources)}')
    print(f'Pages PDF sélectionnées et lues : {selected_total}')
    print(f'Erreurs : {len(errors)} | Avertissements : {len(warnings)}')
    for msg in errors:
        print(f'ERREUR : {msg}')
    for msg in warnings:
        print(f'AVERTISSEMENT : {msg}')
    print('Contrôle technique seulement : aucune validation juridique, sémantique ou de licence.')
    print('Aucun document ni statut modifié.')
    return int(bool(errors))


if __name__ == '__main__':
    raise SystemExit(main())

"""Embeddings E5 et audit de longueur. Aucun index ni accès PostgreSQL.

Exécution : python -m app.features.assistant.rag.embeddings
Les chunks candidats sont uniquement tokenisés, jamais indexés par ce module.
"""
from __future__ import annotations

import os
from collections import Counter
from pathlib import Path

import numpy as np
from dotenv import load_dotenv

DEFAULT_MODEL = 'intfloat/multilingual-e5-small'
DIMENSION = 384
MAX_TOKENS = 512
BATCH_SIZE = 16


class E5Embeddings:
    """Interface réutilisable embed_documents / embed_query.

    Le modèle chargé est partagé par les deux méthodes. Les entrées trop
    longues sont refusées plutôt que tronquées silencieusement.
    """

    def __init__(self, model=None):
        if model is None:
            load_dotenv(Path(__file__).resolve().parents[4] / '.env', override=False)
        self.model_name = os.getenv('EMBEDDING_MODEL', DEFAULT_MODEL).strip()
        if self.model_name != DEFAULT_MODEL:
            raise ValueError(f'Modèle non prévu : {self.model_name}. Attendu : {DEFAULT_MODEL}')
        if model is None:
            from sentence_transformers import SentenceTransformer
            model = SentenceTransformer(self.model_name, device='cpu', trust_remote_code=False)
        self.model = model
        self.tokenizer = model.tokenizer
        self.max_tokens = min(MAX_TOKENS, int(model.max_seq_length))
        if model.get_embedding_dimension() != DIMENSION:
            raise ValueError('Dimension du modèle inattendue')

    @staticmethod
    def _prefix(texts: list[str], kind: str) -> list[str]:
        if kind not in ('query', 'passage'):
            raise ValueError('Type de texte invalide')
        if any(not isinstance(t, str) or not t.strip() for t in texts):
            raise ValueError('Texte vide ou invalide')
        return [f'{kind}: {t}' for t in texts]

    def token_counts(self, texts: list[str], kind: str = 'passage') -> list[int]:
        """Compte les tokens réels, préfixe et tokens spéciaux inclus."""
        prefixed = self._prefix(texts, kind)
        counts = []
        for start in range(0, len(prefixed), 64):
            encoded = self.tokenizer(prefixed[start:start+64], add_special_tokens=True,
                                     truncation=False, padding=False, verbose=False)
            counts.extend(len(ids) for ids in encoded['input_ids'])
        return counts

    def _embed(self, texts: list[str], kind: str) -> list[list[float]]:
        if not texts:
            return []
        counts = self.token_counts(texts, kind)
        too_long = [(i, n) for i, n in enumerate(counts) if n > self.max_tokens]
        if too_long:
            raise ValueError(f'Entrées dépassant {self.max_tokens} tokens : {too_long}')
        vectors = np.asarray(self.model.encode(
            self._prefix(texts, kind), prompt='', batch_size=BATCH_SIZE,
            normalize_embeddings=True, convert_to_numpy=True,
            show_progress_bar=False,
        ))
        if vectors.shape != (len(texts), DIMENSION) or not np.isfinite(vectors).all():
            raise ValueError('Forme ou valeurs des embeddings invalides')
        if not np.allclose(np.linalg.norm(vectors, axis=1), 1.0, atol=1e-4):
            raise ValueError('Embeddings non normalisés')
        return vectors.tolist()

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed(texts, 'passage')

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], 'query')[0]


def main() -> int:
    from .chunking import prepare_chunks

    encoder = E5Embeddings()
    result = prepare_chunks()
    chunks = result.chunks
    if not chunks:
        raise ValueError('Aucun chunk candidat')
    counts = encoder.token_counts([c.page_content for c in chunks])
    oversized = [(c.metadata['chunk_id'], n) for c, n in zip(chunks, counts)
                 if n > encoder.max_tokens]
    print('=== EMBEDDINGS STOCKJUSTE ===')
    print('Modèle :', encoder.model_name)
    print('Device :', encoder.model.device)
    print('Dimension :', DIMENSION)
    print('Limite effective :', encoder.max_tokens)
    print('\n=== AUDIT DES TOKENS (sans vectorisation du corpus) ===')
    print('Chunks contrôlés :', len(chunks))
    print('Minimum :', min(counts))
    print('Moyenne :', round(sum(counts)/len(counts), 2))
    print('Médiane :', round(float(np.median(counts)), 2))
    print('Percentile 95 :', round(float(np.percentile(counts, 95)), 2))
    print('Maximum :', max(counts))
    print('Chunks hors limite :', len(oversized))
    for cid, n in oversized:
        print(f'HORS LIMITE : {cid} | {n} tokens')
    print('\nDistribution par tranches :')
    bins = Counter('1-128' if n <= 128 else '129-256' if n <= 256 else
                   '257-384' if n <= 384 else '385-512' if n <= 512 else '>512' for n in counts)
    for label in ('1-128', '129-256', '257-384', '385-512', '>512'):
        print(f'{label} : {bins[label]}')
    print('\n=== TEST VECTORIEL (textes fictifs, hors corpus) ===')
    question = 'Comment organiser la rotation des stocks selon les dates ?'
    examples = [
        'La rotation FEFO organise les lots selon leur date limite, en donnant la priorité aux dates les plus proches.',
        'First expired, first out means prioritizing inventory with the earliest expiration date.',
        'The planets of the solar system orbit the Sun.',
    ]
    q = np.asarray(encoder.embed_query(question))
    v = np.asarray(encoder.embed_documents(examples))
    scores = v @ q
    print('Forme question :', q.shape)
    print('Forme passages :', v.shape)
    print('Norme question :', round(float(np.linalg.norm(q)), 6))
    for label, score in zip(('FEFO FR', 'FEFO EN', 'Hors sujet'), scores):
        print(f'Similarité cosinus {label} : {score:.4f}')
    semantic_ok = bool(min(scores[:2]) > scores[2])
    print('Test de classement FR/EN :', 'OK' if semantic_ok else 'À examiner')
    print('Chunks indexables :', sum(bool(c.metadata.get('indexable')) for c in chunks))
    print('Aucune indexation ni modification de PostgreSQL ou des sources.')
    return int(bool(oversized) or not semantic_ok)


if __name__ == '__main__':
    raise SystemExit(main())

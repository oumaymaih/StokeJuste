"""StockJuste : couche Chroma locale, test isolé sans corpus non validé.

python -m app.features.assistant.rag.vector_store
"""
from __future__ import annotations

import json
from pathlib import Path
from uuid import uuid4

from .embeddings import E5Embeddings, DIMENSION, DEFAULT_MODEL

COLLECTION_TEST = 'stockjuste_test_fictif'
COLLECTION_PRODUCTION = 'stockjuste_knowledge_v1'


def scalar_metadata(metadata: dict) -> dict:
    """Préserve les métadonnées, sans valeurs nulles ou objets imbriqués."""
    return {k: v if isinstance(v, (str, int, float, bool)) else json.dumps(v, ensure_ascii=False, sort_keys=True)
            for k, v in metadata.items() if v is not None}


def require_approved(chunks) -> None:
    """Échec avant toute écriture si un seul chunk est encore candidat."""
    if not chunks:
        raise ValueError('Aucun chunk validé à indexer.')
    seen = set()
    for doc in chunks:
        m = doc.metadata
        cid = m.get('chunk_id')
        if (not cid or cid in seen or not doc.page_content.strip()
                or not m.get('source_id')
                or m.get('validation_status') != 'valide'
                or m.get('indexable') is not True
                or m.get('requires_review') is not False):
            raise ValueError(f'Chunk non admissible : {cid}')
        seen.add(cid)


class VectorStore:
    """Stockage et recherche. Les embeddings sont toujours calculés par E5."""

    def __init__(self, directory: Path, encoder: E5Embeddings, *, test: bool = False):
        import chromadb
        self.encoder = encoder
        self.test = test
        self.directory = Path(directory).resolve()
        self.client = chromadb.PersistentClient(path=str(self.directory))
        name = COLLECTION_TEST if test else COLLECTION_PRODUCTION
        expected = {'model': DEFAULT_MODEL, 'dimension': DIMENSION,
                    'mode': 'test_fictif' if test else 'production', 'metric': 'cosine'}
        self.collection = self.client.get_or_create_collection(
            name=name, embedding_function=None,
            configuration={'hnsw': {'space': 'cosine'}}, metadata=expected)
        if self.collection.metadata != expected:
            raise ValueError('Configuration de collection incompatible.')
        # Vérifier aussi la métrique effective, pas seulement le libellé.
        config = self.collection.configuration
        if config.get('hnsw', {}).get('space') != 'cosine':
            raise ValueError('Distance Chroma inattendue.')

    def add_approved(self, chunks) -> int:
        if self.test:
            raise ValueError('La collection de test est réservée aux textes fictifs.')
        chunks = list(chunks)
        require_approved(chunks)
        self._upsert([d.metadata['chunk_id'] for d in chunks],
                     [d.page_content for d in chunks],
                     [scalar_metadata(d.metadata) for d in chunks])
        return len(chunks)

    def _upsert(self, ids, texts, metadatas):
        if not ids or len(ids) != len(texts) or len(ids) != len(metadatas) or len(ids) != len(set(ids)):
            raise ValueError('Lot de documents incohérent.')
        # Vectoriser intégralement avant la première écriture (pas de troncature).
        vectors = self.encoder.embed_documents(texts)
        for i in range(0, len(ids), 64):
            self.collection.upsert(ids=ids[i:i+64], documents=texts[i:i+64],
                                   embeddings=vectors[i:i+64], metadatas=metadatas[i:i+64])

    def search(self, question: str, k: int = 5, where: dict | None = None) -> list[dict]:
        if type(k) is not int or not 1 <= k <= 50:
            raise ValueError('k doit être compris entre 1 et 50.')
        n = self.collection.count()
        if n == 0:
            return []
        # Le filtre obligatoire ne peut pas être remplacé par le filtre utilisateur.
        mandatory = {'demo': True} if self.test else {'$and': [
            {'validation_status': 'valide'}, {'indexable': True}, {'requires_review': False}]}
        filters = {'$and': [mandatory, where]} if where else mandatory
        result = self.collection.query(query_embeddings=[self.encoder.embed_query(question)],
            n_results=min(k, n), where=filters,
            include=['documents', 'metadatas', 'distances'])
        return [{'chunk_id': cid, 'text': text, 'metadata': meta,
                 'distance': float(dist), 'cosine_similarity': 1.0-float(dist)}
                for cid, text, meta, dist in zip(result['ids'][0], result['documents'][0],
                    result['metadatas'][0], result['distances'][0])]

    def count(self) -> int:
        return self.collection.count()


def main() -> int:
    from .document_loader import Document

    print('=== VECTOR STORE STOCKJUSTE — TEST ISOLÉ ===')
    candidate = Document('Texte fictif non validé', {'chunk_id': 'CANDIDAT',
        'source_id': 'FICTIF', 'validation_status': 'a_valider',
        'indexable': False, 'requires_review': True})
    try:
        require_approved([candidate])
    except ValueError:
        print('Blocage des candidats non validés : OK')
    else:
        raise AssertionError('Le contrôle de validation a échoué.')

    path = Path('reports_local') / 'chroma_test' / uuid4().hex
    encoder = E5Embeddings()
    store = VectorStore(path, encoder, test=True)
    ids = ['DEMO-FR', 'DEMO-EN', 'DEMO-HORS-SUJET']
    texts = [
        'La rotation FEFO organise les lots selon leur date limite, en donnant la priorité aux dates les plus proches.',
        'First expired, first out means prioritizing inventory with the earliest expiration date.',
        'The planets of the solar system orbit the Sun.',
    ]
    metas = [{'demo': True, 'language': lang, 'topic': topic}
             for lang, topic in [('fr', 'fefo'), ('en', 'fefo'), ('en', 'astronomie')]]
    store._upsert(ids, texts, metas)
    # Répéter l'upsert : pas de doublon sur les mêmes identifiants.
    store._upsert(ids, texts, metas)
    assert store.count() == 3
    print('Vecteurs stockés :', store.count())
    print('Upsert sans doublon : OK')
    # Réouverture de la collection depuis le chemin persistant.
    reopened = VectorStore(path, encoder, test=True)
    assert reopened.count() == 3
    print('Réouverture de la collection : OK')
    question = 'Comment organiser la rotation des stocks selon les dates ?'
    hits = reopened.search(question, k=3)
    for h in hits:
        print(f"{h['chunk_id']} | similarité cosinus : {h['cosine_similarity']:.4f}")
    assert {h['chunk_id'] for h in hits[:2]} == {'DEMO-FR', 'DEMO-EN'}
    print('Classement FR/EN : OK')
    filtered = reopened.search(question, k=3, where={'language': 'fr'})
    assert [h['chunk_id'] for h in filtered] == ['DEMO-FR']
    print('Filtrage par métadonnées : OK')
    print('Index documentaire réel : non créé')
    print('Dossier de test :', path.resolve())
    print('Aucune modification des sources ni de PostgreSQL.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

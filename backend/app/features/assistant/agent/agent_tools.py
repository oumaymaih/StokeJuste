"""StockJuste — adaptateurs d'outils en lecture pour les futurs nœuds LangGraph.
Aucun outil d'écriture, SQL libre ou sélection du commerce par le LLM.
Tests : python -m app.features.assistant.agent.agent_tools --check-sql --index <index>
Le contrôle SQL vérifie les signatures, sans ouvrir de session ni exécuter de requête.
"""
from __future__ import annotations

import argparse
import inspect
import json
import math
from copy import deepcopy
from datetime import date, datetime
from decimal import Decimal
from importlib import import_module
from pathlib import Path
from uuid import UUID, uuid4

from .agent_state import ContexteAlerte, AgentState


# Liste fermée. Aucun nom de module ou de fonction issu de la question.
SQL_SPECS = {
    'rechercher_produits': ('product_tools', ('recherche', 'categorie', 'est_perissable', 'limite')),
    'obtenir_produit': ('product_tools', ('id_produit',)),
    'rechercher_lots': ('stock_tools', ('id_produit', 'uniquement_disponibles', 'limite')),
    'obtenir_lot': ('stock_tools', ('id_lot',)),
    'rechercher_lots_a_risque': ('stock_tools', ('jours', 'inclure_perimes', 'limite')),
    'bilan_ventes_produit': ('sales_tools', ('id_produit', 'jours')),
    'obtenir_contexte_alerte': ('alert_tools', ('type_alerte', 'id_produit', 'id_lot', 'jours')),
    'analyser_risque_lot': ('risk_analysis_tools', ('id_lot', 'periode_ventes')),
    'diagnostiquer_risques_commerce': ('risk_analysis_tools', ('jours', 'periode_ventes', 'limite')),
}


def json_safe(value):
    """Préserve les décimaux exacts sous forme de chaînes, sans valeurs inventées."""
    def convert(obj):
        if isinstance(obj, (UUID, Decimal)):
            if isinstance(obj, Decimal) and not obj.is_finite():
                raise ValueError('Décimal non fini.')
            return str(obj)
        if isinstance(obj, (date, datetime)):
            return obj.isoformat()
        raise TypeError('Type de résultat non sérialisable.')
    return json.loads(json.dumps(value, default=convert, allow_nan=False, ensure_ascii=False))


def text(value, *, maximum=6000, optional=False):
    if value is None and optional:
        return None
    if not isinstance(value, str) or not value.strip() or len(value) > maximum:
        raise ValueError('Texte invalide.')
    return value.strip()


def integer(value, low, high):
    if type(value) is not int or not low <= value <= high:
        raise ValueError(f'Entier attendu entre {low} et {high}.')
    return value


def boolean(value, optional=False):
    if value is None and optional:
        return None
    if type(value) is not bool:
        raise ValueError('Booléen attendu.')
    return value


def uuid(value, optional=False):
    if value is None and optional:
        return None
    return UUID(str(value))


def load_sql_bindings():
    """Imports différés : le mode documentaire ne dépend pas de la connexion SQL."""
    root = 'app.features.assistant'
    session_factory = import_module(root + '.database').get_readonly_session
    functions = {name: getattr(import_module(root + '.tools.' + module), name)
                 for name, (module, _) in SQL_SPECS.items()}
    verify_sql_bindings(session_factory, functions)
    return session_factory, functions


def verify_sql_bindings(session_factory, functions):
    inspect.signature(session_factory).bind()
    for name, (_, keys) in SQL_SPECS.items():
        # Tous les paramètres envoyés sont explicites. Détection d'une divergence
        # d'interface avant l'ouverture d'une session.
        inspect.signature(functions[name]).bind(None, uuid4(), **dict.fromkeys(keys))


class CommerceTools:
    """Une instance par requête, liée au commerce autorisé par le backend.
    L'appelant doit authentifier et vérifier l'appartenance avant la construction.
    Ne pas exposer ce constructeur ou _call comme outil LLM.
    """
    def __init__(self, *, id_commerce_authentifie, bindings=None):
        self._commerce = uuid(id_commerce_authentifie)
        self._factory, self._functions = load_sql_bindings() if bindings is None else bindings
        verify_sql_bindings(self._factory, self._functions)

    @classmethod
    def from_state(cls, state: AgentState, *, bindings=None):
        # L'état doit avoir été créé par creer_etat côté serveur, pas fourni par le client.
        return cls(id_commerce_authentifie=state['id_commerce'], bindings=bindings)

    def _call(self, name, **kwargs):
        if name not in SQL_SPECS or set(kwargs) != set(SQL_SPECS[name][1]):
            raise ValueError('Outil ou arguments non autorisés.')
        with self._factory() as db:
            result = self._functions[name](db, self._commerce, **kwargs)
            return json_safe(result)

    def rechercher_produits(self, recherche=None, categorie=None, est_perissable=None, limite=30):
        return self._call('rechercher_produits', recherche=text(recherche, maximum=200, optional=True),
            categorie=text(categorie, maximum=200, optional=True),
            est_perissable=boolean(est_perissable, optional=True), limite=integer(limite, 1, 100))

    def obtenir_produit(self, id_produit):
        return self._call('obtenir_produit', id_produit=uuid(id_produit))

    def rechercher_lots(self, id_produit=None, uniquement_disponibles=True, limite=100):
        return self._call('rechercher_lots', id_produit=uuid(id_produit, optional=True),
                          uniquement_disponibles=boolean(uniquement_disponibles), limite=integer(limite, 1, 100))

    def obtenir_lot(self, id_lot):
        return self._call('obtenir_lot', id_lot=uuid(id_lot))

    def rechercher_lots_a_risque(self, jours=7, inclure_perimes=True, limite=100):
        return self._call('rechercher_lots_a_risque', jours=integer(jours, 0, 30),
                          inclure_perimes=boolean(inclure_perimes), limite=integer(limite, 1, 100))

    def bilan_ventes_produit(self, id_produit, jours=30):
        return self._call('bilan_ventes_produit', id_produit=uuid(id_produit), jours=integer(jours, 1, 90))

    def obtenir_contexte_alerte(self, contexte: ContexteAlerte, jours=7):
        if not isinstance(contexte, ContexteAlerte):
            raise TypeError('ContexteAlerte validé requis.')
        return self._call('obtenir_contexte_alerte', type_alerte=contexte.type_alerte,
                          id_produit=contexte.id_produit, id_lot=contexte.id_lot, jours=integer(jours, 0, 30))

    def analyser_risque_lot(self, id_lot, periode_ventes=30):
        return self._call('analyser_risque_lot', id_lot=uuid(id_lot), periode_ventes=integer(periode_ventes, 1, 90))

    def diagnostiquer_risques_commerce(self, jours=7, periode_ventes=30, limite=100):
        return self._call('diagnostiquer_risques_commerce', jours=integer(jours, 0, 30),
                          periode_ventes=integer(periode_ventes, 1, 90), limite=integer(limite, 1, 100))


class KnowledgeTools:
    """Services documentaires partagés, sans état propre à un commerçant."""
    def __init__(self, retriever, reasoner):
        self.retriever = retriever
        self.reasoner = reasoner

    @classmethod
    def open(cls, index: Path, review: Path, base: Path):
        from ..rag.retriever import StrategyRetriever
        from ..rag.retriever_v2 import HybridStrategyRetriever
        from ..knowledge_graph.graph_builder import build_graph
        from ..knowledge_graph.graph_tools import GraphTools
        from ..knowledge_graph.graph_reasoner import GraphReasoner
        graph = GraphTools(build_graph(base, review))
        hybrid = HybridStrategyRetriever(StrategyRetriever.open(index, review))
        if {s['id'] for s in graph.lister_strategies()} != set(hybrid.groups):
            raise ValueError('Catalogue graphe/index incohérent.')
        return cls(hybrid, GraphReasoner(graph))

    def rechercher_fiches(self, question, max_strategies=2):
        return json_safe(self.retriever.retrieve(text(question), max_strategies=integer(max_strategies, 1, 5)))

    def rechercher_graphe(self, question, situations=None):
        if situations is not None:
            if not isinstance(situations, list) or len(situations) > 19:
                raise ValueError('Liste de situations invalide.')
            for s in situations:
                text(s, maximum=100)
        return json_safe(self.reasoner.raisonner(text(question), situations))

    def obtenir_strategie(self, strategie_id):
        sid = text(strategie_id, maximum=30)
        return json_safe(self.reasoner.tools.obtenir_strategie(sid))

    def obtenir_fiche_complete(self, strategie_id):
        # Expansion exacte d'un candidat du graphe, même absent du Top 2 V2.
        sid = text(strategie_id, maximum=30)
        group = self.retriever.groups.get(sid)
        if not group:
            raise ValueError('Fiche non disponible dans l’index approuvé.')
        return json_safe({'strategy_id': sid, 'source_id': sid,
                          'title': group[0]['metadata']['title'],
                          'reference_ids': json.loads(group[0]['metadata'].get('reference_ids', '[]')),
                          'chunks': deepcopy(group), 'applicability_verified': False,
                          'retrieval_method': 'identifiant_exact'})


def verifier():
    from contextlib import contextmanager
    from types import SimpleNamespace
    from .agent_state import DemandeAgent, creer_etat
    trace = []
    @contextmanager
    def session():
        trace.append('open')
        try:
            yield 'fake-db'
        finally:
            trace.append('close')
    def fake(name):
        def call(db, commerce, **kwargs):
            trace.append((name, db, commerce, kwargs))
            return {'commerce': commerce, 'quantite': 0, 'prix': Decimal('12.50'), 'date': date(2026, 12, 2)}
        return call
    bindings = session, {name: fake(name) for name in SQL_SPECS}
    commerce_a, commerce_b, produit, lot = uuid4(), uuid4(), uuid4(), uuid4()
    a = CommerceTools.from_state(creer_etat(DemandeAgent(mode='conversation_libre', question='Stock ?'), id_commerce_authentifie=commerce_a), bindings=bindings)
    b = CommerceTools(id_commerce_authentifie=commerce_b, bindings=bindings)
    alerte = ContexteAlerte(type_alerte='peremption', id_produit=produit, id_lot=lot)
    calls = [a.rechercher_produits, lambda:a.obtenir_produit(produit), a.rechercher_lots,
             lambda:a.obtenir_lot(lot), a.rechercher_lots_a_risque, lambda:a.bilan_ventes_produit(produit),
             lambda:a.obtenir_contexte_alerte(alerte), lambda:a.analyser_risque_lot(lot), a.diagnostiquer_risques_commerce]
    for call in calls:
        result = call()
        assert result['commerce'] == str(commerce_a) and result['quantite'] == 0 and result['prix'] == '12.50'
    assert b.rechercher_produits()['commerce'] == str(commerce_b)
    assert trace.count('open') == trace.count('close') == 10
    assert [v[0] for v in trace if isinstance(v, tuple)][:9] == list(SQL_SPECS)
    print('Neuf adaptateurs SQL/risques, isolation et sessions : OK (simulations)')
    invalid = [lambda:a.rechercher_produits(limite=0), lambda:a.rechercher_lots(uniquement_disponibles='oui'),
               lambda:a.obtenir_lot('invalide'), lambda:a.bilan_ventes_produit(produit, jours=True),
               lambda:a.rechercher_produits(id_commerce=commerce_b), lambda:a._call('DELETE'),
               lambda:a.obtenir_contexte_alerte({'id_produit':str(produit)}), lambda:a.analyser_risque_lot(lot, periode_ventes=91)]
    before = len(trace)
    for call in invalid:
        try: call()
        except (ValueError, TypeError): pass
        else: raise AssertionError('Argument invalide accepté.')
    assert len(trace) == before
    print('Appels invalides bloqués avant session : 8/8')
    def fail(db, commerce, **kwargs):
        raise RuntimeError('simulation')
    c = CommerceTools(id_commerce_authentifie=commerce_a, bindings=(session, {**bindings[1], 'obtenir_lot':fail}))
    try: c.obtenir_lot(lot)
    except RuntimeError: pass
    else: raise AssertionError('Erreur masquée.')
    assert trace[-1] == 'close'
    print('Fermeture de session sur erreur : OK (simulation)')
    r = SimpleNamespace(groups={'STR-002':[{'chunk_id':'test','text':'Conditions fictives', 'metadata':{'title':'FEFO','reference_ids':'[]'}}]},
                        retrieve=lambda q, max_strategies: [{'question':q, 'max':max_strategies}])
    reasoner = SimpleNamespace(raisonner=lambda q,s: {'question':q,'situations':s}, tools=SimpleNamespace(obtenir_strategie=lambda sid:{'id':sid}))
    k = KnowledgeTools(r, reasoner)
    assert k.rechercher_fiches(' FEFO ')[0]['question'] == 'FEFO'
    assert k.rechercher_graphe('test', ['SIT:plusieurs_lots_dates'])['situations'] == ['SIT:plusieurs_lots_dates']
    assert k.obtenir_strategie('STR-002')['id'] == 'STR-002'
    fiche = k.obtenir_fiche_complete('STR-002'); fiche['chunks'][0]['text'] = 'modifié'
    assert r.groups['STR-002'][0]['text'] == 'Conditions fictives'
    try: k.obtenir_fiche_complete('STR-999')
    except ValueError: pass
    else: raise AssertionError('Fiche inconnue acceptée.')
    print('Adaptateurs documentaires et expansion par ID : OK (simulations)')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check-sql', action='store_true')
    parser.add_argument('--index', type=Path)
    parser.add_argument('--review', type=Path, default=Path('reports_local/validation_sources.json'))
    parser.add_argument('--base', type=Path, default=Path(__file__).resolve().parents[1]/'knowledge_base')
    args = parser.parse_args()
    print('=== STOCKJUSTE : AGENT TOOLS ===')
    verifier()
    if args.check_sql:
        load_sql_bindings()
        print('Imports et signatures SQL/risques réels : 9/9 (aucune session ouverte)')
    if args.index:
        tools = KnowledgeTools.open(args.index, args.review, args.base)
        hits = tools.rechercher_fiches('Comment organiser la rotation FEFO dans mon rayon ?')
        graph = tools.rechercher_graphe('Deux arrivages ont des dates différentes.', ['SIT:plusieurs_lots_dates'])
        fiche = tools.obtenir_fiche_complete('STR-002')
        detail = tools.obtenir_strategie('STR-002')
        assert len(hits) == 2 and all(len(h['chunks']) == 9 for h in hits)
        assert any(c['strategie_id']=='STR-002' for c in graph['candidats'])
        assert len(fiche['chunks']) == 9 and detail['strategie']['id'] == 'STR-002'
        print('Vector RAG V2 réel :', ', '.join(h['strategy_id'] for h in hits))
        print('Knowledge Graph réel :', ', '.join(c['strategie_id'] for c in graph['candidats']))
        print('Fiche STR-002 exacte : 9 fragments; contexte graphe : OK')
    print('Aucun appel Groq, aucune requête SQL, aucune réindexation.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

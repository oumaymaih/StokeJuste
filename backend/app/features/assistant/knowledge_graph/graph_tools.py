"""StockJuste — accès en lecture au Knowledge Graph métier.
Les résultats sont des pistes conditionnelles, pas des décisions sanitaires.
La reconnaissance des situations depuis le langage naturel relève de l'étape suivante.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import networkx as nx

from .graph_builder import BASE, REVIEW, build_graph


class GraphTools:
    """Interrogation déterministe d'un graphe construit par graph_builder."""

    def __init__(self, graph: nx.DiGraph):
        self.graph = graph

    def _node(self, node_id: str, kind: str) -> dict[str, Any]:
        if not isinstance(node_id, str) or node_id not in self.graph:
            raise ValueError(f'Identifiant inconnu : {node_id!r}')
        node = self.graph.nodes[node_id]
        if node.get('type') != kind:
            raise ValueError(f'{node_id}: type attendu {kind}.')
        return {'id': node_id, **dict(node)}

    def _out(self, node_id: str, relation: str, kind: str) -> list[dict]:
        return [
            {'noeud': self._node(target, kind), 'relation': dict(edge)}
            for _, target, edge in sorted(self.graph.out_edges(node_id, data=True), key=lambda x:x[1])
            if edge.get('relation') == relation
        ]

    def lister_situations(self) -> list[dict]:
        return [self._node(n, 'situation') for n in sorted(self.graph)
                if self.graph.nodes[n].get('type') == 'situation']

    def lister_strategies(self) -> list[dict]:
        return [{'id':n, 'label':self.graph.nodes[n]['label']}
                for n in sorted(self.graph) if self.graph.nodes[n].get('type') == 'strategie']

    def obtenir_strategie(self, strategy_id: str) -> dict:
        node = self._node(strategy_id, 'strategie')
        return {
            'strategie': node,
            'situations': [
                {'noeud': self._node(origin, 'situation'), 'relation':dict(edge)}
                for origin, _, edge in sorted(self.graph.in_edges(strategy_id, data=True), key=lambda x:x[0])
                if edge.get('relation') == 'ORIENTE_VERS'
            ],
            'categories': self._out(strategy_id, 'APPARTIENT_A', 'categorie'),
            'donnees_necessaires': self._out(strategy_id, 'NECESSITE', 'donnee'),
            'contraintes': self._out(strategy_id, 'SOUMISE_A', 'contrainte'),
            'indicateurs': self._out(strategy_id, 'EVALUEE_PAR', 'indicateur'),
            'references': self._out(strategy_id, 'CITE', 'reference'),
            'applicabilite_verifiee': False,
            'autorisation_vente_ou_don': False,
        }

    def obtenir_strategies_associees(self, strategy_id: str) -> list[dict]:
        self._node(strategy_id, 'strategie')
        return [{'strategie_id': item['noeud']['id'],
                 'label': item['noeud']['label'],
                 'relation': item['relation'], 'automatique': False}
                for item in self._out(strategy_id, 'ASSOCIEE_A', 'strategie')]

    def rechercher_strategies_par_situation(self, situation_id: str) -> dict:
        # Identifiant exact, avec ou sans le préfixe SIT:. Pas de recherche floue.
        if not isinstance(situation_id, str):
            raise ValueError('Identifiant de situation textuel attendu.')
        node_id = situation_id if situation_id.startswith('SIT:') else 'SIT:' + situation_id
        situation = self._node(node_id, 'situation')
        items = self._out(node_id, 'ORIENTE_VERS', 'strategie')
        # Priorité de présentation uniquement, pas de décision d'éligibilité.
        if situation.get('vigilance'):
            items.sort(key=lambda x: (x['noeud']['id'] != 'STR-010', x['noeud']['id']))
        return {
            'situation': situation,
            'vigilance': bool(situation.get('vigilance')),
            'candidats': [
                {'strategie_id': i['noeud']['id'], 'label': i['noeud']['label'],
                 'chemin': [node_id, 'ORIENTE_VERS', i['noeud']['id']],
                 'relation': i['relation'],
                 'detail': self.obtenir_strategie(i['noeud']['id'])}
                for i in items
            ],
            'applicabilite_verifiee': False,
            'autorisation_vente_ou_don': False,
            'note': ('Vigilance: examiner le retrait et suspendre les actions de vente/don en attendant la vérification.'
                     if situation.get('vigilance') else 'Candidats à vérifier selon les données et les conditions des fiches.'),
        }


def verifier(tools: GraphTools) -> None:
    situations = tools.lister_situations()
    strategies = tools.lister_strategies()
    print('=== GRAPH TOOLS STOCKJUSTE ===')
    print('Situations disponibles :', len(situations))
    print('Strategies disponibles :', len(strategies))
    for s in situations:
        r = tools.rechercher_strategies_par_situation(s['id'])
        if not r['candidats'] or r['autorisation_vente_ou_don']:
            raise ValueError('Situation sans candidat ou autorisation inattendue.')
        if s['vigilance'] and r['candidats'][0]['strategie_id'] != 'STR-010':
            raise ValueError('Priorité de vigilance incorrecte.')
    for s in strategies:
        d = tools.obtenir_strategie(s['id'])
        if not all(d[key] for key in ('situations', 'categories', 'donnees_necessaires', 'contraintes', 'indicateurs', 'references')):
            raise ValueError(f'Contexte incomplet : {s["id"]}')
        if any(ref['noeud']['evidence_verified'] is not False for ref in d['references']):
            raise ValueError('Référence certifiée de manière inattendue.')
        if any(a['automatique'] for a in tools.obtenir_strategies_associees(s['id'])):
            raise ValueError('Association automatique interdite.')
        json.dumps(d, ensure_ascii=False)
    for sid in ('surstock', 'plusieurs_lots_dates', 'surstock_recurrent', 'emballage_abime', 'rupture_froid'):
        r = tools.rechercher_strategies_par_situation(sid)
        print(sid, '->', ', '.join(c['strategie_id'] for c in r['candidats']), '| vigilance:', r['vigilance'])
    d = tools.obtenir_strategie('STR-002')
    print('Donnees FEFO :', ', '.join(x['noeud']['label'] for x in d['donnees_necessaires']))
    print('Strategies associees FEFO :', ', '.join(a['strategie_id'] for a in tools.obtenir_strategies_associees('STR-002')))
    for fn, arg in [(tools.obtenir_strategie, 'STR-999'), (tools.obtenir_strategie, 'SIT:surstock'),
                    (tools.rechercher_strategies_par_situation, 'inconnue')]:
        try:
            fn(arg)
        except ValueError:
            continue
        raise ValueError('Identifiant invalide non bloque.')
    print(f'Situations controlees : {len(situations)}/{len(situations)}')
    print(f'Contextes complets : {len(strategies)}/{len(strategies)}')
    print('Priorite de vigilance : OK')
    print('Identifiants invalides bloques : OK')
    print('References externes non certifiees : OK')
    print('Aucune modification du graphe, de ChromaDB ou de PostgreSQL.')


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base', type=Path, default=BASE)
    p.add_argument('--review', type=Path, default=REVIEW)
    args = p.parse_args()
    try:
        verifier(GraphTools(build_graph(args.base, args.review)))
        return 0
    except (ValueError, KeyError, TypeError, OSError, AttributeError) as exc:
        print('ERREUR :', exc)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())

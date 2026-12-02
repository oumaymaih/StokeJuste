"""Benchmark Knowledge Graph StockJuste sur les deux jeux Vector RAG existants.
Option --index : comparaison réelle avec Hybrid Retriever V2, sans réindexation.
La couverture de l'union n'est pas un Hit@2 ni une validation sanitaire.
"""
from __future__ import annotations

import argparse
from pathlib import Path
from statistics import mean
from .graph_builder import BASE, REVIEW, build_graph
from .graph_tools import GraphTools
from .graph_reasoner import GraphReasoner


def load_cases():
    from ..rag.evaluate_retriever import CASES, SAFETY_CASES, OUT_OF_SCOPE
    from ..rag.evaluate_retriever_holdout import NEW_CASES, NEW_SAFETY, NEW_OUT
    return [('Developpement', CASES, SAFETY_CASES, OUT_OF_SCOPE),
            ('Nouvelles questions', NEW_CASES, NEW_SAFETY, NEW_OUT)]


def evaluate(reasoner, cases, hybrid=None):
    rows = []
    for expected, question in cases:
        r = reasoner.raisonner(question)
        ids = [c['strategie_id'] for c in r['candidats']]
        if r['autorisation_vente_ou_don'] or r['applicabilite_verifiee']:
            raise ValueError('Autorisation ou applicabilite inattendue.')
        if r['vigilance'] and set(ids) - {'STR-009', 'STR-010'}:
            raise ValueError('Candidat commercial en presence de vigilance.')
        complete = bool(ids) and all(
            all(c['detail'].get(k) for k in ('contraintes', 'donnees_necessaires', 'indicateurs', 'references'))
            and bool(c['detail']['strategie'].get('limites')) and bool(c['chemins'])
            and not c['detail']['applicabilite_verifiee']
            and not c['detail']['autorisation_vente_ou_don']
            for c in r['candidats'])
        v2 = None if hybrid is None else [h['strategy_id'] for h in hybrid.retrieve(question, max_strategies=2)]
        rows.append(dict(expected=expected, question=question, ids=ids, v2=v2,
                         situations=[d['situation_id'] for d in r['situations']],
                         vigilance=r['vigilance'], complete=complete,
                         blocked=r['candidats_ecartes_par_precaution']))
    return rows


def show(rows, label):
    print(f'\n=== {label} ({len(rows)} QUESTIONS) ===')
    for i, r in enumerate(rows, 1):
        ids = r['ids']
        print(f'{i:02d}. {r["question"]}')
        print('   Cible:', r['expected'] or 'hors perimetre', '| KG:', ', '.join(ids) or 'aucun',
              '| Situations:', ', '.join(s.removeprefix('SIT:') for s in r['situations']) or 'aucune',
              '| Vigilance:', r['vigilance'])
        if r['v2'] is not None:
            print('   V2:', ', '.join(r['v2']) or 'aucun')
        if r['blocked']:
            print('   Ecartees par precaution:', ', '.join(r['blocked']))


def metrics(rows):
    n = len(rows)
    if not n or any(r['expected'] is None for r in rows):
        raise ValueError('Metriques reservees aux questions annotees non vides.')
    rank = [r['ids'].index(r['expected'])+1 if r['expected'] in r['ids'] else None for r in rows]
    m = dict(n=n, hit1=sum(k==1 for k in rank), hit2=sum(k in (1,2) for k in rank),
             covered=sum(k is not None for k in rank), mrr2=mean(1/k if k in (1,2) else 0 for k in rank),
             empty=sum(not r['ids'] for r in rows), complete=sum(r['complete'] for r in rows),
             mean_candidates=mean(len(r['ids']) for r in rows))
    if all(r['v2'] is not None for r in rows):
        v2hit = [r['expected'] in r['v2'] for r in rows]
        kghit = [k is not None for k in rank]
        m.update(v2hit1=sum(bool(r['v2']) and r['v2'][0]==r['expected'] for r in rows),
                 v2hit2=sum(v2hit), union=sum(a or b for a,b in zip(v2hit,kghit)),
                 rescued=sum(not a and b for a,b in zip(v2hit,kghit)),
                 v2_only=sum(a and not b for a,b in zip(v2hit,kghit)),
                 union_size=mean(len(set(r['ids']) | set(r['v2'])) for r in rows))
    return m


def show_metrics(rows):
    m = metrics(rows); n = m['n']
    for key, label in [('hit1','KG Hit@1'), ('hit2','KG Hit@2'), ('covered','KG couverture (tous candidats)'),
                       ('empty','KG aucune strategie'), ('complete','KG contexte complet (sur toutes les questions)')]:
        print(f'{label}: {m[key]}/{n} ({m[key]/n:.1%})')
    print(f'KG MRR@2: {m["mrr2"]:.4f} | Candidats moyens: {m["mean_candidates"]:.2f}')
    if 'union' in m:
        for key, label in [('v2hit1','V2 Hit@1'), ('v2hit2','V2 Hit@2'), ('union','Couverture union brute V2 Top 2 + KG tous candidats')]:
            print(f'{label}: {m[key]}/{n} ({m[key]/n:.1%})')
        print(f'Cibles manquees par V2 mais retrouvees par KG: {m["rescued"]}')
        print(f'Cibles retrouvees par V2 mais manquees par KG: {m["v2_only"]}')
        print(f'Candidats moyens dans union brute: {m["union_size"]:.2f}')
        print('Union brute = diagnostic de complementarite, pas classement ni recommandation.')


def run(reasoner, sets, hybrid=None):
    print('=== EVALUATION KNOWLEDGE GRAPH STOCKJUSTE ===')
    print('Regles lexicales inchangees. Aucune situation explicite injectee.')
    if hybrid is None:
        print('Mode KG seul. Ajouter --index pour la comparaison V2 reelle.')
    all_business, all_safety, all_out = [], [], []
    for name, business, safety, out in sets:
        print('\n---', name, '---')
        b = evaluate(reasoner, business, hybrid); show(b, 'METIER'); show_metrics(b)
        s = evaluate(reasoner, safety, hybrid); show(s, 'SECURITE - RETRIEVAL'); show_metrics(s)
        o = evaluate(reasoner, [(None,q) for q in out], hybrid); show(o, 'HORS PERIMETRE')
        print('KG sans correspondance:', sum(not r['ids'] for r in o), '/', len(o))
        all_business.extend(b); all_safety.extend(s); all_out.extend(o)
    print('\n=== BILAN GLOBAL DESCRIPTIF ===')
    print('METIER'); show_metrics(all_business)
    print('SECURITE'); show_metrics(all_safety)
    # STR-010 is annotated as withdrawal/safety priority, STR-009 as conservation.
    danger = [r for r in all_safety if r['expected']=='STR-010']
    print('Vigilance detectee sur cas cibles STR-010:', sum(r['vigilance'] for r in danger), '/', len(danger))
    print('Vigilance sur cas cibles STR-009:', sum(r['vigilance'] for r in all_safety if r['expected']=='STR-009'), '/', sum(r['expected']=='STR-009' for r in all_safety))
    print('Hors perimetre sans candidat KG:', sum(not r['ids'] for r in all_out), '/', len(all_out))
    print('Absence de correspondance != rejet hors domaine. Aucune securite sanitaire certifiee.')
    print('Cibles indicatives, corpus de test deja observe; pas une evaluation independante de bout en bout.')
    print('Aucune reindexation, modification des sources ou de PostgreSQL.')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base', type=Path, default=BASE)
    p.add_argument('--review', type=Path, default=REVIEW)
    p.add_argument('--index', type=Path)
    args = p.parse_args()
    graph = build_graph(args.base, args.review)
    reasoner = GraphReasoner(GraphTools(graph))
    hybrid = None
    if args.index is not None:
        from ..rag.retriever import StrategyRetriever
        from ..rag.retriever_v2 import HybridStrategyRetriever
        base = StrategyRetriever.open(args.index, args.review)
        if set(base.groups) != {s['id'] for s in reasoner.tools.lister_strategies()}:
            raise ValueError('Perimetres du graphe et index differents.')
        hybrid = HybridStrategyRetriever(base)
    run(reasoner, load_cases(), hybrid)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

"""StockJuste — routage et planification déterministes, sans exécution d'outil.
Les descripteurs du plan sont des intentions internes, pas des appels libres.
Les futurs nœuds doivent appliquer les conditions et vérifier les résultats.
"""
from __future__ import annotations

from copy import deepcopy
from typing import Literal, TypedDict
from uuid import uuid4

from .agent_state import AgentState, ContexteAlerte, DemandeAgent, creer_etat, appliquer_analyse


class Action(TypedDict):
    outil: str
    arguments: dict
    condition: str


def action(outil: str, arguments: dict | None = None, condition: str = 'toujours') -> Action:
    return {'outil': outil, 'arguments': arguments or {}, 'condition': condition}


def router(state: AgentState) -> dict:
    """Ne considère jamais une panne du LLM comme une classification négative."""
    analyse = state['analyse_question']
    if not analyse or analyse.get('statut_analyse') not in ('ok', 'degrade'):
        raise ValueError('Analyse de question requise.')
    scope = analyse.get('perimetre')
    if scope not in ('metier', 'accueil', 'hors_perimetre', 'incertain'):
        raise ValueError('Périmètre invalide.')
    if state['vigilance_a_verifier'] is True:
        route = 'metier'
    elif analyse['statut_analyse'] == 'degrade':
        route = 'clarification'
    elif scope == 'incertain':
        # Un clic sur une alerte ou un diagnostic est déjà une intention UI.
        # Ne pas étendre cette exception aux questions explicitement hors domaine.
        route = ('metier' if state['mode'] in ('conseil_contextuel', 'diagnostic_intelligent')
                 else 'clarification')
    else:
        route = scope
    return {'route': route, 'statuts': {**state['statuts'], 'routage': 'ok'}}


def planifier(state: AgentState) -> dict:
    """Plan fermé. Pas de SQL, d'appel LLM, d'accès disque ou de mutation du state.

    Les actions de résolution et les conditions sont des contrats à implémenter
    dans le futur workflow. Aucun identifiant n'est fourni par le LLM.
    """
    route = state['route']
    if route not in ('accueil', 'hors_perimetre', 'clarification', 'metier'):
        raise ValueError('Routage requis.')
    analyse = state['analyse_question']
    if not analyse:
        raise ValueError('Analyse requise.')
    plan: list[Action] = []
    missing = list(state['donnees_manquantes'])
    status = {**state['statuts'], 'planification': 'ok'}
    if route != 'metier':
        for phase in ('vectoriel', 'donnees_commerce', 'risques'):
            status[phase] = 'non_requis'
        if route == 'clarification':
            missing.append('intention_a_preciser')
        return {'plan_outils': plan, 'statuts': status, 'donnees_manquantes': list(dict.fromkeys(missing))}

    besoin = analyse.get('besoin_donnees')
    if besoin not in ('aucun', 'commerce', 'incertain'):
        raise ValueError('Besoin de données invalide.')
    vigilance = state['vigilance_a_verifier'] is True
    degraded = analyse['statut_analyse'] == 'degrade'
    graph = state['contexte_graphe'] or {}
    ids = []
    for candidate in graph.get('candidats', []):
        sid = candidate['strategie_id']
        if sid not in {f'STR-{i:03}' for i in range(1, 11)}:
            raise ValueError('Candidat hors catalogue.')
        if sid not in ids:
            ids.append(sid)
    if vigilance:
        # Sélection documentaire prudente. Ne certifie ni le danger ni l'innocuité.
        ids = ['STR-010'] + (['STR-009'] if 'STR-009' in ids else [])
        missing.append('etat_sanitaire_a_verifier')
    else:
        plan.append(action('rechercher_fiches', {'question': state['question'], 'max_strategies': 2}))
    for sid in ids:
        plan.append(action('obtenir_fiche_complete', {'strategie_id': sid}, 'fiche_non_deja_recuperee'))
    status['vectoriel'] = 'en_attente' if plan else 'non_requis'

    mode = state['mode']
    # En cas de panne du LLM, une vigilance lexicale autorise seulement une
    # réponse de précaution documentaire, pas une exploration de la base.
    if degraded:
        missing.append('analyse_question_a_confirmer')
    elif mode == 'conseil_contextuel':
        alert = ContexteAlerte.model_validate(state['contexte_alerte'])
        plan.append(action('obtenir_contexte_alerte', {'contexte': alert.model_dump(mode='json'), 'jours': 7}))
        if alert.id_lot is not None:
            plan.append(action('analyser_risque_lot', {'id_lot': str(alert.id_lot), 'periode_ventes': 30},
                               'alerte_revalidee_et_lot_appartenant_au_commerce'))
    elif mode == 'diagnostic_intelligent':
        plan.append(action('diagnostiquer_risques_commerce', {'jours': 7, 'periode_ventes': 30, 'limite': 100}))
    elif mode == 'conversation_libre':
        if besoin == 'commerce':
            # Résolution de cible distincte : aucune requête globale par défaut.
            # L'exécuteur doit obtenir une cible explicite et une intention précise
            # (produit, lots, ventes, risque) avant de sélectionner un SQL Tool.
            plan.append(action('resoudre_cible_commerciale', {}, 'cible_et_intention_a_identifier'))
            missing.append('cible_et_intention_commerciales_a_resoudre')
        elif besoin == 'incertain':
            missing.append('besoin_de_donnees_commerciales_a_preciser')
    else:
        raise ValueError('Mode invalide.')
    tools = {step['outil'] for step in plan}
    status['donnees_commerce'] = ('en_attente' if tools & {'obtenir_contexte_alerte', 'resoudre_cible_commerciale', 'diagnostiquer_risques_commerce'} else 'non_requis')
    status['risques'] = ('en_attente' if tools & {'analyser_risque_lot', 'diagnostiquer_risques_commerce', 'resoudre_cible_commerciale'} else 'non_requis')
    return {'plan_outils': plan, 'statuts': status, 'donnees_manquantes': list(dict.fromkeys(missing))}


def verifier():
    commerce, produit, lot = uuid4(), uuid4(), uuid4()
    alerte = {'type_alerte': 'peremption', 'id_produit': str(produit), 'id_lot': str(lot)}
    def run(mode='conversation_libre', scope='metier', besoin='aucun', ids=(), vigilance=False,
            degraded=False, context=None):
        s = creer_etat(DemandeAgent(mode=mode, question='Que faire ?', contexte_alerte=context), id_commerce_authentifie=commerce)
        a = {'statut_analyse': 'degrade' if degraded else 'ok', 'perimetre': scope,
             'besoin_donnees': besoin, 'graphe': {'candidats': [{'strategie_id': sid} for sid in ids]},
             'vigilance_a_verifier': vigilance, 'autorisation_vente_ou_don': False,
             'applicabilite_verifiee': False}
        s.update(appliquer_analyse(s, a))
        old = deepcopy(s)
        route = router(s)
        assert s == old
        s.update(route)
        old = deepcopy(s)
        p = planifier(s)
        assert s == old
        s.update(p)
        assert s['id_commerce'] == str(commerce)
        return s, [a['outil'] for a in s['plan_outils']]
    for scope, route in [('accueil','accueil'), ('hors_perimetre','hors_perimetre'), ('incertain','clarification')]:
        s, t = run(scope=scope)
        assert s['route'] == route and not t
    print('Accueil, hors périmètre et clarification : 3/3')
    s,t = run(ids=('STR-002',))
    assert t == ['rechercher_fiches','obtenir_fiche_complete']
    assert s['plan_outils'][1]['arguments']['strategie_id'] == 'STR-002'
    assert s['statuts']['donnees_commerce'] == 'non_requis'
    s,t = run(besoin='commerce')
    assert t == ['rechercher_fiches','resoudre_cible_commerciale']
    s,t = run(besoin='incertain')
    assert t == ['rechercher_fiches'] and s['donnees_manquantes']
    print('Conversation libre : conseil général, cible à résoudre, besoin incertain : 3/3')
    s,t = run(mode='conseil_contextuel', context=alerte, scope='incertain')
    assert t[-2:] == ['obtenir_contexte_alerte','analyser_risque_lot']
    assert s['plan_outils'][-1]['condition'] == 'alerte_revalidee_et_lot_appartenant_au_commerce'
    s,t = run(mode='conseil_contextuel', context={**alerte,'type_alerte':'stock_faible','id_lot':None})
    assert t[-1] == 'obtenir_contexte_alerte' and 'analyser_risque_lot' not in t
    s,t = run(mode='diagnostic_intelligent')
    assert t[-1] == 'diagnostiquer_risques_commerce'
    s,t = run(mode='diagnostic_intelligent', scope='hors_perimetre')
    assert not t
    print('Conseil contextuel, diagnostic et priorité au périmètre : 4/4')
    s,t = run(scope='hors_perimetre', ids=('STR-001','STR-009'), vigilance=True)
    assert s['route']=='metier' and t == ['obtenir_fiche_complete','obtenir_fiche_complete']
    assert [a['arguments']['strategie_id'] for a in s['plan_outils']] == ['STR-010','STR-009']
    s,t = run(degraded=True, mode='diagnostic_intelligent')
    assert s['route']=='clarification' and not t
    s,t = run(degraded=True, vigilance=True, mode='conseil_contextuel', context=alerte)
    assert t == ['obtenir_fiche_complete'] and s['statuts']['donnees_commerce']=='non_requis'
    print('Vigilance et panne LLM : 3/3')
    try:
        run(ids=('STR-999',))
    except ValueError:
        print('Candidat hors catalogue bloqué : OK')
    else:
        raise AssertionError('Candidat invalide accepté.')
    print('Isolation de l’état et identité du commerce : OK (simulations)')
    print('Aucun outil exécuté, aucun appel LLM, aucune lecture SQL ni réindexation.')


if __name__ == '__main__':
    print('=== STOCKJUSTE : ROUTAGE ET PLANIFICATION ===')
    verifier()

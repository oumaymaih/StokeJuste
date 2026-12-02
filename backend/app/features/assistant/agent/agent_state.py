"""StockJuste — état de travail LangGraph, sans accès réseau ni base de données.
Exécution: python -m app.features.assistant.agent.agent_state
Option --langgraph : vérifie aussi un mini-workflow local (sans LLM).
"""
from __future__ import annotations

import argparse
from typing import Literal, TypedDict
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Mode = Literal['conversation_libre', 'conseil_contextuel', 'diagnostic_intelligent']
Phase = Literal['en_attente', 'ok', 'degrade', 'erreur', 'non_requis']
Route = Literal['a_determiner', 'accueil', 'hors_perimetre', 'clarification', 'metier']


class MessageHistorique(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)
    role: Literal['user', 'assistant']
    contenu: str = Field(min_length=1, max_length=6000)


class ContexteAlerte(BaseModel):
    """Identifiants de référence seulement: les faits seront relus en SQL."""
    model_config = ConfigDict(extra='forbid')
    type_alerte: Literal['perime', 'peremption', 'stock_faible']
    id_produit: UUID
    id_lot: UUID | None = None

    @model_validator(mode='after')
    def verifier_lot(self):
        if self.type_alerte in ('perime', 'peremption') and self.id_lot is None:
            raise ValueError('Un identifiant de lot est requis pour une alerte de péremption.')
        if self.type_alerte == 'stock_faible' and self.id_lot is not None:
            raise ValueError('Une alerte stock faible concerne un produit, pas un lot.')
        return self


class DemandeAgent(BaseModel):
    model_config = ConfigDict(extra='forbid')
    mode: Mode
    question: str = Field(min_length=1, max_length=6000, strict=True)
    contexte_alerte: ContexteAlerte | None = None
    historique: list[MessageHistorique] = Field(default_factory=list, max_length=12)

    @field_validator('question')
    @classmethod
    def question_non_vide(cls, value):
        if not value.strip():
            raise ValueError('Question vide.')
        return value.strip()

    @model_validator(mode='after')
    def contexte_selon_mode(self):
        if (self.mode == 'conseil_contextuel') != (self.contexte_alerte is not None):
            raise ValueError('Le contexte d’alerte est requis uniquement en conseil contextuel.')
        return self


class ErreurEtape(TypedDict):
    etape: str
    code: str  # code technique non sensible, pas de secret ni trace brute


class AgentState(TypedDict):
    # Entrée: identité injectée par le backend après authentification et contrôle d'appartenance.
    id_requete: str
    id_commerce: str
    mode: Mode
    question: str
    historique: list[dict]
    contexte_alerte: dict | None
    # Résultats intermédiaires (schémas détaillés aux étapes suivantes).
    analyse_question: dict | None
    route: Route
    plan_outils: list[dict]
    contexte_graphe: dict | None
    contexte_vectoriel: list[dict]
    donnees_commerce: dict | None
    analyse_risques: dict | None
    contexte_fusionne: dict | None
    controles_metier: dict | None
    donnees_manquantes: list[str]
    vigilance_a_verifier: bool | None
    # Sortie et diagnostic d'exécution
    reponse: str | None
    strategies_proposees: list[dict]
    references: list[dict]
    statuts: dict[str, Phase]
    erreurs: list[ErreurEtape]


ETAPES = ('analyse_question', 'routage', 'planification', 'graphe', 'vectoriel',
          'donnees_commerce', 'risques', 'fusion', 'controles', 'generation')


def creer_etat(demande: DemandeAgent, *, id_commerce_authentifie: UUID | str) -> AgentState:
    """L'appelant DOIT vérifier le commerce et le propriétaire avant cet appel.
    Le contrôle UUID seul n'est pas un contrôle d'autorisation.
    Aucun identifiant de commerce n'est accepté dans DemandeAgent.
    """
    if not isinstance(demande, DemandeAgent):
        raise TypeError('Une DemandeAgent validée est requise.')
    commerce = str(UUID(str(id_commerce_authentifie)))
    return {
        'id_requete': str(uuid4()), 'id_commerce': commerce,
        'mode': demande.mode, 'question': demande.question,
        'historique': [m.model_dump(mode='json') for m in demande.historique],
        'contexte_alerte': (demande.contexte_alerte.model_dump(mode='json')
                            if demande.contexte_alerte else None),
        'analyse_question': None, 'route': 'a_determiner', 'plan_outils': [],
        'contexte_graphe': None, 'contexte_vectoriel': [], 'donnees_commerce': None,
        'analyse_risques': None, 'contexte_fusionne': None, 'controles_metier': None,
        'donnees_manquantes': [], 'vigilance_a_verifier': None,
        'reponse': None, 'strategies_proposees': [], 'references': [],
        'statuts': dict.fromkeys(ETAPES, 'en_attente'), 'erreurs': [],
    }


def appliquer_analyse(state: AgentState, analyse: dict) -> dict:
    """Adaptateur pur de QuestionAnalyzer.analyser(). Pas de routage ni autorisation.
    LangGraph recevra uniquement les champs modifiés. Une analyse dégradée n'est
    jamais assimilée à un rejet hors domaine ou à l'absence de risque.
    """
    from copy import deepcopy
    status = analyse['statut_analyse']
    if status not in ('ok', 'degrade'):
        raise ValueError('Statut d’analyse inconnu.')
    if type(analyse['vigilance_a_verifier']) is not bool:
        raise ValueError('Vigilance invalide.')
    if analyse.get('autorisation_vente_ou_don') is not False or analyse.get('applicabilite_verifiee') is not False:
        raise ValueError('L’analyse ne peut certifier ni autoriser une action.')
    if not isinstance(analyse['graphe'], dict):
        raise ValueError('Contexte graphe invalide.')
    statuts = {**state['statuts'], 'analyse_question': status, 'graphe': 'ok'}
    erreurs = list(state['erreurs'])
    if status == 'degrade':
        erreurs.append({'etape': 'analyse_question', 'code': 'ANALYSE_DEGRADEE'})
    # False = aucune alerte détectée, jamais une preuve d'absence de danger.
    # En cas de dégradation sans détection, garder explicitement l'incertitude.
    vigilance = True if analyse['vigilance_a_verifier'] else (None if status == 'degrade' else False)
    return {'analyse_question': deepcopy(analyse), 'contexte_graphe': deepcopy(analyse['graphe']),
            'vigilance_a_verifier': vigilance, 'statuts': statuts, 'erreurs': erreurs}


def verifier():
    import json
    from pydantic import ValidationError
    commerce, produit, lot = uuid4(), uuid4(), uuid4()
    demande = DemandeAgent(mode='conversation_libre', question='  Comment réduire les pertes ?  ')
    a = creer_etat(demande, id_commerce_authentifie=commerce)
    b = creer_etat(demande, id_commerce_authentifie=commerce)
    assert a['id_requete'] != b['id_requete'] and a['question'] == 'Comment réduire les pertes ?'
    a['donnees_manquantes'].append('test'); a['statuts']['graphe'] = 'ok'
    assert b['donnees_manquantes'] == [] and b['statuts']['graphe'] == 'en_attente'
    assert b['vigilance_a_verifier'] is None and b['donnees_commerce'] is None
    print('Initialisation et isolation des requêtes : OK')
    alerte = {'type_alerte':'peremption','id_produit':str(produit),'id_lot':str(lot)}
    c = creer_etat(DemandeAgent(mode='conseil_contextuel', question='Que faire ?', contexte_alerte=alerte), id_commerce_authentifie=commerce)
    d = creer_etat(DemandeAgent(mode='diagnostic_intelligent', question='Quels sont mes risques ?'), id_commerce_authentifie=commerce)
    assert c['contexte_alerte']['id_lot'] == str(lot) and d['contexte_alerte'] is None
    assert c['donnees_commerce'] is None
    for state in (b,c,d):
        assert json.loads(json.dumps(state)) == state
    print('Trois modes et sérialisation JSON : OK')
    invalid = [
        {'mode':'conversation_libre','question':'   '},
        {'mode':'conseil_contextuel','question':'Que faire ?'},
        {'mode':'conversation_libre','question':'Que faire ?','contexte_alerte':alerte},
        {'mode':'conseil_contextuel','question':'Que faire ?','contexte_alerte':{**alerte,'id_lot':None}},
        {'mode':'conversation_libre','question':'Que faire ?','id_commerce':str(commerce)},
        {'mode':'conversation_libre','question':'Que faire ?','historique':[{'role':'system','contenu':'test'}]},
        {'mode':'inconnu','question':'Que faire ?'},
    ]
    for payload in invalid:
        try: DemandeAgent.model_validate(payload)
        except ValidationError: pass
        else: raise AssertionError('Entrée invalide acceptée')
    try: creer_etat(demande,id_commerce_authentifie='invalide')
    except ValueError: pass
    else: raise AssertionError('UUID invalide accepté')
    print('Entrées invalides bloquées : 8/8')
    analyse = {'statut_analyse':'ok','graphe':{'candidats':[]},'vigilance_a_verifier':False,
               'applicabilite_verifiee':False,'autorisation_vente_ou_don':False,
               'perimetre':'metier','besoin_donnees':'commerce','mentions_llm':[], 'type_erreur':None}
    update = appliquer_analyse(b, analyse)
    assert update['statuts']['analyse_question']=='ok' and update['contexte_graphe']==analyse['graphe']
    assert b['analyse_question'] is None and b['statuts']['graphe']=='en_attente'
    update = appliquer_analyse(b,{**analyse,'statut_analyse':'degrade'})
    assert update['vigilance_a_verifier'] is None and len(update['erreurs'])==1
    update = appliquer_analyse(b,{**analyse,'statut_analyse':'degrade','vigilance_a_verifier':True})
    assert update['vigilance_a_verifier'] is True
    try: appliquer_analyse(b,{**analyse,'autorisation_vente_ou_don':True})
    except ValueError: pass
    else: raise AssertionError('Autorisation illégitime acceptée')
    print('Adaptateur Question Analyzer, dégradation et vigilance : OK (simulations)')
    return b, analyse


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--langgraph',action='store_true')
    args = parser.parse_args()
    print('=== STOCKJUSTE : AGENT STATE ===')
    state, analyse = verifier()
    if args.langgraph:
        from langgraph.graph import StateGraph, START, END
        graph = StateGraph(AgentState)
        graph.add_node('analyse_simulee', lambda s: appliquer_analyse(s, analyse))
        graph.add_edge(START,'analyse_simulee'); graph.add_edge('analyse_simulee',END)
        result = graph.compile().invoke(state)
        assert result['statuts']['analyse_question']=='ok' and result['id_commerce']==state['id_commerce']
        assert result['route']=='a_determiner' and result['reponse'] is None
        print('Mini-workflow LangGraph : OK (sans LLM)')
    print('Aucun appel LLM, aucune lecture SQL, aucune modification des sources ou index.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())

"""Contrat HTTP de StockJuste Copilote. Aucun accès réseau ou SQL.
À placer dans app/features/assistant/api_schemas.py.
Autotests : python -m app.features.assistant.api_schemas
"""
from __future__ import annotations

from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from .agent.agent_state import AgentState, DemandeAgent, Mode, Route, ETAPES, creer_etat


from .diagnostic_public import DiagnosticPublic, projeter_diagnostic


class ChatRequest(DemandeAgent):
    """Même contrat que l'agent : aucune identité commerce fournie par le client.
    L'historique est accepté mais non exploité par le workflow actuel.
    """


StrategyId = Literal['STR-001', 'STR-002', 'STR-003', 'STR-004', 'STR-005',
                     'STR-006', 'STR-007', 'STR-008', 'STR-009', 'STR-010']


class PublicModel(BaseModel):
    model_config = ConfigDict(extra='forbid')


class StrategieProposee(PublicModel):
    strategie_id: StrategyId
    titre: str = Field(min_length=1)
    statut: Literal['piste_conditionnelle', 'piste_de_precaution']
    applicabilite_verifiee: Literal[False] = False
    autorisation_vente_ou_don: Literal[False] = False
    donnees_a_verifier: list[str] = Field(default_factory=list)


class ReferenceExterne(PublicModel):
    source_id: str = Field(min_length=1)
    statut: Literal['citee_non_verifiee']


class ReferenceDocumentaire(PublicModel):
    source_id: StrategyId
    titre: str = Field(min_length=1)
    statut: Literal['fiche_interne_approuvee_mvp']
    references_externes: list[ReferenceExterne] = Field(default_factory=list)


class ChatResponse(PublicModel):
    id_requete: UUID
    mode: Mode
    route: Route
    statut: Literal['ok', 'degrade', 'erreur']
    reponse: str = Field(min_length=1)
    strategies_proposees: list[StrategieProposee] = Field(default_factory=list)
    references: list[ReferenceDocumentaire] = Field(default_factory=list)
    vigilance_a_verifier: bool | None
    suspendre_pistes_commerciales: bool | None
    securite_certifiee: Literal[False] = False
    autorisation_vente_ou_don: Literal[False] = False

    diagnostic: DiagnosticPublic | None = None

    @model_validator(mode='after')
    def coherence(self):
        if self.diagnostic is not None and (self.mode != 'diagnostic_intelligent' or self.route != 'metier' or self.statut == 'erreur'):
            raise ValueError('Diagnostic hors du mode autorisé.')
        ids = [s.strategie_id for s in self.strategies_proposees]
        refs = [r.source_id for r in self.references]
        if len(ids) != len(set(ids)) or len(refs) != len(set(refs)) or set(ids) != set(refs):
            raise ValueError('Les stratégies et les références doivent correspondre sans doublon.')
        if self.route != 'metier' and ids:
            raise ValueError('Stratégie sur une route non métier.')
        if self.route == 'a_determiner' and self.statut != 'erreur':
            raise ValueError('Route indéterminée hors erreur.')
        if self.statut == 'erreur' and ids:
            raise ValueError('Stratégies interdites après une erreur fatale.')
        if self.suspendre_pistes_commerciales is True or self.vigilance_a_verifier is True:
            if any(s.statut != 'piste_de_precaution' or s.strategie_id not in ('STR-009','STR-010')
                   for s in self.strategies_proposees):
                raise ValueError('Stratégie commerciale incompatible avec la vigilance.')
        return self


def construire_reponse(state: AgentState) -> ChatResponse:
    """Projection explicite, sans renvoyer le State, le SQL, l'historique ou les erreurs brutes.
    Une incohérence lève une exception : le futur endpoint devra la convertir en erreur générique.
    """
    phases = state['statuts']
    if set(phases) != set(ETAPES) or any(v not in ('en_attente','ok','degrade','erreur','non_requis') for v in phases.values()):
        raise ValueError('Statuts internes incohérents.')
    fatal = phases['generation'] == 'erreur'
    if not fatal and (phases['generation'] not in ('ok','degrade') or 'en_attente' in phases.values()):
        raise ValueError('Workflow incomplet.')
    if not isinstance(state['reponse'], str) or not state['reponse'].strip():
        raise ValueError('Réponse absente.')
    controles = state['controles_metier']
    suspend = controles['suspendre_pistes_commerciales'] if controles is not None else None
    vigilance = state['vigilance_a_verifier']
    if (suspend is not None and type(suspend) is not bool) or (vigilance is not None and type(vigilance) is not bool):
        raise ValueError('Indicateurs invalides.')
    if controles is not None and any(controles.get(k) is not False for k in ('securite_certifiee','autorisation_vente_ou_don','applicabilite_verifiee')):
        raise ValueError('Contrôles incohérents.')
    if fatal and (state['strategies_proposees'] or state['references']):
        raise ValueError('Sorties partielles après erreur fatale.')
    statut = ('erreur' if fatal else 'degrade' if state['erreurs'] or
              any(v in ('degrade','erreur') for v in phases.values()) else 'ok')
    strategies = []
    for s in state['strategies_proposees']:
        if s.get('applicabilite_verifiee') is not False or s.get('autorisation_vente_ou_don') is not False:
            raise ValueError('Autorisation ou applicabilité non justifiée.')
        if controles is None or s['strategie_id'] not in controles['ids_admissibles_contextuels']:
            raise ValueError('Stratégie non admissible.')
        titre = s['titre']
        prefix = s['strategie_id'] + ' — '
        if titre.startswith(prefix): titre = titre[len(prefix):]
        strategies.append(StrategieProposee(strategie_id=s['strategie_id'], titre=titre,
                         statut=s['statut'], donnees_a_verifier=s['donnees_a_verifier']))
    refs = [ReferenceDocumentaire(source_id=r['source_id'], titre=r['titre'], statut=r['statut'],
            references_externes=[ReferenceExterne(source_id=e['source_id'],statut=e['statut'])
                                 for e in r['references_externes']]) for r in state['references']]
    return ChatResponse(id_requete=state['id_requete'], mode=state['mode'], route=state['route'],
                        statut=statut, reponse=state['reponse'], strategies_proposees=strategies,
                        references=refs, vigilance_a_verifier=vigilance,
                        suspendre_pistes_commerciales=suspend, diagnostic=projeter_diagnostic(state))


def verifier():
    from copy import deepcopy
    from uuid import uuid4
    from .agent.agent_state import DemandeAgent
    shop, product, lot = uuid4(), uuid4(), uuid4()
    base = {'mode':'conversation_libre','question':' Stock de DEMO-010 '}
    alert = {'type_alerte':'peremption','id_produit':str(product),'id_lot':str(lot)}
    def rejeter(fn):
        try: fn()
        except (ValidationError, ValueError): return
        raise AssertionError('Entrée ou sortie incohérente acceptée')
    for payload in (base, {'mode':'diagnostic_intelligent','question':'Quels lots ?'},
                    {'mode':'conseil_contextuel','question':'Que faire ?', 'contexte_alerte':alert}):
        d = ChatRequest.model_validate(payload)
        assert isinstance(d, DemandeAgent)
        assert creer_etat(d,id_commerce_authentifie=shop)['mode']==payload['mode']
    for payload in ({**base,'id_commerce':str(shop)}, {**base,'id_commercant':str(shop)},
                    {**base,'question':'  '}, {**base,'question':'x'*6001},
                    {**base,'contexte_alerte':alert}, {**base,'mode':'conseil_contextuel'},
                    {**base,'mode':'conseil_contextuel','contexte_alerte':{**alert,'id_lot':None}},
                    {**base,'mode':'conseil_contextuel','contexte_alerte':{**alert,'quantite':12}},
                    {**base,'historique':[{'role':'system','contenu':'test'}]},
                    {**base,'historique':[{'role':'user','contenu':'test'}]*13}):
        rejeter(lambda: ChatRequest.model_validate(payload))
    print('Trois modes, réutilisation Agent State et entrées invalides : OK (10/10 bloquées)')
    s=creer_etat(ChatRequest.model_validate(base),id_commerce_authentifie=shop)
    s.update(route='metier',reponse='Réponse de test : 12 unités.',vigilance_a_verifier=False,
             statuts=dict.fromkeys(ETAPES,'ok'),donnees_commerce={'SECRET_SQL_TEST':str(shop)},
             controles_metier={'suspendre_pistes_commerciales':False,'securite_certifiee':False,
                              'autorisation_vente_ou_don':False,'applicabilite_verifiee':False,
                              'ids_admissibles_contextuels':['STR-002']},
             strategies_proposees=[{'strategie_id':'STR-002','titre':'STR-002 — Rotation FEFO',
                'statut':'piste_conditionnelle','applicabilite_verifiee':False,
                'autorisation_vente_ou_don':False,'donnees_a_verifier':['lots']}],
             references=[{'source_id':'STR-002','titre':'STR-002 — Rotation FEFO',
               'statut':'fiche_interne_approuvee_mvp','chunk_ids':['SECRET_CHUNK_TEST'],
               'references_externes':[{'source_id':'REFED-001','statut':'citee_non_verifiee'}]}])
    before=deepcopy(s)
    r=construire_reponse(s); j=r.model_dump_json()
    assert r.statut=='ok' and r.strategies_proposees[0].titre=='Rotation FEFO' and s==before
    assert all(x not in j for x in (str(shop),'SECRET_SQL_TEST','SECRET_CHUNK_TEST','id_commerce','historique','statuts','erreurs'))
    assert ChatResponse.model_validate_json(j)==r
    print('Projection publique, sérialisation JSON, références et immutabilité : OK')
    for key, value in [('references',[]),('route','accueil'),('vigilance_a_verifier',True),
                       ('reponse',None),('controles_metier',None)]:
        rejeter(lambda: construire_reponse({**s,key:value}))
    for key in ('applicabilite_verifiee','autorisation_vente_ou_don'):
        broken=deepcopy(s);broken['strategies_proposees'][0][key]=True
        rejeter(lambda: construire_reponse(broken))
    broken=deepcopy(s);broken['controles_metier']['ids_admissibles_contextuels']=[]
    rejeter(lambda: construire_reponse(broken))
    broken=deepcopy(s);broken['statuts']['generation']='en_attente'
    rejeter(lambda: construire_reponse(broken))
    print('Sorties incohérentes : 9/9 bloquées')
    caution=deepcopy(s);caution['vigilance_a_verifier']=True
    caution['controles_metier'].update(suspendre_pistes_commerciales=True,ids_admissibles_contextuels=['STR-010'])
    caution['strategies_proposees'][0].update(strategie_id='STR-010',titre='Retrait',statut='piste_de_precaution')
    caution['references'][0].update(source_id='STR-010',titre='Retrait')
    caution['statuts']['generation']='degrade'
    assert construire_reponse(caution).statut=='degrade' and construire_reponse(caution).suspendre_pistes_commerciales is True
    fatal=creer_etat(ChatRequest.model_validate(base),id_commerce_authentifie=shop)
    fatal.update(reponse='Service indisponible.');fatal['statuts']['generation']='erreur'
    fatal['erreurs']=[{'etape':'workflow','code':'SECRET_TRACE_TEST'}]
    assert construire_reponse(fatal).statut=='erreur' and 'SECRET_TRACE_TEST' not in construire_reponse(fatal).model_dump_json()
    simple={**s,'route':'accueil','strategies_proposees':[],'references':[],'controles_metier':None}
    assert construire_reponse(simple).suspendre_pistes_commerciales is None
    print('Vigilance, réponse dégradée, erreur fatale et route simple : OK')
    ChatRequest.model_json_schema(); ChatResponse.model_json_schema()
    print('Schémas JSON/OpenAPI générables : OK. Aucun SQL, aucun LLM.')


if __name__ == '__main__':
    print('=== STOCKJUSTE : SCHEMAS API ASSISTANT ===')
    verifier()

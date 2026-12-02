"""StockJuste Copilote — route HTTP de conversation.
À placer dans app/features/assistant/router.py. Le routeur commun ajoute /api.
Autotests HTTP isolés : python -m app.features.assistant.router
Aucun chargement IA à l'import. Aucun changement au routeur principal ici.
"""
from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import BaseModel
from .api_security import commerce_authentifie
from .api_schemas import ChatRequest, ChatResponse
from .assistant_service import AssistantIndisponible, AssistantOccupe, get_assistant_service

NO_CACHE = {'Cache-Control': 'no-store'}
UNAVAILABLE = 'Assistant temporairement indisponible.'
BUSY = 'Assistant occupé. Réessayez ultérieurement.'
INVALID = 'Requête assistant invalide. Vérifiez les champs et le mode.'


class ErrorResponse(BaseModel):
    detail: str


class AssistantRoute(APIRoute):
    """Ne pas répercuter les entrées invalides (questions, contexte, historique).
    Cette règle est limitée à l'assistant, sans modifier les autres routes.
    """
    def get_route_handler(self):
        original = super().get_route_handler()

        async def handler(request):
            try:
                result = await original(request)
            except RequestValidationError:
                raise HTTPException(422, INVALID, headers=NO_CACHE) from None
            except HTTPException as exc:
                raise HTTPException(exc.status_code, exc.detail,
                                    headers={**(exc.headers or {}), **NO_CACHE}) from None
            result.headers['Cache-Control'] = 'no-store'
            return result
        return handler


router = APIRouter(prefix='/assistant', tags=['Assistant IA'], route_class=AssistantRoute)


@router.post('/chat', response_model=ChatResponse,
             summary='Interroger StockJuste Copilote',
             responses={
                 401: {'model': ErrorResponse, 'description': 'Authentification requise ou invalide'},
                 403: {'model': ErrorResponse, 'description': 'Commerce non autorisé'},
                 422: {'model': ErrorResponse, 'description': 'Requête invalide'},
                 503: {'model': ErrorResponse, 'description': 'Assistant occupé ou indisponible'},
                 500: {'model': ErrorResponse, 'description': 'Erreur interne'},
             })
def chat(demande: ChatRequest,
         id_commerce: UUID = Depends(commerce_authentifie)) -> ChatResponse:
    """Le commerce provient exclusivement de la dépendance d'autorisation.
    Fonction synchrone : FastAPI exécute le traitement bloquant hors de la boucle async.
    Un conseil prudent (degrade) reste une réponse métier valide, HTTP 200.
    """
    try:
        # Ne charger les modèles qu'après validation de l'entrée et autorisation.
        service = get_assistant_service()
        result = service.chat(demande, id_commerce_authentifie=id_commerce)
        if not isinstance(result, ChatResponse):
            raise TypeError('Contrat de sortie invalide')
        # Vérifier même une instance mutable, avant la sérialisation HTTP.
        result = ChatResponse.model_validate(result.model_dump())
        if result.statut == 'erreur':
            raise AssistantIndisponible(UNAVAILABLE)
        return result
    except AssistantOccupe:
        raise HTTPException(503, BUSY, headers={'Retry-After': '5'}) from None
    except AssistantIndisponible:
        raise HTTPException(503, UNAVAILABLE) from None
    except Exception:
        raise HTTPException(500, 'Erreur interne de l’assistant.') from None


def verifier():
    """Vraies requêtes HTTP via TestClient. Autorisation simulée, service réel
    avec workflow factice, aucun modèle chargé, aucun appel SQL ou Groq.
    """
    from uuid import uuid4
    from unittest.mock import patch
    import sys
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from .assistant_service import AssistantService
    from .agent.agent_state import creer_etat, ETAPES

    app = FastAPI()
    app.include_router(router, prefix='/api')
    client = TestClient(app)
    shop, other, product, lot = uuid4(), uuid4(), uuid4(), uuid4()
    calls, loads = [], []
    current = [shop]
    path = '/api/assistant/chat'
    base = {'mode':'conversation_libre','question':'Stock de DEMO-010'}
    alert = {'type_alerte':'peremption','id_produit':str(product),'id_lot':str(lot)}
    contextual = {'mode':'conseil_contextuel','question':'Comment éviter le gaspillage ?', 'contexte_alerte':alert}
    diag = {'mode':'diagnostic_intelligent','question':'Quels lots ?'}
    class Workflow:
        def run(self, demande, *, id_commerce_authentifie, moteur):
            calls.append((id_commerce_authentifie,demande.mode))
            s = creer_etat(demande,id_commerce_authentifie=id_commerce_authentifie)
            s.update(route='metier',reponse='Réponse de test.',statuts=dict.fromkeys(ETAPES,'ok'),
                     donnees_commerce={'SQL_INTERNE_TEST':'secret'})
            if demande.mode=='conseil_contextuel':
                s.update(vigilance_a_verifier=True, reponse='Suspendez vente et don des lots concernés.')
                s['statuts']['generation']='degrade'
                s['controles_metier']={'suspendre_pistes_commerciales':True,'securite_certifiee':False,
                                     'autorisation_vente_ou_don':False,'applicabilite_verifiee':False}
            if demande.question=='fatal':
                s['statuts']['generation']='erreur'
                s['reponse']='TRACE_FATAL_TEST'
            return s
    service=AssistantService(Workflow(),object())
    def provider():
        loads.append(1)
        return service
    def auth(): return current[0]
    def denied(): raise HTTPException(403,'Aucun commerce autorisé.')
    def db_down(): raise HTTPException(503,'Vérification du commerce indisponible.')
    # __main__ lorsque lancé avec -m, sinon module normal.
    module=sys.modules[__name__]
    with patch.object(module,'get_assistant_service',side_effect=provider):
        r=client.post(path,json=base)
        assert r.status_code==401 and r.headers['www-authenticate']=='Bearer'
        assert r.headers['cache-control']=='no-store' and not loads and not calls
        app.dependency_overrides[commerce_authentifie]=denied
        assert client.post(path,json=base).status_code==403
        app.dependency_overrides[commerce_authentifie]=db_down
        assert client.post(path,json=base).status_code==503
        assert not loads and not calls
        app.dependency_overrides[commerce_authentifie]=auth
        print('HTTP 401, 403, 503 avant chargement du service : OK.')
        for invalid in ({**base,'id_commerce':str(other)}, {**base,'question':' '},
                        {**base,'mode':'conseil_contextuel'},
                        {**contextual,'contexte_alerte':{**alert,'id_lot':None}},
                        {**base,'EXTRA_SECRET_TEST':'SECRET_INPUT_TEST'}):
            r=client.post(path,json=invalid)
            assert r.status_code==422 and r.json()=={'detail':INVALID},r.text
            assert r.headers['cache-control']=='no-store' and 'SECRET_INPUT_TEST' not in r.text
        assert client.post(path,content='{SECRET_INPUT_TEST',headers={'Content-Type':'application/json'}).status_code==422
        assert not loads and not calls
        print('HTTP 422 : 6 entrées invalides bloquées, sans contenu brut ni initialisation.')
        for payload in (base,contextual,diag):
            r=client.post(path,json=payload)
            assert r.status_code==200,r.text
            result=ChatResponse.model_validate(r.json())
            assert result.mode==payload['mode'] and r.headers['cache-control']=='no-store'
            assert 'SQL_INTERNE_TEST' not in r.text and 'id_commerce' not in r.json()
            if payload==contextual:
                assert result.statut=='degrade' and result.suspendre_pistes_commerciales is True
            else: assert result.statut=='ok'
        current[0]=other
        assert client.post(path,json=base).status_code==200
        assert calls==[(shop,x['mode']) for x in (base,contextual,diag)]+[(other,base['mode'])]
        print('HTTP 200 : trois modes, précaution dégradée, projection publique et identité serveur : OK.')
        r=client.post(path,json={**base,'question':'fatal'})
        assert r.status_code==503 and 'TRACE_FATAL_TEST' not in r.text
    for exc, status in ((AssistantOccupe('SECRET_TEST'),503),(AssistantIndisponible('SECRET_TEST'),503),
                        (RuntimeError('SECRET_TEST'),500)):
        with patch.object(module,'get_assistant_service',side_effect=exc):
            r=client.post(path,json=base)
            assert r.status_code==status and 'SECRET_TEST' not in r.text
            assert r.headers['cache-control']=='no-store'
            if isinstance(exc,AssistantOccupe): assert r.headers['retry-after']=='5'
    print('HTTP 503/500 : occupation, panne, erreur fatale, Retry-After et messages filtrés : OK.')
    schema=app.openapi()
    operation=schema['paths'][path]['post']
    assert operation['security']==[{'AssistantBearer':[]}]
    assert set(('200','401','403','422','503','500'))<=set(operation['responses'])
    assert operation['requestBody']['content']['application/json']['schema']['$ref'].endswith('/ChatRequest')
    assert '/api/assistant/chat' in schema['paths'] and len(schema['paths'])==1
    print('OpenAPI : route, JWT, schémas et statuts documentés : OK.')
    print('Aucun accès PostgreSQL, aucune inférence Groq, aucune réindexation.')


if __name__=='__main__':
    print('=== STOCKJUSTE : ROUTE API ASSISTANT ===')
    verifier()

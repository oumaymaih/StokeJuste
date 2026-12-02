"""StockJuste — services IA partagés par processus, sans état commercial partagé.
Autotests hors réseau : python -m app.features.assistant.assistant_service
Chargement réel : ajouter --live --index <dossier Chroma READY>
À placer dans app/features/assistant/. Pas de route HTTP à cette étape.
"""
from __future__ import annotations

import argparse
import os
from dataclasses import dataclass
from pathlib import Path
from threading import Lock
from uuid import UUID, uuid4

from .agent.agent_workflow import AgentWorkflow
from .agent.agent_tools import KnowledgeTools
from .agent.question_analyzer import QuestionAnalyzer
from .agent.response_generator import ResponseGenerator
from .api_schemas import ChatRequest, ChatResponse, construire_reponse

BACKEND = Path(__file__).resolve().parents[3]


class AssistantIndisponible(RuntimeError):
    """Initialisation ou traitement structurel impossible (message public fixe)."""


class AssistantOccupe(RuntimeError):
    """Une autre invocation utilise déjà les ressources partagées du processus."""


def chemin_backend(value: str | Path) -> Path:
    path = Path(value).expanduser()
    return (path if path.is_absolute() else BACKEND / path).resolve()


@dataclass(frozen=True)
class AssistantConfig:
    index: Path
    review: Path
    base: Path
    model: str

    @classmethod
    def from_env(cls, index: Path | None = None) -> 'AssistantConfig':
        from dotenv import load_dotenv
        load_dotenv(BACKEND / '.env', override=False)
        raw = index if index is not None else os.getenv('ASSISTANT_INDEX_PATH', '').strip()
        if not raw:
            raise ValueError('ASSISTANT_INDEX_PATH manquant.')
        return cls(
            index=chemin_backend(raw),
            review=chemin_backend(os.getenv('ASSISTANT_REVIEW_PATH', 'reports_local/validation_sources.json')),
            base=chemin_backend(os.getenv('ASSISTANT_KNOWLEDGE_BASE', 'app/features/assistant/knowledge_base')),
            model=os.getenv('LLM_MODEL', 'openai/gpt-oss-120b').strip(),
        )

    def verifier(self) -> None:
        if not self.model or not os.getenv('GROQ_API_KEY', '').strip():
            raise ValueError('Configuration Groq incomplète.')
        if not (self.index / 'READY.json').is_file() or not (self.index / 'chroma.sqlite3').is_file():
            raise ValueError('Index documentaire absent ou incomplet.')
        if not self.review.is_file() or not self.base.is_dir():
            raise ValueError('Registre ou base documentaire absent.')


class AssistantService:
    """Les ressources sont partagées; l'état et CommerceTools restent par requête.
    Appeler chat uniquement APRÈS le contrôle d'appartenance de api_security.
    Ne jamais accepter l'identité du commerce depuis le corps HTTP.
    """
    def __init__(self, workflow: AgentWorkflow, moteur):
        self._workflow = workflow
        self._moteur = moteur
        # MVP : une invocation à la fois, sans file d'attente illimitée.
        self._execution = Lock()

    @classmethod
    def open(cls, config: AssistantConfig) -> 'AssistantService':
        config.verifier()
        from langchain_groq import ChatGroq
        # Mêmes paramètres que les benchmarks : aucun changement de modèle ou RAG.
        llm = ChatGroq(model=config.model, temperature=0, timeout=30, max_retries=1)
        knowledge = KnowledgeTools.open(config.index, config.review, config.base)
        workflow = AgentWorkflow(QuestionAnalyzer(knowledge.reasoner, llm), knowledge,
                                 ResponseGenerator(llm))
        return cls(workflow, workflow.compile())

    def chat(self, demande: ChatRequest, *, id_commerce_authentifie: UUID) -> ChatResponse:
        if not isinstance(demande, ChatRequest) or not isinstance(id_commerce_authentifie, UUID):
            raise TypeError('Requête validée et identité serveur requises.')
        # Nouvelle validation après copie : ne pas réutiliser d'objet mutable client.
        request = ChatRequest.model_validate(demande.model_dump())
        if not self._execution.acquire(blocking=False):
            raise AssistantOccupe('Assistant occupé. Réessayez ultérieurement.')
        try:
            state = self._workflow.run(request, id_commerce_authentifie=id_commerce_authentifie,
                                       moteur=self._moteur)
            if UUID(state['id_commerce']) != id_commerce_authentifie or state['mode'] != request.mode:
                raise ValueError('Identité ou mode incohérent.')
            return construire_reponse(state)
        except Exception:
            # Aucun résultat partiel, trace ou message brut d'exception vers HTTP.
            raise AssistantIndisponible('Impossible de traiter la demande actuellement.') from None
        finally:
            self._execution.release()


class AssistantProvider:
    """Initialisation paresseuse et atomique. Pas de cache de conversations.
    Si l'initialisation échoue, aucun objet partiel n'est publié. Une future
    demande peut réessayer; le futur endpoint gérera le statut HTTP 503.
    """
    def __init__(self, factory):
        self._factory = factory
        self._lock = Lock()
        self._service: AssistantService | None = None

    def get(self) -> AssistantService:
        with self._lock:
            if self._service is None:
                try:
                    service = self._factory()
                    if not isinstance(service, AssistantService):
                        raise TypeError('Service invalide.')
                except Exception:
                    raise AssistantIndisponible('Assistant temporairement indisponible.') from None
                self._service = service
            return self._service


def _initialiser() -> AssistantService:
    return AssistantService.open(AssistantConfig.from_env())


# Import sans chargement du modèle, sans accès SQL, sans connexion Groq.
_provider = AssistantProvider(_initialiser)


def get_assistant_service() -> AssistantService:
    return _provider.get()


def verifier(*, sequentiel: bool = False) -> None:
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event
    from .agent.agent_workflow import MoteurTest
    from .agent.context_fusion import fiche_test

    commerces = [uuid4(), uuid4()]
    appels = []
    constructions = []
    class Analyseur:
        def analyser(self, q):
            return {'statut_analyse':'ok','perimetre':'metier','besoin_donnees':'commerce',
                    'mentions_llm':[], 'graphe':{'candidats':[], 'vigilance':False},
                    'vigilance_a_verifier':False,'autorisation_vente_ou_don':False,
                    'applicabilite_verifiee':False}
    class Knowledge:
        def rechercher_fiches(self, q, max_strategies=2):
            return [fiche_test('STR-002')]
        def obtenir_fiche_complete(self, sid):
            return fiche_test(sid, True)
    class SQL:
        def __init__(self, commerce):
            self.commerce = commerce
            self.pid = str(commerce)
        def rechercher_produits(self, **kwargs):
            appels.append(self.commerce)
            return [{'id_produit':self.pid,'nom_produit':'PRIVE A' if self.commerce==commerces[0] else 'PRIVE B',
                     'code_produit':'DEMO','est_actif':True,'est_perissable':False}]
        def rechercher_lots(self, **kwargs):
            assert str(kwargs['id_produit']) == self.pid
            return []
    def factory(state):
        return SQL(UUID(state['id_commerce']))
    def creer():
        constructions.append(1)
        workflow = AgentWorkflow(Analyseur(), Knowledge(), ResponseGenerator(), commerce_factory=factory)
        engine = MoteurTest(workflow) if sequentiel else workflow.compile()
        return AssistantService(workflow, engine)
    provider = AssistantProvider(creer)
    assert not constructions
    with ThreadPoolExecutor(max_workers=8) as pool:
        services = list(pool.map(lambda _: provider.get(), range(16)))
    assert len(constructions)==1 and all(s is services[0] for s in services)
    print('Initialisation unique, paresseuse et concurrente : OK (16 accès).')
    service = services[0]
    req = ChatRequest(mode='conversation_libre', question='Stock de DEMO')
    a = service.chat(req,id_commerce_authentifie=commerces[0])
    b = service.chat(req,id_commerce_authentifie=commerces[1])
    assert a.statut=='ok' and b.statut=='ok', (a.statut,b.statut)
    assert a.id_requete!=b.id_requete and appels==commerces
    assert 'PRIVE A' in a.reponse and 'PRIVE B' not in a.reponse
    assert 'PRIVE B' in b.reponse and 'PRIVE A' not in b.reponse
    assert set(a.model_dump())==set(ChatResponse.model_fields) and 'id_commerce' not in a.model_dump()
    print('Réutilisation du moteur, état isolé, deux commerces simulés, réponse publique : OK.')
    # Concurrence des invocations : un appel en cours, un autre refusé sans exécution.
    entered, release = Event(), Event()
    class Lent:
        def run(self,*args,**kwargs):
            entered.set()
            if not release.wait(5): raise RuntimeError('délai test')
            return service._workflow.run(*args,**kwargs)
    busy = AssistantService(Lent(),service._moteur)
    with ThreadPoolExecutor(max_workers=1) as pool:
        future=pool.submit(busy.chat,req,id_commerce_authentifie=commerces[0])
        try:
            assert entered.wait(5)
            try: busy.chat(req,id_commerce_authentifie=commerces[1])
            except AssistantOccupe: pass
            else: raise AssertionError('Concurrence non bloquée.')
        finally: release.set()
        assert future.result(timeout=10).statut=='ok'
    print('Invocation concurrente refusée sans mélange des états : OK.')
    tries=[]
    def instable():
        tries.append(1)
        if len(tries)==1: raise RuntimeError('SECRET_SIMULE')
        return service
    retry=AssistantProvider(instable)
    try: retry.get()
    except AssistantIndisponible as exc: assert 'SECRET_SIMULE' not in str(exc)
    else: raise AssertionError('Erreur initialisation non interceptée.')
    assert retry.get() is service and len(tries)==2
    class Invalide:
        def run(self,*args,**kwargs): raise RuntimeError('SECRET_SIMULE')
    bad=AssistantService(Invalide(),service._moteur)
    for _ in range(2):
        try: bad.chat(req,id_commerce_authentifie=commerces[0])
        except AssistantIndisponible as exc: assert 'SECRET_SIMULE' not in str(exc)
        else: raise AssertionError('Erreur non interceptée.')
    print('Pannes, nouvelle initialisation et libération du verrou : OK.')
    print('Moteur :', 'séquentiel de test' if sequentiel else 'LangGraph réel')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--live',action='store_true')
    parser.add_argument('--index',type=Path)
    parser.add_argument('--sequentiel',action='store_true',help='Autotests sans LangGraph')
    args=parser.parse_args()
    if args.live and args.sequentiel: parser.error('--live nécessite LangGraph réel')
    print('=== STOCKJUSTE : INITIALISATION DES SERVICES IA ===')
    verifier(sequentiel=args.sequentiel)
    if args.live:
        config=AssistantConfig.from_env(args.index)
        # Prévalidation locale pour donner une erreur de configuration utile.
        try: config.verifier()
        except ValueError as exc: raise SystemExit(str(exc)) from None
        provider=AssistantProvider(lambda: AssistantService.open(config))
        first=provider.get(); second=provider.get()
        assert first is second and first._moteur is second._moteur
        assert first._workflow.knowledge is second._workflow.knowledge
        assert first._workflow.analyzer.llm is second._workflow.generator.llm
        print('Ressources réelles chargées : E5, Chroma existant, KG, client Groq et LangGraph.')
        print('Réutilisation de la même instance, du moteur et des ressources : OK.')
    print('Aucun appel d’inférence Groq, aucun accès PostgreSQL, aucune réindexation.')


if __name__=='__main__':
    main()

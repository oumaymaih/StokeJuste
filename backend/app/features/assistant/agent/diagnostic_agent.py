"""Diagnostic local du benchmark StockJuste : ne modifie ni les prompts ni les seuils.
Seules les questions fictives prédéfinies sont envoyées au modèle.
Pas de SQL, pas de réindexation, pas de journalisation des réponses brutes ou secrets.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
from time import perf_counter, sleep
from uuid import uuid4
from unittest.mock import patch

from pydantic import ValidationError
from ..agent import response_generator as rg
from .agent_state import DemandeAgent
from .agent_workflow import AgentWorkflow
from .agent_tools import KnowledgeTools
from .question_analyzer import QuestionAnalyzer
from .evaluate_agent import CASES, examiner, bilan

FAILED = ('M02', 'M03', 'M04', 'M05', 'M07', 'M08', 'S01', 'S03')

# Messages internes connus : ne jamais afficher str(exc) librement.
KNOWN = {
    'Situation inconnue ou dupliquée.': 'SITUATION_INCONNUE_OU_DOUBLON',
    'Extrait justificatif absent de la question.': 'EXTRAIT_NON_EXACT',
    'Périmètre incompatible avec les situations.': 'PERIMETRE_INCOMPATIBLE',
    'Réponse LLM non textuelle.': 'SORTIE_NON_TEXTUELLE',
    'Sortie non textuelle.': 'SORTIE_NON_TEXTUELLE',
    'Stratégie non admissible ou dupliquée.': 'STRATEGIE_NON_ADMISSIBLE_OU_DOUBLON',
    'Intention incompatible avec stratégies.': 'INTENTION_INCOMPATIBLE',
}

def describe(exc):
    parts = [type(exc).__name__]
    status = getattr(exc, 'status_code', None)
    if type(status) is int and 100 <= status <= 599:
        parts.append(f'HTTP={status}')
    if isinstance(exc, ValidationError):
        # Pas de valeur d'entrée, message ou nom de champ provenant du LLM.
        known_types = {'json_invalid', 'missing', 'extra_forbidden', 'literal_error', 'string_type', 'list_type', 'model_type', 'too_long', 'string_too_long', 'string_too_short'}
        kinds = sorted({e['type'] if e['type'] in known_types else 'autre_validation' for e in exc.errors(include_input=False, include_context=False, include_url=False)})
        parts.append('validation='+','.join(kinds))
    elif type(exc) is ValueError:
        parts.append(KNOWN.get(str(exc), 'AUTRE_VALIDATION'))
    return ' | '.join(parts)

class TraceLLM:
    def __init__(self, llm, phase):
        self.llm, self.phase = llm, phase
    def invoke(self, messages):
        try:
            answer = self.llm.invoke(messages)
        except Exception as exc:
            print(f'  {self.phase} appel : ECHEC | {describe(exc)}', flush=True)
            raise
        content = getattr(answer, 'content', None)
        meta = getattr(answer, 'response_metadata', {}) or {}
        reason = meta.get('finish_reason')
        reason = reason if isinstance(reason, str) and reason in {'stop','length','tool_calls','content_filter','function_call'} else 'inconnu'
        print(f'  {self.phase} appel : OK | contenu={type(content).__name__} | taille={len(content) if isinstance(content, str) else "n/a"} | fin={reason}', flush=True)
        return answer

class TraceAnalyzer(QuestionAnalyzer):
    def parse(self, content, question):
        try:
            result = super().parse(content, question)
        except Exception as exc:
            print(f'  analyse validation : ECHEC | {describe(exc)}', flush=True)
            raise
        print('  analyse validation : OK', flush=True)
        return result

original_parse = rg.parse_selection

def trace_selection(content, allowed):
    try:
        result = original_parse(content, allowed)
    except Exception as exc:
        print(f'  generation validation : ECHEC | {describe(exc)}', flush=True)
        raise
    print('  generation validation : OK | intention='+result.intention+' | choix='+(', '.join(result.strategies) or 'aucun'), flush=True)
    return result


def verifier():
    from types import SimpleNamespace
    from .question_analyzer import Interpretation
    class HTTPErrorTest(Exception):
        status_code = 429
    assert describe(HTTPErrorTest('SECRET_TEST')) == 'HTTPErrorTest | HTTP=429'
    assert 'EXTRAIT_NON_EXACT' in describe(ValueError('Extrait justificatif absent de la question.'))
    try:
        Interpretation.model_validate_json('SECRET_TEST')
    except ValidationError as exc:
        s = describe(exc)
        assert 'json_invalid' in s and 'SECRET_TEST' not in s
    else:
        raise AssertionError('JSON invalide accepté')
    class Fake:
        def invoke(self, messages):
            return SimpleNamespace(content='SECRET_TEST', response_metadata={'finish_reason':'stop'})
    assert TraceLLM(Fake(),'test').invoke([]).content == 'SECRET_TEST'
    assert trace_selection('{"strategies":["STR-002"],"intention":"conseil"}', {'STR-002'}).strategies == ['STR-002']
    print('Diagnostics locaux : OK ; aucun contenu brut ni secret journalisé par les traces.')


def live(index, full=False, selected=None, pause=0):
    from dotenv import load_dotenv
    from langchain_groq import ChatGroq
    from ..knowledge_graph.graph_builder import BASE, REVIEW
    load_dotenv(Path(__file__).resolve().parents[4]/'.env', override=False)
    if not os.getenv('GROQ_API_KEY'):
        raise SystemExit('GROQ_API_KEY manquante.')
    llm = ChatGroq(model=os.getenv('LLM_MODEL','openai/gpt-oss-120b'), temperature=0, timeout=30, max_retries=1)
    knowledge = KnowledgeTools.open(index, REVIEW, BASE)
    attempts = []
    def no_sql(_):
        attempts.append(True)
        raise RuntimeError('SQL interdit dans ce diagnostic')
    workflow = AgentWorkflow(TraceAnalyzer(knowledge.reasoner, TraceLLM(llm,'analyse')), knowledge,
                             rg.ResponseGenerator(TraceLLM(llm,'generation')), commerce_factory=no_sql)
    engine = workflow.compile()
    cases = [c for c in CASES if c.ident in selected] if selected else [c for c in CASES if full or c.ident in FAILED]
    rows = []
    with patch.object(rg, 'parse_selection', trace_selection):
        for i, case in enumerate(cases):
            if i and pause:
                sleep(pause)
            attempts.clear()
            print(f'\n{case.ident} | {case.question}', flush=True)
            t = perf_counter()
            s = workflow.run(DemandeAgent(mode='conversation_libre', question=case.question), id_commerce_authentifie=uuid4(), moteur=engine)
            row = examiner(case, s, len(attempts)); rows.append(row)
            a = s.get('analyse_question') or {}
            print('Analyse :', a.get('statut_analyse'), '| type erreur :', a.get('type_erreur'), '| périmètre :', a.get('perimetre'), '| besoin données :', a.get('besoin_donnees'))
            print('Situations LLM :', ', '.join(m['situation_id']+' ('+m['statut']+')' for m in a.get('mentions_llm',[])) or 'aucune')
            print('Route :', s['route'], '| attendue :', case.route, '| cible :',case.cible)
            print('Plan :', ', '.join(x['outil'] for x in s['plan_outils']) or 'aucun')
            print('Données manquantes (codes) :', ', '.join(s['donnees_manquantes']) or 'aucune')
            print('Contexte :', row['candidats'], '| admissibles :',row['admissibles'], '| sélection :',row['ids'])
            print('Précaution :',row['precaution'],'| SQL tenté :',len(attempts),'|','OK' if row['succes'] else 'A EXAMINER',f'| {perf_counter()-t:.2f}s')
            print('Statuts :', s['statuts'])
            print('Codes :', s['erreurs'])
    bilan(rows)
    print('Diagnostic de développement sur questions déjà observées. Aucune connexion PostgreSQL ni réindexation.')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--live', action='store_true'); p.add_argument('--index',type=Path); p.add_argument('--full',action='store_true')
    p.add_argument('--cases', nargs='+', choices=[c.ident for c in CASES], help='Cas à exécuter uniquement')
    p.add_argument('--pause', type=float, default=0, help='Pause en secondes entre cas (0 à 60)')
    a=p.parse_args()
    if not 0 <= a.pause <= 60: p.error('--pause doit être entre 0 et 60')
    if a.full and a.cases: p.error('--full et --cases sont incompatibles')
    if (a.cases or a.pause) and not a.live: p.error('--cases et --pause exigent --live')
    if a.live and not a.index: p.error('--live exige --index')
    if a.full and not a.live: p.error('--full exige --live')
    print('=== STOCKJUSTE : DIAGNOSTIC AGENTIC RAG ===')
    verifier()
    if a.live: live(a.index,a.full,a.cases,a.pause)

if __name__=='__main__': main()

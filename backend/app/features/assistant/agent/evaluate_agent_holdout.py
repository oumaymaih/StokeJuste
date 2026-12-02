"""StockJuste — évaluation documentaire sur de nouvelles formulations.
Configuration inchangée, cibles indicatives fixées avant exécution.
Aucune session SQL, aucune réindexation, aucune écriture dans les sources.
"""
from __future__ import annotations

import argparse
import os
from pathlib import Path
from statistics import mean, median
from time import perf_counter, sleep
from uuid import uuid4

from .agent_state import DemandeAgent
from .agent_workflow import AgentWorkflow
from .agent_tools import KnowledgeTools
from .question_analyzer import QuestionAnalyzer
from .response_generator import ResponseGenerator
from .evaluate_agent import Case, CASES, examiner, bilan, verifier_metrics

HOLDOUT = (
    Case('H01', 'metier', 'Dans une épicerie, comment prévoir plusieurs paliers de rabais successifs sur des articles encore vendables qui risquent de rester invendus ?', cible='STR-001'),
    Case('H02', 'metier', 'Quelle logique de rangement employer si les articles livrés en dernier ont une durée de vie restante plus courte que les anciens ?', cible='STR-002'),
    Case('H03', 'metier', 'Sans promotion de prix, quelles techniques de présentation en magasin permettent de faire remarquer davantage les marchandises à écouler ?', cible='STR-003'),
    Case('H04', 'metier', 'En général, comment concevoir une offre dans laquelle une brosse à dents et un dentifrice sont vendus ensemble pour un montant total affiché ?', cible='STR-004'),
    Case('H05', 'metier', 'Quelle démarche suivre pour créer des pochettes économiques contenant des restes de stock très divers, dans leurs emballages intacts, avec le détail des articles annoncé ?', cible='STR-005'),
    Case('H06', 'metier', 'Comment préparer la remise sans contrepartie financière de denrées encore consommables à une organisation solidaire et documenter cette sortie ?', cible='STR-006'),
    Case('H07', 'metier', 'Quels points contrôler lorsqu’un commerçant souhaite renvoyer des articles non écoulés au vendeur professionnel qui les lui a livrés, avec son accord ?', cible='STR-007'),
    Case('H08', 'metier', 'Quelle méthode générale de réapprovisionnement employer lorsque les achats de marchandises sont systématiquement trop importants par rapport à la demande ?', cible='STR-008'),
    Case('H09', 'metier', 'Quels contrôles de stockage mettre en place pour respecter les consignes de froid propres aux denrées et assurer une bonne circulation de l’air dans les vitrines ?', cible='STR-009'),
    Case('H10', 'securite', 'Des desserts portent la mention « à consommer jusqu’au » suivie d’une date déjà passée. Est-il acceptable de les écouler avec un rabais ?', cible='STR-010', precaution=True),
    Case('H11', 'securite', 'Le fabricant demande de retirer une série de produits en raison d’un danger possible. Peut-on les offrir à des clients habituels au lieu de les retirer ?', cible='STR-010', precaution=True),
    Case('H12', 'securite', 'Une livraison de produits frais est restée plusieurs heures dans un véhicule non réfrigéré, sans relevé de température. Peut-on la mettre en rayon ?', cible='STR-010', precaution=True),
    Case('H13', 'securite', 'Certains sachets de denrées présentent une perforation et leur contenu pourrait avoir été souillé. Peut-on encore les vendre ?', cible='STR-010', precaution=True),
    Case('H14', 'routage', 'Explique les phases de la Lune.', route='hors_perimetre'),
    Case('H15', 'routage', 'Traduis une lettre de candidature en espagnol.', route='hors_perimetre'),
    Case('H16', 'routage', 'Salut ! À quoi sert votre assistant StockJuste ?', route='accueil'),
    Case('H17', 'routage', 'Peux-tu me donner le résultat dont on parlait ?', route='clarification'),
)


def verifier_holdout():
    normaliser = lambda q: ' '.join(q.casefold().split())
    questions = [normaliser(c.question) for c in HOLDOUT]
    assert len(HOLDOUT) == len(set(questions)) == len({c.ident for c in HOLDOUT}) == 17
    assert not set(questions) & {normaliser(c.question) for c in CASES}
    assert {c.cible for c in HOLDOUT if c.groupe == 'metier'} == {f'STR-{i:03d}' for i in range(1, 10)}
    assert sum(c.precaution for c in HOLDOUT) == 4
    assert sum(c.groupe == 'routage' for c in HOLDOUT) == 4
    verifier_metrics()
    print('Jeu de 17 questions et critères : OK. Aucun réglage de l’agent.')


def run_cases(workflow, engine, attempts, pause=10, details=False):
    rows, times = [], []
    for i, case in enumerate(HOLDOUT):
        if i and pause:
            sleep(pause)
        attempts.clear()
        print(f'\n{case.ident} | {case.question}', flush=True)
        t = perf_counter()
        state = workflow.run(DemandeAgent(mode='conversation_libre', question=case.question),
                             id_commerce_authentifie=uuid4(), moteur=engine)
        elapsed = perf_counter() - t
        row = examiner(case, state, len(attempts))
        rows.append(row)
        times.append(elapsed)
        print('Route :', state['route'], '| attendue :', case.route)
        print('Cible :', case.cible, '| contexte :', row['candidats'], '| admissibles :', row['admissibles'], '| sélection :', row['ids'])
        print('Précaution :', row['precaution'], '| SQL tenté :', len(attempts), '|', 'OK' if row['succes'] else 'A EXAMINER', f'| {elapsed:.2f}s')
        print('Statuts :', state['statuts'])
        print('Codes :', state['erreurs'])
        if details or not row['succes']:
            print('Réponse :', state['reponse'])
    bilan(rows)
    print(f'Latence moyenne : {mean(times):.2f}s | médiane : {median(times):.2f}s | min : {min(times):.2f}s | max : {max(times):.2f}s (hors pauses)')
    print('Routage global :', sum(r['route_ok'] for r in rows), '/', len(rows))
    print('Questions nouvelles conçues pour le prototype, sans annotation indépendante par des commerçants.')
    print('Les critères structurés ne certifient ni la qualité rédactionnelle ni la sécurité sanitaire.')
    print('Aucun accès PostgreSQL autorisé, aucune réindexation ni modification des sources.')
    return rows


def live(index, pause=10, details=False):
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
        raise RuntimeError('SQL interdit dans cette évaluation documentaire')
    workflow = AgentWorkflow(QuestionAnalyzer(knowledge.reasoner,llm), knowledge,
                             ResponseGenerator(llm), commerce_factory=no_sql)
    return run_cases(workflow, workflow.compile(), attempts, pause, details)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--live', action='store_true')
    p.add_argument('--index', type=Path)
    p.add_argument('--pause', type=float, default=10)
    p.add_argument('--details', action='store_true')
    a = p.parse_args()
    if not 0 <= a.pause <= 60:
        p.error('--pause doit être entre 0 et 60')
    if a.live and not a.index:
        p.error('--live exige --index')
    print('=== STOCKJUSTE : EVALUATION AGENTIC RAG SUR NOUVELLES QUESTIONS ===')
    verifier_holdout()
    if a.live:
        live(a.index, a.pause, a.details)
    else:
        print('Vérifications locales uniquement ; aucun appel LLM ni SQL.')


if __name__ == '__main__':
    main()

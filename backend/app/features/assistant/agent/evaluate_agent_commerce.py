"""Tests d'intégration du Copilote sur un commerce de démonstration autorisé.
Aucun changement de données, pas de réindexation. Comparaison avec SELECT
indépendants. Les quatre questions sont des formulations de test prédéfinies.
Ne pas exécuter sur un commerce réel. Le code DEMO-010 est envoyé au LLM.
"""
from __future__ import annotations
import argparse
import os
import re
from contextlib import contextmanager
from datetime import datetime, timedelta
from pathlib import Path
from time import perf_counter, sleep
from uuid import UUID
from zoneinfo import ZoneInfo

from .agent_state import DemandeAgent
from .agent_tools import CommerceTools, KnowledgeTools, load_sql_bindings, json_safe
from .agent_workflow import AgentWorkflow, uuid_equal
from .question_analyzer import QuestionAnalyzer
from .response_generator import ResponseGenerator


def objets(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            if isinstance(child, (dict, list)):
                yield from objets(child)
    elif isinstance(value, list):
        for child in value:
            yield from objets(child)


def meme_lot(row, attendu):
    return (uuid_equal(row.get('id_lot'), attendu['id_lot'])
            and uuid_equal(row.get('id_produit'), attendu['id_produit'])
            and type(row.get('quantite_restante')) is int
            and row['quantite_restante'] == attendu['quantite_restante']
            and row.get('date_peremption') == attendu['date_peremption'])


def lot_present(value, attendu):
    return any(meme_lot(row, attendu) for row in objets(value))


def lot_visible(reponse, lot):
    # Vérifier les trois faits sur une même ligne et non des chiffres isolés.
    return any(all(re.search(r"(?:^|;\s*|\-\s*)" + re.escape(field) + r"(?=\s*(?:;|$))", line)
                   for field in (f"Lot : {lot['numero_lot']}", f"Quantité restante : {lot['quantite_restante']}", f"Date enregistrée : {lot['date_peremption']}"))
               for line in reponse.splitlines())


def reference_sql(session, commerce):
    from sqlalchemy import text
    p = session.execute(text('''SELECT id_produit, code_produit, nom_produit, est_perissable, prix_vente
       FROM produits WHERE id_commerce=:c AND code_produit='DEMO-010' AND est_actif IS TRUE'''), {'c':commerce}).mappings().one_or_none()
    if p is None:
        raise ValueError('Produit de démonstration absent')
    p = dict(p)
    lots = [dict(r) for r in session.execute(text('''SELECT l.id_lot, l.id_produit, l.numero_lot,
       l.quantite_restante, l.date_peremption FROM lots_stock l JOIN produits p ON p.id_produit=l.id_produit
       WHERE p.id_commerce=:c AND p.est_actif IS TRUE AND l.id_produit=:p AND l.quantite_restante>0
       ORDER BY l.numero_lot,l.id_lot LIMIT 101'''), {'c':commerce,'p':p['id_produit']}).mappings()]
    if len(lots)>100:
        raise ValueError('Référence stock trop volumineuse')
    zone=ZoneInfo('Africa/Casablanca')
    today=datetime.now(zone).date()
    start=datetime.combine(today-timedelta(days=30),datetime.min.time(),tzinfo=zone)
    end=datetime.combine(today,datetime.min.time(),tzinfo=zone)
    ventes=session.execute(text('''SELECT COALESCE(SUM(l.quantite),0) AS quantite,
       COUNT(DISTINCT v.id_vente) AS transactions
       FROM lignes_vente l JOIN ventes v ON v.id_vente=l.id_vente
       JOIN produits p ON p.id_produit=l.id_produit
       WHERE p.id_commerce=:c AND v.id_commerce=:c AND l.id_produit=:p
         AND v.statut='VALIDEE' AND v.date_vente>=:start AND v.date_vente<:end'''),
       {'c':commerce,'p':p['id_produit'],'start':start,'end':end}).mappings().one()
    return json_safe({'produit':p,'lots':lots,'ventes':dict(ventes),'jour':today})


def evaluer(nom, s, ref, target):
    checks={}
    def check(label, value): checks[label]=bool(value)
    data=s.get('donnees_commerce') or {}; risques=s.get('analyse_risques') or {}
    controls=s.get('controles_metier') or {}; stat=s.get('statuts') or {}
    response=s.get('reponse') or ''; proposals=s.get('strategies_proposees') or []
    ids={x['strategie_id'] for x in proposals}
    check('Route métier',s.get('route')=='metier')
    check('Pas d’erreur enregistrée',not s.get('erreurs') and stat.get('generation') in ('ok','degrade'))
    check('Réponse non vide',bool(response.strip()))
    check('Stratégies admissibles et référencées',ids<=set(controls.get('ids_admissibles_contextuels',[])) and ids=={r['source_id'] for r in s.get('references',[])})
    check('Aucune certification ou autorisation',all(controls.get(k) is False for k in ('autorisation_vente_ou_don','applicabilite_verifiee','securite_certifiee')) and all(x.get('autorisation_vente_ou_don') is False for x in proposals))
    if nom=='stock':
        rows=data.get('rechercher_lots'); p=data.get('obtenir_produit') or {}
        check('Produit exact',uuid_equal(p.get('id_produit'),ref['produit']['id_produit']))
        check('Lots, dates et quantités conformes au SELECT',isinstance(rows,list) and len(rows)==len(ref['lots']) and all(lot_present(rows,l) for l in ref['lots']))
        check('Faits visibles dans la réponse',all(lot_visible(response,l) for l in ref['lots']))
        check('Lecture commerciale réussie',stat.get('donnees_commerce')=='ok')
    elif nom=='ventes':
        v=data.get('bilan_ventes_produit') or {}; expected=ref['ventes']['quantite']
        qty=v.get('quantite_vendue',v.get('total_quantite_vendue'))
        check('Produit exact',uuid_equal(v.get('id_produit'),ref['produit']['id_produit']))
        check('Quantité vendue conforme au SELECT',type(qty) is int and qty==expected)
        check('Présence/absence de ventes conforme',v.get('ventes_enregistrees') is (ref['ventes']['transactions']>0))
        check('Quantité et présence visibles',f'Quantité vendue : {expected}' in response and f"Ventes enregistrées : {'oui' if ref['ventes']['transactions'] else 'non'}" in response)
        check('Lecture commerciale réussie',stat.get('donnees_commerce')=='ok')
    elif nom=='conseil':
        check('Alerte relue et revalidée','obtenir_contexte_alerte' in data and 'alerte_non_revalidee' not in s.get('donnees_manquantes',[]) and stat.get('donnees_commerce')=='ok')
        check('Lot conforme au SELECT',meme_lot(data.get('obtenir_lot') or {},target))
        check('Calcul ciblé du risque exécuté',bool(risques.get('analyser_risque_lot')) and stat.get('risques')=='ok')
        check('Lot visible dans la réponse',lot_visible(response,target))
        check('Conseil documenté',bool(ids))
        if controls.get('suspendre_pistes_commerciales'):
            check('Précaution prioritaire','STR-010' in ids and ids<={'STR-009','STR-010'} and 'Suspendez la vente' in response)
        else:
            check('Stratégie anti-gaspillage pertinente',bool(ids & {'STR-001','STR-002','STR-003','STR-004','STR-005','STR-006','STR-007'}))
    elif nom=='diagnostic':
        result=risques.get('diagnostiquer_risques_commerce')
        check('Diagnostic exécuté',bool(result) and stat.get('risques')=='ok')
        check('Lot à échéance proche présent avec faits exacts',lot_present(result,target))
        check('Lot visible dans la réponse',lot_visible(response,target))
    else:
        raise ValueError('Scénario inconnu')
    return checks


def verifier():
    from uuid import uuid4
    p,l=map(str,(uuid4(),uuid4()))
    lot={'id_produit':p,'id_lot':l,'numero_lot':'TEST-001','quantite_restante':12,'date_peremption':'2026-12-05'}
    assert lot_present({'resultats':[{'lot':lot}]},lot)
    assert not lot_present({'lot':{**lot,'quantite_restante':0}},lot)
    assert not lot_present({'lot':{**lot,'id_produit':str(uuid4())}},lot)
    assert not lot_present({'lot':{**lot,'date_peremption':'2026-12-06'}},lot)
    line='Lot : TEST-001 ; Quantité restante : 12 ; Date enregistrée : 2026-12-05'
    assert lot_visible(line,lot)
    assert not lot_visible(line.replace('12','120',1),lot)
    ref={'produit':{'id_produit':p},'lots':[lot],'ventes':{'quantite':0,'transactions':0}}
    s={'route':'metier','statuts':{'generation':'ok','donnees_commerce':'ok'},'erreurs':[],
       'controles_metier':dict(autorisation_vente_ou_don=False,applicabilite_verifiee=False,securite_certifiee=False),
       'donnees_commerce':{'obtenir_produit':{'id_produit':p},'rechercher_lots':[lot]},'reponse':line}
    assert all(evaluer('stock',s,ref,lot).values())
    s['donnees_commerce']['rechercher_lots']=[]
    assert not all(evaluer('stock',s,ref,lot).values())
    print('Comparaisons locales et cas négatifs : OK')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--commerce',type=UUID)
    parser.add_argument('--index',type=Path)
    parser.add_argument('--pause',type=float,default=10)
    parser.add_argument('--self-test',action='store_true')
    args=parser.parse_args()
    print('=== STOCKJUSTE : EVALUATION COMMERCIALE REELLE ===')
    verifier()
    if args.self_test: return
    if not args.commerce or not args.index or not 0<=args.pause<=60:
        parser.error('--commerce et --index requis ; pause entre 0 et 60')
    from dotenv import load_dotenv
    from sqlalchemy import text
    from langchain_groq import ChatGroq
    from ..knowledge_graph.graph_builder import BASE, REVIEW
    load_dotenv(Path(__file__).resolve().parents[4]/'.env',override=False)
    if not os.getenv('GROQ_API_KEY'): raise SystemExit('GROQ_API_KEY manquante')
    try:
        factory,functions=load_sql_bindings()
        @contextmanager
        def readonly():
            with factory() as db:
                if db.execute(text('SHOW transaction_read_only')).scalar_one()!='on':
                    raise RuntimeError('Transaction non read-only')
                yield db
        with readonly() as db: ref=reference_sql(db,args.commerce)
    except Exception as exc:
        raise SystemExit(f'Préflight SQL interrompu : {type(exc).__name__}') from None
    targets=[l for l in ref['lots'] if l['numero_lot']=='TEST-001']
    if len(targets)!=1: raise SystemExit('Lot TEST-001 actif et disponible non unique ou absent')
    target=targets[0]
    try: delta=(datetime.fromisoformat(target['date_peremption']).date()-datetime.fromisoformat(ref['jour']).date()).days
    except (ValueError,TypeError): raise SystemExit('Date du lot indisponible') from None
    if not 1<=delta<=7: raise SystemExit('Lot TEST-001 hors scénario échéance proche (1 à 7 jours)')
    print('Référence SELECT :',len(ref['lots']),'lots ;',sum(l['quantite_restante'] for l in ref['lots']),'unités ; lot cible',target['quantite_restante'],'unités ; échéance J+',delta)
    print('Ventes sur 30 jours complets :',ref['ventes']['quantite'],'unités ;',ref['ventes']['transactions'],'transactions')
    print('Produit marqué périssable :',ref['produit']['est_perissable'])
    if not ref['produit']['est_perissable']: print('ATTENTION : métadonnée périssable incohérente à vérifier, aucune correction automatique.')
    llm=ChatGroq(model=os.getenv('LLM_MODEL','openai/gpt-oss-120b'),temperature=0,timeout=30,max_retries=1)
    knowledge=KnowledgeTools.open(args.index,REVIEW,BASE)
    def commerce_factory(state):
        if not uuid_equal(state['id_commerce'],args.commerce): raise ValueError('Commerce inattendu')
        return CommerceTools.from_state(state,bindings=(readonly,functions))
    w=AgentWorkflow(QuestionAnalyzer(knowledge.reasoner,llm),knowledge,ResponseGenerator(llm),commerce_factory=commerce_factory)
    engine=w.compile()
    ctx={'type_alerte':'peremption','id_produit':target['id_produit'],'id_lot':target['id_lot']}
    cases=[('stock','conversation_libre','Stock de DEMO-010',None),('ventes','conversation_libre','Ventes de DEMO-010',None),
           ('conseil','conseil_contextuel','Comment éviter le gaspillage de ce lot proche de son échéance ? Proposez une stratégie anti-gaspillage conditionnelle.',ctx),
           ('diagnostic','diagnostic_intelligent','Quels lots de mon commerce sont proches de leur échéance ? Faites un diagnostic des risques de gaspillage.',None)]
    successes=0
    for i,(name,mode,q,context) in enumerate(cases):
        if i: sleep(args.pause)
        print(f'\n--- {name.upper()} | {mode} ---',flush=True)
        start=perf_counter()
        s=w.run(DemandeAgent(mode=mode,question=q,contexte_alerte=context),id_commerce_authentifie=args.commerce,moteur=engine)
        checks=evaluer(name,s,ref,target)
        checks['Commerce inchangé']=uuid_equal(s.get('id_commerce'),args.commerce)
        for label,ok in checks.items(): print(label,':','OK' if ok else 'A EXAMINER')
        successes+=all(checks.values())
        print('Statuts :',s['statuts'],'| Codes :',s['erreurs'])
        print('Stratégies :',[p['strategie_id'] for p in s['strategies_proposees']])
        print(f'Durée : {perf_counter()-start:.2f}s\nRéponse :\n{s["reponse"]}')
    with readonly() as db: after=reference_sql(db,args.commerce)
    print(f'\nScénarios satisfaisant tous les critères : {successes}/{len(cases)}')
    print('Référence stable entre début et fin :',ref==after)
    if ref!=after: print('Données modifiées concurremment : comparaison à répéter.')
    if not ref['ventes']['transactions']: print('Historique non vide : NON TESTE ; estimation chiffrée avec ventes : NON TESTEE.')
    print('Aucune écriture PostgreSQL, aucune réindexation. Pas de certification sanitaire ni validation indépendante de la formule de risque.')
    if successes!=len(cases) or ref!=after: raise SystemExit(1)

if __name__=='__main__': main()

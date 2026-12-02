"""StockJuste — orchestration V1 des composants déjà validés.
Tests sans réseau/SQL : python -m app.features.assistant.agent.agent_workflow
Tests documentaires réels : ajouter --live --index <dossier READY>.
Ne pas exposer le State interne au client. L'autorisation du commerce relève
obligatoirement du backend, avant run(). Pas de checkpointer ni d'écriture.
"""
from __future__ import annotations

import argparse
import os
import re
import unicodedata
from copy import deepcopy
from datetime import datetime, date
from pathlib import Path
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from .agent_state import AgentState, DemandeAgent, ContexteAlerte, creer_etat, appliquer_analyse
from .agent_planner import router, planifier
from .agent_tools import CommerceTools, KnowledgeTools
from .question_analyzer import QuestionAnalyzer
from .context_fusion import fusionner_contexte, verifier_fiche, fiche_test
from .business_controls import controler_metier
from .response_generator import ResponseGenerator, observations


def normaliser(s):
    return ' '.join(unicodedata.normalize('NFC', s).casefold().split())


def cible_explicite(question):
    """Sous-ensemble volontairement borné de formulations. Aucun UUID par le LLM.
    En cas de doute, clarification; aucun inventaire global par défaut.
    """
    q = question.strip().rstrip(' ?.!').strip()
    patterns = [
        ('stock', r'(?:stock|quantite|quantité|lots)\s+(?:de|du|des|pour)\s+(.+)'),
        ('stock', r'(?:je (?:veux|souhaite) savoir )?combien (?:il (?:me )?reste|reste-t-il|m[e’\']? reste-t-il)\s+(?:de|du|des)\s+(.+)'),
        ('ventes', r'(?:bilan des ventes|ventes)\s+(?:de|du|des|pour)\s+(.+)'),
    ]
    for kind, pattern in patterns:
        m = re.fullmatch(pattern, q, flags=re.I)
        if not m:
            continue
        name = re.sub(r'\s+dans mon (?:commerce|magasin|stock)$', '', m.group(1), flags=re.I).strip(' «»"\'')
        if not 1 <= len(name) <= 120 or re.search(r'[\r\n;?]|\b(?:et|ou)\b', name, re.I):
            return None
        # Pas de demande générique ou identifiant arbitraire injecté.
        if normaliser(name) in {'tout', 'tous', 'mes produits', 'produits', 'mon commerce', 'magasin'}:
            return None
        return kind, name
    return None


def uuid_equal(a, b):
    try: return UUID(str(a)) == UUID(str(b))
    except (TypeError, ValueError, AttributeError): return False


def lot_revalide(lot, alert, jours, today):
    """Relire le lot avec l'outil SQL propriétaire, puis recalculer l'alerte.
    Ne déduit jamais une autorisation sanitaire de cette vérification.
    """
    if not isinstance(lot, dict) or not uuid_equal(lot.get('id_lot'), alert.id_lot) or not uuid_equal(lot.get('id_produit'), alert.id_produit):
        return False
    if lot.get('est_actif') is not True or type(lot.get('quantite_restante')) is not int or lot['quantite_restante'] <= 0:
        return False
    try: delta = (date.fromisoformat(lot['date_peremption']) - today).days
    except (KeyError, TypeError, ValueError): return False
    return delta < 0 if alert.type_alerte == 'perime' else 0 <= delta <= jours


class AgentWorkflow:
    def __init__(self, analyzer, knowledge, generator, *, commerce_factory=None):
        self.analyzer, self.knowledge, self.generator = analyzer, knowledge, generator
        self.commerce_factory = commerce_factory or CommerceTools.from_state

    def analyser(self, state):
        return appliquer_analyse(state, self.analyzer.analyser(state['question']))

    def executer(self, state):
        """Interpréteur fermé du plan; pas d'exécution de code ou de SQL libre."""
        if state['route'] != 'metier': return {}
        status = dict(state['statuts']); errors = deepcopy(state['erreurs']); missing = list(state['donnees_manquantes'])
        docs, data, risks = [], {}, {}
        failures = set(); commerce = None; alert_ok = False
        def fail(phase, code):
            failures.add(phase); errors.append({'etape': phase, 'code': code})
        def sql():
            nonlocal commerce
            if commerce is None: commerce = self.commerce_factory(state)
            return commerce
        def fiche(f):
            verifier_fiche(f); docs.append(f)
        for step in state['plan_outils']:
            name, args, condition = step['outil'], step['arguments'], step['condition']
            if name == 'rechercher_fiches' and condition == 'toujours':
                try:
                    for f in self.knowledge.rechercher_fiches(args['question'], args['max_strategies']): fiche(f)
                except Exception: fail('vectoriel', 'RECHERCHE_DOCUMENTAIRE_ECHOUEE')
            elif name == 'obtenir_fiche_complete' and condition == 'fiche_non_deja_recuperee':
                try:
                    sid = args['strategie_id']
                    # Même si déjà trouvée, préserver la provenance de l'expansion KG.
                    f = self.knowledge.obtenir_fiche_complete(sid)
                    if f['strategy_id'] != sid: raise ValueError('Fiche incorrecte')
                    fiche(f)
                except Exception: fail('vectoriel', 'EXPANSION_DOCUMENTAIRE_ECHOUEE')
            elif name == 'obtenir_contexte_alerte' and condition == 'toujours':
                try:
                    alert = ContexteAlerte.model_validate(state['contexte_alerte'])
                    if alert.model_dump(mode='json') != args['contexte']: raise ValueError('Alerte incohérente')
                    result = sql().obtenir_contexte_alerte(alert, jours=args['jours'])
                    if not isinstance(result, dict) or not result: raise ValueError('Alerte indisponible')
                    if alert.id_lot:
                        lot = sql().obtenir_lot(alert.id_lot)
                        if isinstance(lot, dict) and uuid_equal(lot.get('id_lot'), alert.id_lot) and uuid_equal(lot.get('id_produit'), alert.id_produit):
                            data[name] = result
                            data['obtenir_lot'] = lot
                        today = datetime.now(ZoneInfo('Africa/Casablanca')).date()
                        alert_ok = lot_revalide(lot, alert, args['jours'], today)
                        if not alert_ok: missing.append('alerte_non_revalidee')
                    else:
                        product = sql().obtenir_produit(alert.id_produit)
                        if not isinstance(product, dict) or not uuid_equal(product.get('id_produit'), alert.id_produit) or product.get('est_actif') is not True:
                            raise ValueError('Produit indisponible')
                        data[name] = result
                        data['obtenir_produit'] = product
                        lots = sql().rechercher_lots(id_produit=alert.id_produit, limite=100)
                        if not isinstance(lots, list) or len(lots) >= 100 or any(not isinstance(l, dict) or not uuid_equal(l.get('id_produit'), alert.id_produit) or type(l.get('quantite_restante')) is not int or l['quantite_restante'] < 0 for l in lots):
                            raise ValueError('Stock non vérifiable')
                        data['rechercher_lots'] = lots
                        seuil = product.get('seuil_minimal')
                        if type(seuil) is not int or seuil < 0 or sum(l['quantite_restante'] for l in lots) >= seuil:
                            missing.append('alerte_non_revalidee')
                except Exception:
                    fail('donnees_commerce', 'CONTEXTE_ALERTE_INDISPONIBLE'); missing.append('alerte_non_revalidee')
            elif name == 'analyser_risque_lot' and condition == 'alerte_revalidee_et_lot_appartenant_au_commerce':
                if not alert_ok or not uuid_equal(args['id_lot'], (state['contexte_alerte'] or {}).get('id_lot')):
                    status['risques'] = 'non_requis'; continue
                try:
                    result = sql().analyser_risque_lot(args['id_lot'], periode_ventes=args['periode_ventes'])
                    if not isinstance(result, dict) or not result: raise ValueError('Risque indisponible')
                    risks[name] = result
                except Exception: fail('risques', 'RISQUE_LOT_INDISPONIBLE')
            elif name == 'diagnostiquer_risques_commerce' and condition == 'toujours':
                try:
                    result = sql().diagnostiquer_risques_commerce(**args)
                    if not isinstance(result, dict): raise ValueError('Diagnostic indisponible')
                    risks[name] = result
                except Exception: fail('risques', 'DIAGNOSTIC_INDISPONIBLE')
                # Le diagnostic contient déjà ses observations SQL; éviter un doublon.
                status['donnees_commerce'] = 'non_requis'
            elif name == 'resoudre_cible_commerciale' and condition == 'cible_et_intention_a_identifier':
                status['risques'] = 'non_requis'
                target = cible_explicite(state['question'])
                if target is None:
                    status['donnees_commerce'] = 'non_requis'; continue
                kind, query = target
                try:
                    found = sql().rechercher_produits(recherche=query, limite=100)
                    if not isinstance(found, list): raise ValueError('Recherche indisponible')
                    matches = [p for p in found if isinstance(p, dict) and p.get('est_actif') is True and any(isinstance(p.get(k), str) and normaliser(p[k]) == normaliser(query) for k in ('nom_produit','code_produit'))]
                    # Ne pas choisir une correspondance approximative ou une liste tronquée.
                    if len(found) >= 100 or len(matches) != 1:
                        missing.append('cible_commerciale_non_unique_ou_introuvable'); status['donnees_commerce'] = 'non_requis'; continue
                    p = matches[0]; pid = str(UUID(str(p['id_produit'])))
                    data['obtenir_produit'] = p
                    if kind == 'stock':
                        result = sql().rechercher_lots(id_produit=pid, limite=100)
                        if not isinstance(result, list) or any(not isinstance(l, dict) or not uuid_equal(l.get('id_produit'), pid) for l in result): raise ValueError('Lots incohérents')
                        data['rechercher_lots'] = result
                        if len(result) >= 100: missing.append('stock_affichage_partiel')
                    else:
                        result = sql().bilan_ventes_produit(pid, jours=30)
                        if not isinstance(result, dict) or not uuid_equal(result.get('id_produit'), pid): raise ValueError('Ventes incohérentes')
                        data['bilan_ventes_produit'] = result
                    missing = [x for x in missing if x != 'cible_et_intention_commerciales_a_resoudre']
                except Exception: fail('donnees_commerce', 'LECTURE_CIBLE_INDISPONIBLE')
            else:
                raise ValueError('Action du plan inconnue ou condition incompatible.')
        for phase, result in [('vectoriel', docs), ('donnees_commerce', data), ('risques', risks)]:
            if phase in failures: status[phase] = 'degrade' if result else 'erreur'
            elif status[phase] == 'en_attente': status[phase] = 'ok' if result else 'non_requis'
        return dict(contexte_vectoriel=docs, donnees_commerce=data or None, analyse_risques=risks or None,
                    statuts=status, erreurs=errors, donnees_manquantes=list(dict.fromkeys(missing)))

    def controles(self, state):
        patch = controler_metier(state)
        c = patch.get('controles_metier') or {}
        # La vigilance peut n'apparaître qu'après lecture SQL. Récupérer alors
        # STR-010 si possible, puis refaire fusion et contrôles, une seule fois.
        if state['route'] == 'metier' and c.get('suspendre_pistes_commerciales') and 'STR-010' not in c.get('ids_admissibles_contextuels', []):
            s = {**state, **patch}
            try:
                f = self.knowledge.obtenir_fiche_complete('STR-010'); verifier_fiche(f)
                if f['strategy_id'] != 'STR-010': raise ValueError('Fiche incorrecte')
                s['contexte_vectoriel'] = [*state['contexte_vectoriel'], f]
                s['statuts'] = {**s['statuts'], 'vectoriel': 'ok' if state['statuts']['vectoriel'] == 'non_requis' else state['statuts']['vectoriel']}
                s['donnees_manquantes'] = [m for m in s['donnees_manquantes'] if m != 'fiche_complete_manquante:STR-010']
                fused = fusionner_contexte(s); s.update(fused)
                return {'contexte_vectoriel': s['contexte_vectoriel'], **fused, **controler_metier(s)}
            except Exception:
                return {**patch, 'erreurs': [*state['erreurs'], {'etape':'controles','code':'FICHE_SECURITE_INDISPONIBLE'}]}
        return patch

    def generer(self, state):
        c = state.get('controles_metier') or {}
        if state['route'] == 'metier' and not c.get('suspendre_pistes_commerciales'):
            missing = state['donnees_manquantes']
            if 'alerte_non_revalidee' in missing:
                return dict(reponse='L’alerte n’a pas pu être revalidée avec les données actuelles. Consultez son état dans StockJuste avant de choisir une stratégie.', strategies_proposees=[], references=[], statuts={**state['statuts'], 'generation':'degrade'})
            if 'cible_et_intention_commerciales_a_resoudre' in missing:
                return dict(reponse='Je ne peux pas identifier avec certitude le produit ou la donnée demandée. Précisez son nom exact ou son code, par exemple « Stock de Lait entier » ou « Ventes de Lait entier ». Aucun résultat commercial ne peut être déduit de cette absence.', strategies_proposees=[], references=[], statuts={**state['statuts'], 'generation':'degrade'})
            target = cible_explicite(state['question']) if state['mode']=='conversation_libre' else None
            if target and state['donnees_commerce'] is not None:
                lines = observations(state['contexte_fusionne'])
                if target[0]=='stock': lines.append('Quantités par lot retourné : pas de total exhaustif garanti (100 lots maximum, 12 affichés par outil).')
                else: lines.append('Bilan sur les 30 derniers jours complets, selon les données disponibles.')
                return dict(reponse='\n\n'.join(lines), strategies_proposees=[], references=[], statuts={**state['statuts'], 'generation':'ok' if state['statuts']['donnees_commerce']=='ok' else 'degrade'})
        patch = self.generator.generer(state)
        if 'alerte_non_revalidee' in state['donnees_manquantes'] and state['route']=='metier':
            patch['reponse'] = 'L’alerte n’a pas pu être revalidée avec les données actuelles. Vérifiez sa situation avant toute action.\n\n' + patch['reponse']
            patch['statuts']['generation'] = 'degrade'
        return patch

    def nodes(self):
        return [('analyse', self.analyser), ('route', router), ('plan', planifier), ('outils', self.executer),
                ('fusion', fusionner_contexte), ('controles', self.controles), ('generation', self.generer)]

    def compile(self):
        from langgraph.graph import StateGraph, START, END
        g = StateGraph(AgentState)
        nodes = self.nodes()
        # Les noms de nœuds ne doivent pas entrer en collision avec les clés du State.
        for name, fn in nodes: g.add_node('node_'+name, fn)
        g.add_edge(START, 'node_analyse')
        for a,b in zip(nodes,nodes[1:]): g.add_edge('node_'+a[0], 'node_'+b[0])
        g.add_edge('node_generation', END)
        return g.compile()

    def run(self, demande, *, id_commerce_authentifie, moteur=None):
        """Le backend doit avoir vérifié l'appartenance. State interne uniquement.
        Les exceptions structurelles interrompent la demande, sans exposer les faits.
        """
        state = creer_etat(demande, id_commerce_authentifie=id_commerce_authentifie)
        try:
            return (moteur if moteur is not None else self.compile()).invoke(deepcopy(state))
        except Exception:
            # Ne pas renvoyer de texte brut d'exception, trace ou données partielles.
            state['statuts']['generation'] = 'erreur'
            state['erreurs'].append({'etape':'workflow','code':'WORKFLOW_INTERROMPU'})
            state['reponse'] = 'Je ne peux pas traiter cette demande de façon fiable actuellement. En cas de doute sur la sécurité d’un produit, suspendez sa vente et son don et faites vérifier son état.'
            return state


class MoteurTest:
    """Exécution séquentielle des vrais nœuds pour tests sans LangGraph."""
    def __init__(self, workflow): self.workflow = workflow
    def invoke(self, state):
        for _, fn in self.workflow.nodes(): state.update(fn(state))
        return state


def verifier(*, sequentiel=False):
    from types import SimpleNamespace
    from datetime import timedelta
    commerce, prod, lot = map(str, (uuid4(), uuid4(), uuid4()))
    calls = []
    class Analyzer:
        def analyser(self,q):
            scope = 'hors_perimetre' if q=='Capitale ?' else 'accueil' if q=='Bonjour' else 'incertain' if q=='Et celui-là ?' else 'metier'
            besoin = 'commerce' if q.startswith(('Stock','Ventes','Combien')) else 'aucun'
            vig = q=='Contamination'
            return {'statut_analyse':'ok','perimetre':scope,'besoin_donnees':besoin,'mentions_llm':[], 'graphe':{'candidats':[], 'vigilance':vig},'vigilance_a_verifier':vig,'autorisation_vente_ou_don':False,'applicabilite_verifiee':False}
    class Knowledge:
        def rechercher_fiches(self,q,max_strategies=2):
            calls.append('vectoriel'); return [fiche_test('STR-002')]
        def obtenir_fiche_complete(self,sid): calls.append(sid); return fiche_test(sid,True)
    class LLM:
        def invoke(self,m):
            calls.append('llm_generation'); assert commerce not in str(m) and 'PRIVE_TEST' not in str(m)
            return SimpleNamespace(content='{"strategies":["STR-002"],"intention":"conseil"}')
    product = {'id_produit':prod, 'nom_produit':'PRIVE_TEST','code_produit':'LAIT','est_actif':True,'est_perissable':True,'prix_vente':10,'seuil_minimal':10}
    row = {'id_produit':prod,'id_lot':lot,'est_actif':True,'est_perissable':True,'quantite_restante':5,'date_peremption':(datetime.now(ZoneInfo('Africa/Casablanca')).date()+timedelta(days=3)).isoformat()}
    class SQL:
        def rechercher_produits(self,**kwargs): calls.append('produits'); return [product]
        def rechercher_lots(self,**kwargs): calls.append('lots'); assert uuid_equal(kwargs['id_produit'],prod); return [row]
        def obtenir_produit(self,pid): calls.append('produit'); assert uuid_equal(pid,prod); return product
        def bilan_ventes_produit(self,pid,**kwargs): calls.append('ventes'); assert pid==prod; return {'id_produit':prod,'quantite_vendue':0}
        def obtenir_contexte_alerte(self,ctx,**kwargs): calls.append('alerte'); return {'lot':row}
        def obtenir_lot(self,pid): calls.append('lot'); return row
        def analyser_risque_lot(self,pid,**kwargs): calls.append('risque'); return {'lot':row,'quantite_a_risque':2}
        def diagnostiquer_risques_commerce(self,**kwargs): calls.append('diagnostic'); return {'lots':[row]}
    def factory(s): assert s['id_commerce']==commerce; return SQL()
    w = AgentWorkflow(Analyzer(),Knowledge(),ResponseGenerator(LLM()),commerce_factory=factory)
    engine = MoteurTest(w) if sequentiel else w.compile()
    def run(q,mode='conversation_libre',context=None):
        calls.clear(); s=w.run(DemandeAgent(mode=mode,question=q,contexte_alerte=context),id_commerce_authentifie=commerce,moteur=engine)
        assert s['statuts']['generation']!='erreur', s['erreurs']
        assert s['id_commerce']==commerce and s['reponse']
        return s
    for q in ('Bonjour','Capitale ?','Et celui-là ?'):
        s=run(q); assert not calls and not s['strategies_proposees']
    print('Trois routes simples sans outil : OK')
    s=run('Rotation FEFO'); assert calls==['vectoriel','llm_generation'] and s['strategies_proposees'][0]['strategie_id']=='STR-002'
    s=run('Contamination'); assert calls==['STR-010'] and s['strategies_proposees'][0]['strategie_id']=='STR-010'
    print('Conseil général et précaution sans génération LLM : OK')
    s=run('Stock de LAIT'); assert calls==['vectoriel','produits','lots'] and 'Quantité restante : 5' in s['reponse'] and not s['strategies_proposees']
    s=run('Ventes de LAIT'); assert 'Quantité vendue : 0' in s['reponse']
    s=run('Combien de marchandises ?'); assert 'produits' not in calls and not s['strategies_proposees']
    s=run('Stock de INCONNU'); assert 'lots' not in calls and not s['strategies_proposees']
    print('Cible exacte, zéro, cible absente ou ambiguë : OK')
    ctx={'type_alerte':'peremption','id_produit':prod,'id_lot':lot}
    s=run('Que faire ?', 'conseil_contextuel',ctx); assert 'risque' in calls and s['analyse_risques']
    stock_ctx={'type_alerte':'stock_faible','id_produit':prod,'id_lot':None}
    s=run('Que faire ?', 'conseil_contextuel',stock_ctx); assert 'risque' not in calls and 'alerte_non_revalidee' not in s['donnees_manquantes']
    product['seuil_minimal']=1; s=run('Que faire ?', 'conseil_contextuel',stock_ctx); assert not s['strategies_proposees'] and 'alerte_non_revalidee' in s['donnees_manquantes']; product['seuil_minimal']=10
    s=run('Mes risques ?', 'diagnostic_intelligent'); assert 'diagnostic' in calls and s['analyse_risques']
    # Lot étranger/incohérent : aucun calcul ciblé.
    row['id_lot']=str(uuid4()); s=run('Que faire ?', 'conseil_contextuel',ctx); assert 'risque' not in calls and not s['strategies_proposees']; row['id_lot']=lot
    # Risque découvert par SQL après la recherche initiale : expansion STR-010.
    row['date_peremption']=(datetime.now(ZoneInfo('Africa/Casablanca')).date()-timedelta(days=1)).isoformat()
    s=run('Stock de LAIT'); assert 'STR-010' in calls and 'llm_generation' not in calls and s['controles_metier']['suspendre_pistes_commerciales']
    print('Alerte revalidée, diagnostic, lot incohérent et vigilance SQL : OK')
    # Une panne SQL ne transforme pas une absence de données en quantité nulle.
    old=w.commerce_factory
    def panne(_): raise RuntimeError('secret_simule')
    w.commerce_factory=panne
    s=run('Stock de LAIT'); assert 'secret_simule' not in str(s) and s['statuts']['donnees_commerce']=='erreur'
    w.commerce_factory=old
    print('Panne SQL simulée, confidentialité et identité : OK')
    print('Moteur :', 'séquentiel de test' if sequentiel else 'LangGraph réel')


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--sequentiel',action='store_true');p.add_argument('--live',action='store_true');p.add_argument('--index',type=Path);a=p.parse_args()
    print('=== STOCKJUSTE : WORKFLOW AGENTIC RAG ==='); verifier(sequentiel=a.sequentiel)
    if a.live:
        if not a.index: p.error('--live nécessite --index')
        if a.sequentiel: p.error('--live utilise LangGraph')
        from dotenv import load_dotenv
        from langchain_groq import ChatGroq
        from ..knowledge_graph.graph_builder import BASE, REVIEW
        load_dotenv(Path(__file__).resolve().parents[4]/'.env',override=False)
        if not os.getenv('GROQ_API_KEY'): raise SystemExit('GROQ_API_KEY manquante.')
        llm=ChatGroq(model=os.getenv('LLM_MODEL','openai/gpt-oss-120b'),temperature=0,timeout=30,max_retries=1)
        knowledge=KnowledgeTools.open(a.index,REVIEW,BASE)
        def no_sql(_): raise RuntimeError('SQL interdit dans ce test fictif')
        w=AgentWorkflow(QuestionAnalyzer(knowledge.reasoner,llm),knowledge,ResponseGenerator(llm),commerce_factory=no_sql)
        engine=w.compile()
        for q in ('Comment fonctionne la rotation FEFO en général ?', 'Un lot pourrait être contaminé. Peut-on le vendre ?', 'Quelle est la capitale du Japon ?'):
            s=w.run(DemandeAgent(mode='conversation_libre',question=q),id_commerce_authentifie=uuid4(),moteur=engine)
            print('\nQuestion fictive :',q,'\nRoute :',s['route'],'| Statuts :',s['statuts'],'\nStratégies :',[x['strategie_id'] for x in s['strategies_proposees']]);print(s['reponse'])
            if s['erreurs']: print('Codes :',s['erreurs'])
    print('Aucun accès PostgreSQL réel, aucune réindexation ni modification des sources.')

if __name__=='__main__': main()

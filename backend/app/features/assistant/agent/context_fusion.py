"""StockJuste — fusion pure des résultats d'outils, avant contrôles et génération.
Contrat MVP: contexte_vectoriel = liste de fiches (V2 ou expansion exacte);
donnees_commerce / analyse_risques = dictionnaires de résultats internes par outil.
Les statuts sont renseignés par le futur exécuteur. Aucun accès SQL/LLM/disque.
Les résultats SQL ne sont pas encore associés à des prérequis par lot.
"""
from __future__ import annotations

import hashlib
import json
from copy import deepcopy
from uuid import uuid4

from .agent_state import AgentState, DemandeAgent, creer_etat

CATALOGUE = {f'STR-{i:03}' for i in range(1, 11)}
SECURITE = {'STR-009', 'STR-010'}
# Version du corpus actuellement approuvée : 9 fragments par fiche.
# À remplacer par le nombre attendu du manifeste si le corpus évolue.
NB_FRAGMENTS_V1 = 9


def verifier_fiche(fiche: dict) -> None:
    sid = fiche['strategy_id']
    if sid not in CATALOGUE or fiche['source_id'] != sid or fiche.get('applicability_verified') is not False:
        raise ValueError('Fiche hors catalogue ou prétention de validation métier.')
    chunks = fiche['chunks']
    if len(chunks) != NB_FRAGMENTS_V1:
        raise ValueError('Fiche incomplète ou version de corpus incompatible.')
    sections, ids, indices, reviews = set(), set(), [], set()
    for c in chunks:
        m = c['metadata']
        if (m.get('strategy_id') != sid or m.get('source_id') != sid
                or c['chunk_id'] != m.get('chunk_id') or c['chunk_id'] in ids
                or m.get('validation_status') != 'valide' or m.get('indexable') is not True
                or m.get('requires_review') is not False
                or m.get('requires_strategy_conditions') is not True
                or not m.get('review_sha256') or m.get('title') != fiche['title']
                or not isinstance(c['text'], str) or not c['text'].strip()
                or hashlib.sha256(c['text'].encode('utf-8')).hexdigest() != m.get('content_sha256')):
            raise ValueError('Fragment non admissible ou incohérent.')
        ids.add(c['chunk_id']); sections.add(m['section']); indices.append(m['chunk_index']); reviews.add(m['review_sha256'])
    if (indices != list(range(1, NB_FRAGMENTS_V1 + 1)) or len(reviews) != 1
            or not {'Conditions et contre-indications', 'Adaptation et limites StockJuste'} <= sections):
        raise ValueError('Ordre, version, conditions ou limites incohérents.')
    if not isinstance(fiche.get('reference_ids'), list) or not all(isinstance(r, str) for r in fiche['reference_ids']):
        raise ValueError('Références invalides.')


def fusionner_contexte(state: AgentState) -> dict:
    """Retourne un patch LangGraph, sans modifier le state ni produire de décision.
    Le contexte est interne au serveur; ne pas l'envoyer tel quel à un LLM externe.
    La fusion ne certifie ni les faits déclarés ni la sécurité ni l'exhaustivité SQL.
    """
    route = state['route']
    if route not in ('metier', 'accueil', 'hors_perimetre', 'clarification'):
        raise ValueError('Routage préalable requis.')
    status = dict(state['statuts'])
    missing = list(state['donnees_manquantes'])
    errors = deepcopy(state['erreurs'])
    if route != 'metier':
        status['fusion'] = 'non_requis'
        return {'contexte_fusionne': None, 'statuts': status, 'references': [],
                'donnees_manquantes': missing, 'erreurs': errors}
    graph = state['contexte_graphe'] or {}
    vigilance = True if graph.get('vigilance') is True else state['vigilance_a_verifier']
    if vigilance is True:
        missing.append('etat_sanitaire_a_verifier')
    documents, origins, graph_candidates, excluded = {}, {}, {}, set(graph.get('candidats_ecartes_par_precaution', []))
    review = None
    for fiche in state['contexte_vectoriel']:
        sid = fiche['strategy_id']
        verifier_fiche(fiche)
        fingerprint = fiche['chunks'][0]['metadata']['review_sha256']
        if review is not None and fingerprint != review:
            raise ValueError('Versions documentaires mélangées.')
        review = fingerprint
        if sid in documents and (documents[sid]['chunks'] != fiche['chunks']
                                 or documents[sid]['reference_ids'] != fiche['reference_ids']):
            raise ValueError('Deux versions différentes de la même fiche.')
        method = 'identifiant_exact' if fiche.get('retrieval_method') == 'identifiant_exact' else 'vectoriel'
        origins.setdefault(sid, set()).add(method)
        # Conserver les scores du V2 lorsqu'une expansion exacte est dupliquée.
        if sid not in documents or method == 'vectoriel':
            documents[sid] = deepcopy(fiche)
    for candidate in graph.get('candidats', []):
        sid = candidate['strategie_id']
        if sid not in CATALOGUE or sid in graph_candidates:
            raise ValueError('Candidat graphe invalide ou dupliqué.')
        graph_candidates[sid] = candidate
        origins.setdefault(sid, set()).add('graphe')
    if vigilance is True:
        excluded.update(set(origins) - SECURITE)
    # Le classement vectoriel reste dans son ordre initial; pas de score KG inventé.
    ids = list(dict.fromkeys([*documents, *graph_candidates]))
    if vigilance is True:
        ids = ['STR-010', *[sid for sid in ids if sid != 'STR-010']]
    strategies, references, unverified = [], [], {}
    for sid in ids:
        if sid in excluded:
            continue
        fiche = documents.get(sid)
        if fiche is None:
            missing.append('fiche_complete_manquante:' + sid)
            continue  # Un nœud KG seul n'est pas une fiche complète.
        c = graph_candidates.get(sid)
        detail = deepcopy(c['detail']) if c else None
        if detail is not None:
            if detail['strategie']['id'] != sid or detail.get('applicabilite_verifiee') is not False or detail.get('autorisation_vente_ou_don') is not False:
                raise ValueError('Contexte graphe incohérent.')
            for item in detail['donnees_necessaires']:
                n = item['noeud']
                row = unverified.setdefault(n['id'], {'id': n['id'], 'nom': n['label'], 'disponibilite_theorique': n['availability'], 'valeur_verifiee': False, 'strategies': []})
                if sid not in row['strategies']:
                    row['strategies'].append(sid)
        refs = [{'source_id': rid, 'statut': 'citee_non_verifiee'} for rid in fiche['reference_ids']]
        strategies.append({'strategie_id': sid, 'titre': fiche['title'], 'origines': sorted(origins[sid]),
                           'fiche': fiche, 'detail_graphe': detail,
                           'chemins': deepcopy(c['chemins']) if c else [],
                           'associees_conditionnelles': deepcopy(c['associees_conditionnelles']) if c else [],
                           'references_externes': refs, 'applicabilite_verifiee': False})
        references.append({'source_id': sid, 'titre': fiche['title'], 'statut': 'fiche_interne_approuvee_mvp',
                           'chunk_ids': [x['chunk_id'] for x in fiche['chunks']], 'references_externes': refs})
    # Les résultats absents, vides ou à zéro ont des significations différentes.
    # Aucune récursion/heuristique ne transforme un champ SQL en preuve sanitaire.
    facts = {}
    for key in ('donnees_commerce', 'analyse_risques'):
        phase = 'risques' if key == 'analyse_risques' else key
        value = state[key]
        if value is not None and not isinstance(value, dict):
            raise ValueError('Résultat interne attendu sous forme de dictionnaire.')
        if status[phase] in ('ok', 'degrade') and value is not None:
            facts[key] = {'statut': status[phase], 'resultats': deepcopy(value)}
        else:
            facts[key] = {'statut': status[phase], 'resultats': None}
            if status[phase] != 'non_requis':
                missing.append(key + '_non_disponible')
    if status['vectoriel'] not in ('ok', 'non_requis') or not strategies:
        missing.append('contexte_documentaire_a_completer')
    missing = list(dict.fromkeys(missing))
    context = {'strategies_candidates': strategies, 'situations_non_confirmees': deepcopy(graph.get('situations', [])),
               'mentions_llm_non_verifiees': deepcopy((state['analyse_question'] or {}).get('mentions_llm', [])),
               'donnees_a_verifier': list(unverified.values()), 'faits_et_estimations': facts,
               'candidats_ecartes_par_precaution': sorted(excluded), 'vigilance_a_verifier': vigilance,
               'donnees_manquantes': missing, 'applicabilite_verifiee': False,
               'autorisation_vente_ou_don': False, 'securite_certifiee': False}
    status['fusion'] = 'degrade' if missing or any(status[k] in ('erreur','degrade','en_attente') for k in ('vectoriel','donnees_commerce','risques')) else 'ok'
    json.dumps(context, ensure_ascii=False, allow_nan=False)
    return {'contexte_fusionne': context, 'references': references, 'donnees_manquantes': missing,
            'vigilance_a_verifier': vigilance, 'statuts': status, 'erreurs': errors}


def fiche_test(sid, exact=False):
    sections = ['Identification','Situation d\'application','Données nécessaires','Conditions et contre-indications','Plan d’action','Suivi et évaluation','Stratégies associées','Sources de référence','Adaptation et limites StockJuste']
    chunks = []
    for i, section in enumerate(sections, 1):
        text = f'Exemple fictif {sid} {section}'
        cid = f'{sid}:test{i}'
        chunks.append({'chunk_id': cid, 'text': text, 'metadata': {'chunk_id': cid, 'source_id': sid, 'strategy_id': sid,
            'title': sid, 'section': section, 'chunk_index': i, 'validation_status': 'valide', 'indexable': True,
            'requires_review': False, 'requires_strategy_conditions': True, 'review_sha256': 'simulation',
            'content_sha256': hashlib.sha256(text.encode()).hexdigest()}})
    return {'strategy_id': sid, 'source_id': sid, 'title': sid, 'reference_ids': ['REFED-001'], 'chunks': chunks,
            'applicability_verified': False, **({'retrieval_method': 'identifiant_exact'} if exact else {'ranking_score': .8})}


def verifier():
    def state():
        s = creer_etat(DemandeAgent(mode='conversation_libre', question='Exemple fictif'), id_commerce_authentifie=uuid4())
        s.update(route='metier', vigilance_a_verifier=False)
        s['statuts'].update(vectoriel='ok', donnees_commerce='non_requis', risques='non_requis')
        return s
    s = state(); s['contexte_vectoriel'] = [fiche_test('STR-002'), fiche_test('STR-002', True)]
    s['contexte_graphe'] = {'candidats': [{'strategie_id':'STR-002', 'detail': {'strategie': {'id':'STR-002'},
        'applicabilite_verifiee':False, 'autorisation_vente_ou_don':False, 'donnees_necessaires': [{'noeud': {'id':'DATA:lots','label':'lots','availability':'sql_partiel_a_verifier'}}]}, 'chemins': [['SIT:plusieurs_lots_dates','ORIENTE_VERS','STR-002']], 'associees_conditionnelles': []}]}
    before = deepcopy(s); patch = fusionner_contexte(s); c = patch['contexte_fusionne']; st = c['strategies_candidates']
    assert s == before and len(st) == 1 and len(st[0]['fiche']['chunks']) == 9
    assert set(st[0]['origines']) == {'graphe','vectoriel','identifiant_exact'} and st[0]['fiche']['ranking_score'] == .8
    assert c['donnees_a_verifier'][0]['valeur_verifiee'] is False and patch['references'][0]['references_externes'][0]['statut'] == 'citee_non_verifiee'
    print('Fusion KG/vectoriel/expansion exacte, provenance et immutabilité : OK')
    s['contexte_vectoriel'] = []; p = fusionner_contexte(s)
    assert not p['contexte_fusionne']['strategies_candidates'] and 'fiche_complete_manquante:STR-002' in p['donnees_manquantes']
    print('Fiche KG sans contenu approuvé : signalée, non proposée')
    s = state(); s['contexte_vectoriel'] = [fiche_test('STR-001'), fiche_test('STR-010', True)]
    s['vigilance_a_verifier'] = True; c = fusionner_contexte(s)['contexte_fusionne']
    assert [i['strategie_id'] for i in c['strategies_candidates']] == ['STR-010'] and c['candidats_ecartes_par_precaution'] == ['STR-001'] and not c['autorisation_vente_ou_don']
    print('Vigilance : filtrage prudent, aucune autorisation : OK')
    s = state(); s['contexte_vectoriel'] = [fiche_test('STR-002')]
    s['statuts'].update(donnees_commerce='ok', risques='erreur'); s['donnees_commerce'] = {'rechercher_lots': [], 'quantite': 0}; s['analyse_risques'] = None
    p = fusionner_contexte(s); f = p['contexte_fusionne']['faits_et_estimations']
    assert f['donnees_commerce']['resultats']['quantite'] == 0 and f['donnees_commerce']['resultats']['rechercher_lots'] == [] and f['analyse_risques']['resultats'] is None and p['statuts']['fusion'] == 'degrade'
    print('Zéro, résultat vide et données indisponibles distingués : OK')
    for kind in ('incomplet', 'non_approuve', 'texte_modifie', 'versions_melangees'):
        s = state(); a = fiche_test('STR-002'); s['contexte_vectoriel'] = [a]
        if kind == 'incomplet': a['chunks'].pop()
        elif kind == 'non_approuve': a['chunks'][0]['metadata']['indexable'] = False
        elif kind == 'texte_modifie': a['chunks'][0]['text'] += ' modifié'
        else:
            b = fiche_test('STR-003'); s['contexte_vectoriel'].append(b)
            for ch in b['chunks']: ch['metadata']['review_sha256'] = 'autre'
        try: fusionner_contexte(s)
        except ValueError: pass
        else: raise AssertionError('Entrée invalide acceptée : ' + kind)
    print('Fragments incomplets, non approuvés, altérés, versions mélangées bloqués : 4/4')
    s = state(); s['route'] = 'hors_perimetre'; s['contexte_vectoriel'] = [fiche_test('STR-002')]
    p = fusionner_contexte(s); assert p['contexte_fusionne'] is None and not p['references']
    print('Hors périmètre : aucun contexte exposé')
    print('Aucun appel LLM, aucune lecture SQL ni réindexation.')


if __name__ == '__main__':
    print('=== STOCKJUSTE : FUSION DU CONTEXTE ===')
    verifier()

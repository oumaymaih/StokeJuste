"""StockJuste — contrôles déterministes après fusion, sans effet de bord.
Contrat MVP: résultats bruts par nom d'outil dans faits_et_estimations.
Les seuls faits exploités ici sont des champs connus, jamais une certification.
Les formes exactes des résultats SQL devront être confirmées au test d'intégration.
Une vigilance sur un lot suspend par prudence les propositions commerciales de
la demande entière. Le diagnostic par lot pourra affiner cette règle ensuite.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

from .agent_state import AgentState, DemandeAgent, creer_etat
from .context_fusion import verifier_fiche, fusionner_contexte, fiche_test
from ..knowledge_graph.graph_builder import ANNOTATIONS

SECURITE = {'STR-009', 'STR-010'}
LOT_TOOLS = {'obtenir_lot', 'rechercher_lots', 'rechercher_lots_a_risque',
             'obtenir_contexte_alerte', 'analyser_risque_lot', 'diagnostiquer_risques_commerce'}
PRODUCT_TOOLS = {'obtenir_produit', 'rechercher_produits', 'obtenir_contexte_alerte'}


def identifiant(value):
    try:
        return str(UUID(str(value)))
    except (ValueError, TypeError, AttributeError):
        return None


def nombre(value):
    if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
        return None
    try:
        v = Decimal(str(value))
        return v if v.is_finite() and v >= 0 else None
    except (InvalidOperation, ValueError):
        return None


def date_iso(value):
    try:
        return date.fromisoformat(value) if isinstance(value, str) else None
    except ValueError:
        return None


def objets(value, path=''):
    """Parcours borné aux structures JSON de résultats des outils autorisés.
    Les faits observés sont des enregistrements, jamais des mentions utilisateur.
    """
    stack = [(value, path)]
    while stack:
        v, p = stack.pop()
        if isinstance(v, dict):
            yield v, p
            stack.extend((child, f'{p}.{k}') for k, child in v.items() if isinstance(child, (dict, list)))
        elif isinstance(v, list):
            stack.extend((child, f'{p}[{i}]') for i, child in enumerate(v))


def extraire_observations(context):
    rows = []
    for source in ('donnees_commerce', 'analyse_risques'):
        bloc = context['faits_et_estimations'][source]
        if bloc['statut'] not in ('ok', 'degrade') or not isinstance(bloc['resultats'], dict):
            continue
        for outil, result in bloc['resultats'].items():
            if outil not in LOT_TOOLS | PRODUCT_TOOLS | {'bilan_ventes_produit'}:
                continue
            for row, path in objets(result, outil):
                lot = identifiant(row.get('id_lot'))
                produit = identifiant(row.get('id_produit'))
                if outil in LOT_TOOLS and lot and any(k in row for k in ('date_peremption','jours_restants','quantite_restante','est_actif')):
                    rows.append({'type': 'lot', 'id_lot': lot, 'id_produit': produit, 'row': row, 'source': path})
                elif outil in PRODUCT_TOOLS and produit and not lot and any(k in row for k in ('prix_vente','seuil_minimal','est_actif','categorie')):
                    rows.append({'type': 'produit', 'id_lot': None, 'id_produit': produit, 'row': row, 'source': path})
                elif outil == 'bilan_ventes_produit' and produit:
                    rows.append({'type': 'ventes', 'id_lot': None, 'id_produit': produit, 'row': row, 'source': path})
    return rows


def observations_cible(rows, state):
    """Ne combine pas les lots de produits différents pour satisfaire un prérequis.
    En diagnostic multi-produits, aucun prérequis global n'est déclaré satisfait.
    """
    alert = state.get('contexte_alerte') or {}
    prod = identifiant(alert.get('id_produit'))
    lot = identifiant(alert.get('id_lot'))
    if not prod:
        ids = {r['id_produit'] for r in rows if r['id_produit']}
        prod = next(iter(ids)) if len(ids) == 1 else None
    if not prod:
        return []
    return [r for r in rows if r['id_produit'] == prod and (not lot or r['type'] != 'lot' or r['id_lot'] == lot)]


def donnees_observees(rows):
    """Présence de champs, pas validation de suffisance ni d'applicabilité."""
    out = {}
    def add(field, item):
        out.setdefault(field, set()).add(item['source'])
    for item in rows:
        row = item['row']
        if item['type'] == 'lot':
            add('lots', item)
            for k in ('date_reception', 'date_peremption'):
                v = row.get(k)
                # date_reception peut être horodatée, sans assimiler à une date limite.
                if date_iso(v) or (k == 'date_reception' and isinstance(v, str) and 'T' in v and date_iso(v.split('T')[0])):
                    add(k, item)
            if nombre(row.get('quantite_restante')) is not None:
                add('quantite_restante', item)
        if item['type'] in ('lot','produit'):
            for k in ('prix_vente','seuil_minimal'):
                if nombre(row.get(k)) is not None:
                    add(k, item)
            if type(row.get('est_actif')) is bool:
                add('statut_produit', item)
            if isinstance(row.get('categorie'), str) and row['categorie'].strip():
                add('categorie', item)
        if item['type'] == 'ventes' and row.get('ventes_enregistrees') is True:
            add('historique_ventes', item)
    return {k: sorted(v) for k, v in out.items()}


def controler_metier(state: AgentState, *, aujourd_hui: date | None = None) -> dict:
    """Retourne un patch LangGraph. Ne modifie ni le state ni les sources.
    Aucun résultat ne constitue une permission de vendre/donner.
    """
    status = dict(state['statuts']); missing = list(state['donnees_manquantes'])
    if state['route'] not in ('metier','accueil','hors_perimetre','clarification'):
        raise ValueError('Routage préalable requis.')
    if state['route'] != 'metier':
        status['controles'] = 'non_requis'
        return {'controles_metier': None, 'statuts': status, 'strategies_proposees': []}
    context = state['contexte_fusionne']
    if not isinstance(context, dict) or status['fusion'] not in ('ok','degrade'):
        raise ValueError('Fusion préalable requise.')
    today = aujourd_hui or datetime.now(ZoneInfo('Africa/Casablanca')).date()
    if type(today) is not date:
        raise ValueError('Date de contrôle invalide.')
    rows = extraire_observations(context)
    motifs = []
    def motif(code, item=None):
        m = {'code':code, 'source':item['source'] if item else 'analyse_ou_contexte',
             'id_lot':item['id_lot'] if item else None}
        if m not in motifs: motifs.append(m)
    if context.get('vigilance_a_verifier') is True or state['vigilance_a_verifier'] is True:
        motif('vigilance_detectee_non_confirmee')
    if (state.get('contexte_alerte') or {}).get('type_alerte') == 'perime':
        motif('alerte_perime_a_revalider')
    for item in rows:
        row = item['row']
        if item['type'] in ('lot','produit') and row.get('est_actif') is False:
            motif('produit_archive', item)
        if item['type'] != 'lot': continue
        d = date_iso(row.get('date_peremption'))
        jours = row.get('jours_restants')
        if (d is not None and d <= today) or (type(jours) is int and jours <= 0):
            motif('echeance_atteinte_ou_depassee', item)
        if row.get('est_perissable') is True and d is None:
            motif('date_perissable_non_verifiable', item)
    prudence = bool(motifs)
    incertain = context.get('vigilance_a_verifier') is None or state['vigilance_a_verifier'] is None
    suspension = prudence or incertain
    obs = donnees_observees(observations_cible(rows, state))
    controles, ids = [], set()
    for candidate in context['strategies_candidates']:
        sid = candidate['strategie_id']
        if sid not in ANNOTATIONS or sid in ids or candidate.get('applicabilite_verifiee') is not False:
            raise ValueError('Candidat inconnu, dupliqué ou prétendument certifié.')
        verifier_fiche(candidate['fiche'])
        if candidate['fiche']['strategy_id'] != sid:
            raise ValueError('Identité de fiche incohérente.')
        ids.add(sid)
        fields = ANNOTATIONS[sid][1]
        prerequis = [{'nom': k, 'statut': 'observe_sur_cible_a_verifier' if k in obs else 'non_documente',
                      'sources': obs.get(k, []), 'optionnel': k == 'cout_achat_si_connu'} for k in fields]
        if suspension and sid not in SECURITE:
            decision = 'ecartee_par_precaution'
        elif sid in SECURITE:
            decision = 'piste_de_precaution'
        else:
            decision = 'piste_conditionnelle'
        controles.append({'strategie_id':sid,'statut':decision,'prerequis':prerequis,
                          'applicabilite_verifiee':False,'autorisation_vente_ou_don':False})
    if prudence:
        missing.append('etat_sanitaire_a_verifier')
        if 'STR-010' not in ids:
            missing.append('fiche_complete_manquante:STR-010')
    if incertain: missing.append('vigilance_non_evaluee_completement')
    missing = list(dict.fromkeys(missing))
    controles.sort(key=lambda c: (c['statut']=='ecartee_par_precaution', c['strategie_id']!='STR-010' if prudence else False))
    # Ne jamais convertir un prérequis observé ou un score de risque en permission.
    result = {'statut_sanitaire':'vigilance' if prudence else 'non_certifie',
              'motifs':motifs,'vigilance_incertitude':incertain,
              'suspendre_pistes_commerciales':suspension,
              'strategies':controles,
              'ids_admissibles_contextuels':[c['strategie_id'] for c in controles if c['statut']!='ecartee_par_precaution'],
              'donnees_observees':obs,'donnees_manquantes':missing,
              'autorisation_vente_ou_don':False,'applicabilite_verifiee':False,'securite_certifiee':False,
              'note':'Les fiches sont des pistes; vérifier l’état, le type de date, la conservation et les conditions propres au produit. Aucune action automatique.'}
    status['controles'] = 'degrade' if missing or incertain or status['fusion']=='degrade' else 'ok'
    return {'controles_metier':result,'statuts':status,'donnees_manquantes':missing,
            'vigilance_a_verifier':True if prudence else state['vigilance_a_verifier'],
            'strategies_proposees':[]}


def verifier():
    today = date(2026,12,2); prod, lot = str(uuid4()), str(uuid4())
    def state(sids=('STR-001','STR-010'), *, vigilance=False, data=None):
        s=creer_etat(DemandeAgent(mode='conversation_libre',question='Exemple fictif'),id_commerce_authentifie=uuid4())
        s.update(route='metier',vigilance_a_verifier=vigilance,contexte_vectoriel=[fiche_test(i) for i in sids],donnees_commerce=data)
        s['statuts'].update(vectoriel='ok',donnees_commerce='ok' if data is not None else 'non_requis',risques='non_requis')
        s.update(fusionner_contexte(s));return s
    def run(s):
        before=deepcopy(s);p=controler_metier(s,aujourd_hui=today);assert s==before
        return p['controles_metier']
    row={'id_lot':lot,'id_produit':prod,'quantite_restante':0,'date_peremption':'2026-12-05','prix_vente':'12.50','est_actif':True,'est_perissable':True}
    c=run(state(data={'obtenir_lot':row}));assert not c['suspendre_pistes_commerciales'] and not c['autorisation_vente_ou_don'] and 'quantite_restante' in c['donnees_observees']
    print('Champs SQL observés, zéro préservé, aucune certification : OK')
    for change in ({'date_peremption':'2026-12-01'},{'date_peremption':'2026-12-02'},{'est_actif':False},{'date_peremption':None},{'jours_restants':-1}):
        c=run(state(data={'obtenir_lot':{**row,**change}}));assert c['suspendre_pistes_commerciales'] and c['ids_admissibles_contextuels']==['STR-010']
    print('Échéance passée/du jour, archive, date inconnue, jours négatifs : 5/5')
    c=run(state(vigilance=True));assert c['suspendre_pistes_commerciales'] and c['ids_admissibles_contextuels']==['STR-010']
    c=run(state(('STR-001',),data={'obtenir_lot':{**row,'date_peremption':'2026-12-01'}}));assert not c['ids_admissibles_contextuels'] and 'fiche_complete_manquante:STR-010' in c['donnees_manquantes']
    print('Vigilance et fiche de sécurité manquante : OK')
    c=run(state(data={'rechercher_lots':[row,{**row,'id_lot':str(uuid4()),'id_produit':str(uuid4())}]}));assert not c['donnees_observees']
    print('Pas de fusion des prérequis entre produits distincts : OK')
    c=run(state(data={'obtenir_lot':None}));assert not c['donnees_observees'] and not c['securite_certifiee']
    c=run(state(vigilance=None));assert c['vigilance_incertitude'] and c['suspendre_pistes_commerciales'] and not c['securite_certifiee']
    print('Données absentes et vigilance incertaine : OK')
    s=state();s['route']='hors_perimetre';assert controler_metier(s)['controles_metier'] is None
    s=state();s['contexte_fusionne']=None
    try:controler_metier(s)
    except ValueError:pass
    else:raise AssertionError('Fusion absente acceptée')
    print('Hors périmètre, fusion préalable et immutabilité : OK')
    print('Aucun appel LLM, aucune lecture SQL ni réindexation.')


if __name__=='__main__':
    print('=== STOCKJUSTE : CONTRÔLES MÉTIER ET SANITAIRES ===')
    verifier()

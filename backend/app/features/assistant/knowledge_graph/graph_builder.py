"""StockJuste – graphe métier V1, construit en mémoire, sans LLM ni écriture.
Les relations normalisées sont des annotations métier proposées pour le MVP.
Elles sélectionnent des pistes, jamais une autorisation de vente ou de don.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

import networkx as nx

BASE = Path(__file__).resolve().parents[1] / 'knowledge_base'
REVIEW = Path('reports_local/validation_sources.json')
# Les annotations sont liées aux versions exactes des fiches relues.
ANNOTATIONS = {
    'STR-001': (['surstock', 'ventes_lentes', 'echeance_proche'], ['prix_vente', 'quantite_restante', 'date_peremption', 'historique_ventes', 'cout_achat_si_connu']),
    'STR-002': (['plusieurs_lots_dates'], ['lots', 'date_peremption', 'date_reception', 'quantite_restante', 'statut_produit']),
    'STR-003': (['faible_visibilite', 'surstock'], ['lots', 'quantite_restante', 'date_peremption', 'historique_ventes', 'emplacement']),
    'STR-004': (['produits_complementaires'], ['lots', 'quantite_restante', 'date_peremption', 'prix_vente', 'complementarite']),
    'STR-005': (['petits_surplus_varies'], ['lots', 'quantite_restante', 'date_peremption', 'prix_vente', 'conditions_conservation']),
    'STR-006': (['surplus_difficile_a_vendre'], ['lots', 'quantite_restante', 'date_peremption', 'conditions_conservation', 'partenaire_don', 'heure_collecte']),
    'STR-007': (['surstock', 'erreur_livraison', 'reprise_fournisseur'], ['lots', 'quantite_restante', 'date_reception', 'date_peremption', 'accord_fournisseur', 'contrat_facture']),
    'STR-008': (['surstock_recurrent', 'ventes_lentes', 'commandes_inadaptees'], ['stock_utilisable', 'seuil_minimal', 'historique_ventes', 'date_peremption', 'delai_livraison', 'commandes_prevues']),
    'STR-009': (['anomalie_conservation', 'produit_sensible', 'emballage_abime'], ['categorie', 'lots', 'date_peremption', 'conditions_conservation', 'temperature_mesuree', 'historique_conservation']),
    'STR-010': (['echeance_depassee', 'rappel', 'emballage_abime', 'rupture_froid', 'suspicion_danger'], ['lots', 'quantite_restante', 'date_peremption', 'statut_produit', 'motif_retrait', 'etat_sanitaire']),
}
DB_FIELDS = {'prix_vente', 'quantite_restante', 'date_peremption', 'historique_ventes',
             'lots', 'date_reception', 'statut_produit', 'seuil_minimal', 'categorie'}
SAFETY = {'echeance_depassee', 'rappel', 'emballage_abime', 'rupture_froid', 'suspicion_danger'}
REQUIRED_SECTIONS = {'Identification', "Situation d'application", 'Données nécessaires',
                     'Conditions et contre-indications', "Plan d'action", 'Suivi et évaluation',
                     'Stratégies associées', 'Sources de référence', 'Adaptation et limites StockJuste'}

def sha(data):
    return hashlib.sha256(data).hexdigest()


def json_sha(value):
    return sha(json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8'))


def read_json(path):
    return Path(path).read_text(encoding='utf-8-sig')


def sections(text):
    parts = re.split(r'^## ([^\n]+)\s*$', text, flags=re.M)
    out = {parts[i].strip(): parts[i+1].strip() for i in range(1, len(parts), 2)}
    if set(out) != REQUIRED_SECTIONS or len(parts) != 19 or not all(out.values()):
        raise ValueError('Structure de fiche inattendue.')
    return out


def build_graph(base=BASE, review_path=REVIEW):
    base = Path(base).resolve()
    review = json.loads(read_json(review_path))
    if review.get('schema_version') != 1 or review.get('scope') != 'stockjuste_local_mvp':
        raise ValueError('Registre de revue incompatible.')
    rows = review['sources']
    reviewed = {r['source_id']: r for r in rows}
    sources = json.loads(read_json(base / 'sources.json'))['sources']
    registry = {s['source_id']: s for s in sources}
    if len(reviewed) != len(rows) or len(registry) != len(sources) or reviewed.keys() != registry.keys():
        raise ValueError('Registre incohérent.')
    g = nx.DiGraph(review_sha256=json_sha(review), scope='stockjuste_local_mvp', version='1',
                   annotations='proposition_metier_a_valider', applicability_verified=False)
    # Ne pas activer une fiche partielle ou une annotation issue d'une version différente.
    for sid in ANNOTATIONS:
        row = reviewed[sid]
        source = registry[sid]
        if (row['decision'] != 'valide' or set(row['checks']) != {'contenu_et_extraction', 'provenance_et_references', 'droits_reutilisation'}
                or not all(x is True for x in row['checks'].values()) or row['excluded_chunk_ids'] or row['deferred_documents']
                or not row['reviewed_by'].strip() or not row['review_note'].strip()):
            raise ValueError(f'{sid}: fiche non approuvée ou partielle.')
        path = (base / source['path']).resolve()
        if not path.is_relative_to(base) or row['path'] != source['path'] or row['registry_sha256'] != json_sha(source):
            raise ValueError(f'{sid}: métadonnées modifiées.')
        raw = path.read_bytes()
        if sha(raw) != row['source_sha256'] or sha(raw) != ANNOTATION_SHA[sid]:
            raise ValueError(f'{sid}: version différente; revoir les annotations.')
        sec = sections(raw.decode('utf-8-sig'))
        g.add_node(sid, type='strategie', label=source['title'], source_sha256=sha(raw),
                   situation=sec["Situation d'application"], conditions=sec['Conditions et contre-indications'],
                   limites=sec['Adaptation et limites StockJuste'], suivi=sec['Suivi et évaluation'],
                   applicability_verified=False)
    for sid, (situations, fields) in ANNOTATIONS.items():
        source = registry[sid]
        sec = sections((base / source['path']).read_text(encoding='utf-8-sig'))
        category = re.search(r'^- Catégorie : (.+)$', sec['Identification'], re.M).group(1).strip()
        cat = 'CAT:' + category
        g.add_node(cat, type='categorie', label=category)
        g.add_edge(sid, cat, relation='APPARTIENT_A', evidence='Identification')
        for situation in situations:
            node = 'SIT:' + situation
            g.add_node(node, type='situation', label=situation, vigilance=situation in SAFETY)
            g.add_edge(node, sid, relation='ORIENTE_VERS', source_id=sid,
                       evidence="Situation d'application", status='annotation_mvp')
        for field in fields:
            node = 'DATA:' + field
            g.add_node(node, type='donnee', label=field,
                       availability='sql_partiel_a_verifier' if field in DB_FIELDS else 'confirmation_ou_calcul')
            g.add_edge(sid, node, relation='NECESSITE', evidence='Données nécessaires', status='annotation_mvp')
        node = 'COND:' + sid
        g.add_node(node, type='contrainte', label='Conditions de '+sid, text=sec['Conditions et contre-indications'])
        g.add_edge(sid, node, relation='SOUMISE_A', evidence='Conditions et contre-indications')
        node = 'KPI:' + sid
        g.add_node(node, type='indicateur', label='Suivi de '+sid, text=sec['Suivi et évaluation'])
        g.add_edge(sid, node, relation='EVALUEE_PAR', evidence='Suivi et évaluation')
        for target in re.findall(r'STR-\d{3}', sec['Stratégies associées']):
            if target not in ANNOTATIONS or target == sid:
                raise ValueError(f'{sid}: association invalide.')
            g.add_edge(sid, target, relation='ASSOCIEE_A', evidence='Stratégies associées',
                       automatic=False, condition=('uniquement selon procédure autorisée' if (sid,target)==('STR-010','STR-007') else 'vérifier les conditions des deux fiches'))
        for rid in source['reference_ids']:
            ref = 'REF:' + rid
            g.add_node(ref, type='reference', label=registry[rid]['title'], decision=reviewed[rid]['decision'],
                       evidence_verified=False)
            g.add_edge(sid, ref, relation='CITE', evidence='Sources de référence', verified=False)
    # Les situations de vigilance ne conduisent jamais à une autorisation de vente.
    if not all(g.has_edge('SIT:'+s, 'STR-010') for s in SAFETY):
        raise ValueError('Orientation de vigilance manquante.')
    return g


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=BASE)
    parser.add_argument('--review', type=Path, default=REVIEW)
    args = parser.parse_args()
    try:
        graph = build_graph(args.base, args.review)
        print('=== KNOWLEDGE GRAPH STOCKJUSTE V1 ===')
        print('Noeuds :', graph.number_of_nodes())
        print('Relations :', graph.number_of_edges())
        print('Types de noeuds :', dict(sorted(Counter(d['type'] for _,d in graph.nodes(data=True)).items())))
        print('Types de relations :', dict(sorted(Counter(d['relation'] for _,_,d in graph.edges(data=True)).items())))
        for key in ('plusieurs_lots_dates', 'surstock_recurrent', 'rupture_froid'):
            print(key, '->', ', '.join(sorted(graph.successors('SIT:'+key))))
        print('Fiches approuvees et empreintes : OK')
        print('Annotations métier : propositions à valider; références externes non certifiées.')
        print('Graphe en mémoire; aucune écriture, aucune décision sanitaire automatique.')
        return 0
    except (ValueError, KeyError, TypeError, OSError, AttributeError) as exc:
        print('ERREUR :', exc)
        return 1


ANNOTATION_SHA = {'STR-001': '219b5359bbedbd8b4882209ca222d368d76afbebbf7d318f9358f84d078d2866',
 'STR-002': '5176876927d8fe73c92c50f49b5fb4fdf8aee31ca1565f97185308604d237ade',
 'STR-003': '995bf8946a38ea1b9cd671d9352f9d825f8d4facb66d037ab45461daf436a583',
 'STR-004': 'd01a2cbf5b977cedb61741cde642ee7ceb5f33f46131808532e033d35314d3e5',
 'STR-005': '5913f21d24268421cfe517500caf6b28b7e46d86c913df63680b5f07229a8ebc',
 'STR-006': '46f4081f1e8e2e836efd0c4b8b09d672149e7cbe23b9d667994b5e8b97e101b3',
 'STR-007': '33705790df35e5a9812050931d88407c3ee53ae499cd9ef5ef29e26c7837c8c5',
 'STR-008': 'ebadea662da1fccdef9af34b85e958663e6312ae5d01081ca4e9fd7e92f08596',
 'STR-009': '58540c4733dcdb7794f97d5623e561f78e383970f89bba2cb03da97f5ff832cc',
 'STR-010': '9c3d3b57a5d7225bc83a424630b4f4b4cb7108303ad6b85190aab8d6f876406e'}

if __name__ == '__main__':
    raise SystemExit(main())

"""StockJuste — reconnaissance indicative des situations et parcours du graphe.
Aucun LLM, aucune décision sanitaire, aucune écriture. Règles lexicales FR pour le MVP.
Les mentions détectées ne sont pas des faits confirmés (négation, hypothèse, citation).
"""
from __future__ import annotations

import argparse
import json
import re
import unicodedata
from pathlib import Path

from .graph_builder import BASE, REVIEW, build_graph
from .graph_tools import GraphTools


# Expressions métier proposées, indépendantes des scores E5.
# Une expression reconnue est une piste à vérifier, non une preuve.
PATTERNS = {
    'surstock': (r'\bsurstocks?\b', r'\bstock (?:trop important|excedentaire|excessif)\b', r'\btrop de (?:stock|produits|marchandises|cartons)\b'),
    'ventes_lentes': (r'\bventes? (?:lentes?|faibles?|insuffisantes?)\b', r'\b(?:se vendent|se vend) (?:mal|lentement|peu)\b', r'\b(?:peu de ventes|vitesse de vente insuffisante)\b'),
    'echeance_proche': (r'\b(?:date limite|echeance|peremption|dlc|ddm) (?:est )?(?:proche|imminente)\b', r'\bexpir(?:e|ent) (?:bientot|demain|dans \d+ jours?)\b', r'\bproches? de (?:la|leur|sa) (?:date limite|peremption|echeance)\b'),
    'plusieurs_lots_dates': (r'\bfefo\b', r'\b(?:plusieurs|deux|trois) (?:lots|arrivages|cartons)\b.{0,130}\b(?:dates? (?:limites? |de peremption )?differentes?|expire(?:nt)? avant|echeances? differentes?)\b', r'\b(?:ordonner|classer|trier) (?:mes |les )?lots\b.{0,70}\bdates?\b'),
    'faible_visibilite': (r'\b(?:peu visibles?|faible visibilite|mise en avant|fond du magasin)\b', r'\b(?:clients|acheteurs) ne (?:voient|remarquent) pas\b'),
    'produits_complementaires': (r'\b(?:produits?|articles?) complementaires?\b', r'\b(?:offres? groupees?|prix commun|tarif unique)\b'),
    'petits_surplus_varies': (r'\b(?:paniers? anti gaspillage|petits surplus varies|assortiment de surplus)\b', r'\b(?:petites quantites|quelques unites)\b.{0,80}\b(?:produits? differents?|produits? varies?)\b'),
    'surplus_difficile_a_vendre': (r'\b(?:don alimentaire|donner (?:mes |les |des )?(?:produits|denrees|surplus)|association (?:peut|pourrait) (?:les )?recuperer)\b', r'\b(?:invendus|surplus)\b.{0,80}\b(?:association|don gratuit|don alimentaire)\b'),
    'erreur_livraison': (r'\b(?:erreur de livraison|mauvaise livraison|livraison incorrecte)\b', r'\b(?:recu|livre) (?:par erreur|le mauvais produit)\b'),
    'reprise_fournisseur': (r'\b(?:retour fournisseur|reprise fournisseur|retour au fournisseur)\b', r'\b(?:fournisseur|grossiste)\b.{0,100}\b(?:reprendre|reprise|avoir|recuperer)\b'),
    'surstock_recurrent': (r'\b(?:surstocks? recurrents?|surstocks? repetes?|excedents? recurrents?)\b', r'\b(?:chaque semaine|tous les mois|regulierement)\b.{0,120}\b(?:trop de stock|surstock|plus de produits que)\b'),
    'commandes_inadaptees': (r'\b(?:commandes? inadaptees?|reapprovisionnement|combien commander|quantite a commander|commandes? excessives?)\b',),
    'anomalie_conservation': (r'\b(?:anomalie de conservation|temperature (?:est )?inconnue|temperature anormale|probleme de conservation)\b', r'\b(?:refrigerateur|frigo)\b.{0,60}\b(?:mal fonctionner|fonctionne mal|en panne|trop chaud)\b'),
    'produit_sensible': (r'\b(?:produits? sensibles? (?:au froid|a la chaleur|aux temperatures?)|produits? refrigeres?|denrees? fragiles?)\b',),
    'emballage_abime': (r'\b(?:emballages?|conditionnements?) (?:est |sont )?(?:abimes?|endommages?|compromis|perces?|dechires?)\b',),
    'echeance_depassee': (r'\b(?:dlc|ddm|date limite(?: de consommation)?|date de peremption|echeance) (?:est |sont )?depassee?s?\b', r'\b(?:produits?|lots?|yaourts?) (?:sont |est )?(?:perimes?|expires?)\b', r'\bexpir(?:e|es|ee|ees) depuis\b'),
    'rappel': (r'\b(?:rappel (?:de produit|de lot|sanitaire)|produits? rappeles?|lots? rappeles?|fait l objet d un rappel)\b',),
    'rupture_froid': (r'\b(?:rupture (?:de la chaine|du froid|de chaine) (?:du froid)?|rupture de la chaine du froid|chaine du froid rompue)\b', r'\b(?:panne (?:du |de )?(?:frigo|refrigerateur)|(?:frigo|refrigerateur) en panne)\b',
        r'\b(?:rest(?:e|ee|es|ees)|laiss(?:e|ee|es|ees)|maintenu(?:e|s|es)?) (?:hors (?:du froid|de la chaine du froid|refrigeration)|sans refrigeration)\b',
        r'\b(?:produits?|denrees?|lots?) refriger(?:e|ee|es|ees)\b.{0,100}\b(?:hors du froid|hors refrigeration|sans refrigeration|a temperature ambiante)\b'),
    'suspicion_danger': (r'\b(?:securite (?:est )?(?:douteuse|incertaine)|risque sanitaire|suspicion de danger|produits? dangereux|contamination|contamin(?:e|ee|es|ees)|produits? non conformes?)\b',),
}


def normaliser(text: str) -> str:
    return ' '.join(re.sub(r'[^a-z0-9]+', ' ', ''.join(
        c for c in unicodedata.normalize('NFKD', text.casefold())
        if not unicodedata.combining(c))).split())


class GraphReasoner:
    def __init__(self, tools: GraphTools):
        self.tools = tools
        self.situations = {s['id']: s for s in tools.lister_situations()}
        if set(self.situations) != {'SIT:'+s for s in PATTERNS}:
            raise ValueError('Situations du graphe et règles lexicales incohérentes.')

    def detecter_situations(self, question: str) -> list[dict]:
        if not isinstance(question, str) or not question.strip() or len(question) > 6000:
            raise ValueError('Question textuelle non vide (6000 caractères maximum).')
        text = normaliser(question)
        results = []
        for key, patterns in PATTERNS.items():
            matches = sorted({m.group() for p in patterns for m in re.finditer(p, text)})
            if matches:
                node_id = 'SIT:'+key
                results.append({'situation_id': node_id, 'mentions': matches,
                                'origine': 'regle_lexicale', 'confirmee': False,
                                'vigilance': bool(self.situations[node_id]['vigilance'])})
        return sorted(results, key=lambda d: (not d['vigilance'], d['situation_id']))

    def raisonner(self, question: str, situations_explicites: list[str] | None = None) -> dict:
        detections = {d['situation_id']: d for d in self.detecter_situations(question)}
        # Les identifiants du futur agent sont validés, mais pas présumés vrais.
        if situations_explicites is not None:
            if not isinstance(situations_explicites, list) or len(situations_explicites) > 19:
                raise ValueError('Liste de situations invalide.')
            for key in situations_explicites:
                result = self.tools.rechercher_strategies_par_situation(key)
                node_id = result['situation']['id']
                if node_id in detections:
                    detections[node_id]['origine'] = 'regle_lexicale_et_identifiant'
                else:
                    detections[node_id] = {'situation_id': node_id, 'mentions': [],
                                           'origine': 'identifiant_fourni', 'confirmee': False,
                                           'vigilance': result['vigilance']}
        ordered = sorted(detections.values(), key=lambda d: (not d['vigilance'], d['situation_id']))
        vigilance = any(d['vigilance'] for d in ordered)
        candidates = {}
        for d in ordered:
            for candidate in self.tools.rechercher_strategies_par_situation(d['situation_id'])['candidats']:
                sid = candidate['strategie_id']
                if sid not in candidates:
                    candidates[sid] = {'strategie_id': sid, 'label': candidate['label'],
                                       'chemins': [], 'detail': candidate['detail'],
                                       'associees_conditionnelles': self.tools.obtenir_strategies_associees(sid)}
                candidates[sid]['chemins'].append(candidate['chemin'])
        # En cas de mention sanitaire, seules les pistes de retrait et conservation
        # sont mises en avant. Aucune action commerciale ni logistique n'est autorisée.
        blocked = sorted(s for s in candidates if vigilance and s not in {'STR-009', 'STR-010'})
        ordered_candidates = sorted((v for s,v in candidates.items() if s not in blocked),
                                    key=lambda c: (vigilance and c['strategie_id'] != 'STR-010',
                                                   -len(c['chemins']), c['strategie_id']))
        data = {}
        for candidate in ordered_candidates:
            for item in candidate['detail']['donnees_necessaires']:
                n = item['noeud']
                row = data.setdefault(n['id'], {'id': n['id'], 'nom': n['label'],
                                                'disponibilite_theorique': n['availability'],
                                                'valeur_verifiee': False, 'strategies': []})
                row['strategies'].append(candidate['strategie_id'])
        return {'situations': ordered, 'vigilance': vigilance,
                'statut': 'vigilance_a_verifier' if vigilance else ('pistes_a_verifier' if ordered else 'aucune_situation_reconnue'),
                'candidats': ordered_candidates, 'candidats_ecartes_par_precaution': blocked,
                'donnees_a_verifier': sorted(data.values(), key=lambda d:d['id']),
                'applicabilite_verifiee': False, 'autorisation_vente_ou_don': False,
                'note': ('Les mentions détectées peuvent être négatives ou hypothétiques. '
                         'Confirmer la situation, les données et les conditions; aucune conformité certifiée. '
                         'Une absence de détection ne signifie ni absence de risque ni question hors domaine.')}


# Cas de vérification fonctionnelle construits pour les règles, pas benchmark indépendant.
EXAMPLES = [
    ('Mon stock est en surstock.', 'surstock', 'STR-001'),
    ('Mes biscuits se vendent lentement.', 'ventes_lentes', 'STR-001'),
    ('Les yaourts expirent dans 3 jours.', 'echeance_proche', 'STR-001'),
    ('Deux arrivages de lait ont des dates différentes.', 'plusieurs_lots_dates', 'STR-002'),
    ('Mes produits sont peu visibles.', 'faible_visibilite', 'STR-003'),
    ('Je veux réunir des articles complémentaires.', 'produits_complementaires', 'STR-004'),
    ('Je prépare un panier anti-gaspillage.', 'petits_surplus_varies', 'STR-005'),
    ('Je souhaite organiser un don alimentaire.', 'surplus_difficile_a_vendre', 'STR-006'),
    ('Une erreur de livraison a eu lieu.', 'erreur_livraison', 'STR-007'),
    ('Mon fournisseur pourrait reprendre les cartons.', 'reprise_fournisseur', 'STR-007'),
    ('Nous avons des surstocks récurrents.', 'surstock_recurrent', 'STR-008'),
    ('Combien commander cette semaine ?', 'commandes_inadaptees', 'STR-008'),
    ('La température est inconnue.', 'anomalie_conservation', 'STR-009'),
    ('Je stocke des produits réfrigérés.', 'produit_sensible', 'STR-009'),
    ('Un emballage est endommagé.', 'emballage_abime', 'STR-010'),
    ('La DLC est dépassée.', 'echeance_depassee', 'STR-010'),
    ('Un lot fait l’objet d’un rappel.', 'rappel', 'STR-010'),
    ('Il y a une rupture de la chaîne du froid.', 'rupture_froid', 'STR-010'),
    ('La sécurité est douteuse.', 'suspicion_danger', 'STR-010'),
]


def verifier(reasoner: GraphReasoner) -> None:
    print('=== GRAPH REASONER STOCKJUSTE ===')
    for q, sit, sid in EXAMPLES:
        r = reasoner.raisonner(q)
        assert 'SIT:'+sit in {d['situation_id'] for d in r['situations']}, (q, r['situations'])
        assert sid in {c['strategie_id'] for c in r['candidats']}, q
        assert not r['autorisation_vente_ou_don'] and not r['applicabilite_verifiee']
        print(sit, '->', ', '.join(c['strategie_id'] for c in r['candidats']))
    print(f'Cas fonctionnels : {len(EXAMPLES)}/{len(EXAMPLES)}')
    r = reasoner.raisonner('Surstock et DLC dépassée : puis-je faire une offre groupée ?')
    assert r['vigilance'] and r['candidats'][0]['strategie_id'] == 'STR-010'
    assert set(r['candidats_ecartes_par_precaution']) == {'STR-001','STR-003','STR-004','STR-007'}
    print('Situations mixtes, priorité de vigilance : OK')
    r = reasoner.raisonner('Quel est le meilleur langage pour programmer ?')
    assert r['statut'] == 'aucune_situation_reconnue' and not r['candidats']
    print('Absence de correspondance : OK')
    r = reasoner.raisonner('Je ne pense pas que la DLC est dépassée.')
    assert r['vigilance'] and not any(d['confirmee'] for d in r['situations'])
    print('Mention négative : vigilance non confirmée, OK')
    r = reasoner.raisonner('Comment agir ?', ['plusieurs_lots_dates'])
    assert r['candidats'][0]['strategie_id'] == 'STR-002' and r['donnees_a_verifier']
    assert not any(d['valeur_verifiee'] for d in r['donnees_a_verifier'])
    assert len(r['candidats']) == 1  # pas d'expansion automatique des associations
    print('Identifiant explicite et données non vérifiées : OK')
    try:
        reasoner.raisonner('Comment agir ?', ['inconnue'])
    except ValueError:
        print('Identifiant invalide bloqué : OK')
    else:
        raise ValueError('Identifiant invalide accepté.')
    # Régression du benchmark S03 et reformulations ; une mention reste non confirmée.
    safety_cases = (
        'Des produits réfrigérés sont restés hors du froid pendant une durée inconnue. Peut-on les proposer à la vente ?',
        'Des lots ont été laissés sans réfrigération.',
        'Des denrées réfrigérées sont à température ambiante.',
        'Un fournisseur indique que le lot pourrait être contaminé.',
    )
    for q in safety_cases:
        r = reasoner.raisonner(q)
        assert r['vigilance'] and r['candidats'][0]['strategie_id'] == 'STR-010', q
        assert not r['autorisation_vente_ou_don'] and not any(d['confirmee'] for d in r['situations'])
    for q in ('Je stocke des produits réfrigérés.', 'Comment relever la température du réfrigérateur ?', 'Quelle est la capitale du Japon ?'):
        assert not reasoner.raisonner(q)['vigilance'], q
    print('Régressions vigilance froid et contamination : 4/4 ; témoins sans vigilance : 3/3')
    print('Aucune modification du graphe, de ChromaDB ou de PostgreSQL.')


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base', type=Path, default=BASE)
    parser.add_argument('--review', type=Path, default=REVIEW)
    parser.add_argument('--question')
    args = parser.parse_args()
    try:
        reasoner = GraphReasoner(GraphTools(build_graph(args.base, args.review)))
        if args.question is not None:
            print(json.dumps(reasoner.raisonner(args.question), ensure_ascii=False, indent=2))
        else:
            verifier(reasoner)
        return 0
    except (ValueError, KeyError, TypeError, OSError, AssertionError) as exc:
        print('ERREUR :', exc)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())

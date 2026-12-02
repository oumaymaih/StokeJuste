"""Préflight PostgreSQL pour les tests de l'agent. CLI locale réservée à l'équipe.
Commerce de démonstration explicitement autorisé. Aucun LLM, aucune écriture.
Les compteurs sont bornés à 100 résultats par outil et ne sont pas exhaustifs.
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
from datetime import date, datetime
from uuid import UUID
from zoneinfo import ZoneInfo


def choisir_lot(lots, produits, *, today):
    """Lot actif avec quantité positive et date connue, à échéance <= 7 jours."""
    ids = {str(p['id_produit']) for p in produits if p.get('est_actif') is True}
    candidates = []
    for lot in lots:
        if str(lot.get('id_produit')) not in ids or lot.get('est_actif') is not True:
            continue
        if type(lot.get('quantite_restante')) is not int or lot['quantite_restante'] <= 0:
            continue
        try:
            delta = (date.fromisoformat(lot['date_peremption']) - today).days
            UUID(str(lot['id_lot']))
        except (KeyError, TypeError, ValueError):
            continue
        if delta <= 7:
            candidates.append((delta, str(lot['id_lot']), lot))
    return min(candidates, key=lambda x: x[:2])[2] if candidates else None


def verifier():
    p = {'id_produit':'p', 'est_actif':True}
    lot = {'id_produit':'p','id_lot':'00000000-0000-0000-0000-000000000001',
           'est_actif':True,'quantite_restante':3,'date_peremption':'2026-12-03'}
    today=date(2026,12,2)
    assert choisir_lot([lot],[p],today=today)==lot
    for patch in ({'date_peremption':None},{'date_peremption':'2026-12-15'},
                  {'quantite_restante':0},{'est_actif':False},{'id_produit':'autre'}):
        assert choisir_lot([{**lot,**patch}],[p],today=today) is None
    assert choisir_lot([lot],[],today=today) is None
    print('Sélection locale des lots éligibles au test : 7/7')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--commerce', type=UUID, help='UUID du commerce de démo autorisé par l’équipe')
    parser.add_argument('--self-test',action='store_true')
    args=parser.parse_args()
    print('=== STOCKJUSTE : PREPARATION DES TESTS POSTGRESQL ===')
    verifier()
    if args.self_test:
        return
    if args.commerce is None:
        parser.error('--commerce requis (commerce de démo explicitement autorisé)')
    from sqlalchemy import select, text
    from app.models.commerce import Commerce
    from .agent_tools import CommerceTools, load_sql_bindings
    try:
        factory, functions=load_sql_bindings()
        @contextmanager
        def lecture_verifiee():
            with factory() as db:
                if db.execute(text('SHOW transaction_read_only')).scalar_one() != 'on':
                    raise RuntimeError('Transaction non read-only')
                yield db
        with lecture_verifiee() as db:
            exists=db.execute(select(Commerce.id_commerce).where(Commerce.id_commerce==args.commerce)).scalar_one_or_none()
            if exists is None:
                print('Commerce demandé introuvable. Aucun test lancé.')
                raise SystemExit(2)
        print('Commerce existant : OK | Transaction PostgreSQL en lecture seule : OK')
        tools=CommerceTools(id_commerce_authentifie=args.commerce, bindings=(lecture_verifiee,functions))
    except Exception as exc:
        print('Préflight interrompu :',type(exc).__name__,'(détails sensibles masqués)')
        raise SystemExit(2) from None
    failed=[]
    def run(name, func, valide):
        try:
            value=func()
            if not valide(value):
                raise ValueError('Contrat de résultat inattendu')
            print(name,': OK')
            return value
        except Exception as exc:
            failed.append(name)
            print(name,': ECHEC',type(exc).__name__)
            return None
    def rows(value): return isinstance(value,list) and all(isinstance(x,dict) for x in value)
    def objet(value): return isinstance(value,dict) and bool(value)
    produits=run('rechercher_produits',lambda:tools.rechercher_produits(limite=100),rows)
    lots=run('rechercher_lots',lambda:tools.rechercher_lots(limite=100),rows)
    risques=run('rechercher_lots_a_risque',lambda:tools.rechercher_lots_a_risque(jours=7,limite=100),rows)
    run('diagnostiquer_risques_commerce',lambda:tools.diagnostiquer_risques_commerce(jours=7,periode_ventes=30,limite=100),objet)
    for label,value in [('Produits actifs retournés',produits),('Lots disponibles retournés',lots),('Lots à risque retournés',risques)]:
        print(label,':','indisponible' if value is None else str(len(value))+(' (limite atteinte, total inconnu)' if len(value)==100 else ''))
    # Une vraie cible pour tester les accès ciblés. Aucun ajout de données.
    active=[p for p in (produits or []) if p.get('est_actif') is True and p.get('id_produit')]
    today=datetime.now(ZoneInfo('Africa/Casablanca')).date()
    target=choisir_lot(risques or [],active,today=today)
    product=next((p for p in active if target and str(p['id_produit'])==str(target['id_produit'])),None) or (active[0] if active else None)
    if product:
        pid=product['id_produit']
        run('obtenir_produit',lambda:tools.obtenir_produit(pid),lambda v:objet(v) and str(v.get('id_produit'))==str(pid))
        ventes=run('bilan_ventes_produit',lambda:tools.bilan_ventes_produit(pid,jours=30),lambda v:objet(v) and str(v.get('id_produit'))==str(pid))
        if ventes is not None:
            print('Ventes enregistrées sur le produit test (30 jours complets) :',ventes.get('ventes_enregistrees','champ absent'))
    else:
        print('obtenir_produit / bilan_ventes_produit : NON TESTABLES (aucun produit actif sélectionnable)')
    if target:
        from .agent_state import ContexteAlerte
        lid=target['id_lot']; pid=target['id_produit']
        delta=(date.fromisoformat(target['date_peremption'])-today).days
        ctx=ContexteAlerte(type_alerte='perime' if delta<0 else 'peremption',id_produit=pid,id_lot=lid)
        run('obtenir_lot',lambda:tools.obtenir_lot(lid),lambda v:objet(v) and str(v.get('id_lot'))==str(lid) and str(v.get('id_produit'))==str(pid))
        run('obtenir_contexte_alerte',lambda:tools.obtenir_contexte_alerte(ctx,jours=7),objet)
        run('analyser_risque_lot',lambda:tools.analyser_risque_lot(lid,periode_ventes=30),objet)
        print('Scénario conseil contextuel : lot candidat trouvé (alerte à revalider au test workflow).')
    else:
        print('obtenir_lot / obtenir_contexte_alerte / analyser_risque_lot : NON TESTABLES dans le scénario échéance (aucun lot actif sélectionnable à <= 7 jours dans les résultats bornés).')
    print('Outils en échec :',len(failed))
    print('Contrats de lecture vérifiés uniquement; pas encore validation de bout en bout ni comparaison indépendante des valeurs.')
    print('Aucun appel Groq, aucune écriture PostgreSQL, aucune réindexation.')
    if failed: raise SystemExit(1)


if __name__=='__main__': main()

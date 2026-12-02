"""Tests sans DB ni LLM : python -m app.features.assistant.evaluation.test_diagnostic_public"""
from uuid import uuid4
from app.features.assistant.diagnostic_public import projeter_diagnostic


def test_projection():
    product, lot = str(uuid4()), str(uuid4())
    row = {'id_produit':product, 'id_lot':lot, 'nom_produit':'Yaourt',
           'numero_lot':'TEST-001', 'quantite_restante':12, 'date_peremption':'2026-12-05',
           'jours_restants':3,'est_actif':True,'prix_vente':'3.00', 'SECRET':'non public'}
    risk = {'niveau_risque':'ELEVE','quantite_a_risque':'5','valeur_a_risque_mad':'15'}
    def state(result, **kw):
        return {'mode':'diagnostic_intelligent','route':'metier',
                'statuts':{'generation':'ok','risques':'ok'},
                'analyse_risques':{'diagnostiquer_risques_commerce':result},**kw} if not kw else dict(state(result),**kw)
    report = projeter_diagnostic(state({'lots':[{'lot':row,'risque':risk}]}))
    assert report.statut == 'disponible' and len(report.lots)==1
    assert report.lots[0].quantite_a_risque == '5'
    assert report.lots[0].valeur_a_risque_mad == '15'
    assert 'SECRET' not in report.model_dump_json()
    assert projeter_diagnostic(state({'lots':[]})).lots == []
    assert projeter_diagnostic(state({'inconnu':[]})) is None
    assert projeter_diagnostic(state({'lots':[row]},mode='conversation_libre')) is None
    assert projeter_diagnostic(state({'lots':[row]},statuts={'risques':'erreur','generation':'ok'})) is None
    unknown = projeter_diagnostic(state({'lots':[{**row,'niveau_risque':'INDETERMINE','quantite_a_risque':'0'}]}))
    assert unknown.lots[0].quantite_a_risque is None
    assert projeter_diagnostic(state({'lots':[row], 'tronque':True})).statut == 'partiel'
    assert projeter_diagnostic(state({'lots':[row,{**row,'quantite_restante':2}]})) is None
    assert projeter_diagnostic(state({'autre_liste':[row]})).statut == 'partiel'
    assert projeter_diagnostic(state({'lots':[{'lot':row,'risque':{'quantite_a_risque':'999'}}]})).lots[0].quantite_a_risque is None
    assert projeter_diagnostic(state({'lots':[{'lot':row,'autre':{**row,'id_lot':str(uuid4())},'risque':risk}]})) is None
    print('Projection du diagnostic : tests OK (aucun SQL ni appel IA).')


if __name__ == '__main__':
    test_projection()

"""Projection publique du diagnostic SQL déjà exécuté par l'agent.
Aucun accès DB, aucun appel LLM, aucune autorisation commerciale.
Les valeurs non reconnues restent inconnues, jamais zéro par défaut.
"""
from __future__ import annotations
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, ValidationError


class LotDiagnostic(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id_produit: UUID
    id_lot: UUID
    nom_produit: str | None = None
    numero_lot: str | None = None
    quantite_restante: int = Field(ge=1)
    date_peremption: date
    jours_restants: int | None = None
    niveau_risque: str | None = None
    quantite_a_risque: str | None = None
    valeur_a_risque_mad: str | None = None
    prix_vente: str | None = None
    est_actif: bool | None = None


class DiagnosticPublic(BaseModel):
    model_config = ConfigDict(extra='forbid')
    statut: Literal['disponible', 'partiel']
    horizon_jours: Literal[7] = 7
    periode_ventes_jours: Literal[30] = 30
    limite_lots: Literal[100] = 100
    lots: list[LotDiagnostic] = Field(max_length=100)


def objets(value):
    if isinstance(value, dict):
        yield value
        for child in value.values():
            yield from objets(child)
    elif isinstance(value, list):
        for child in value:
            yield from objets(child)


def identite(row):
    try:
        return UUID(str(row['id_produit'])), UUID(str(row['id_lot']))
    except (KeyError, ValueError, TypeError, AttributeError):
        return None


def texte(value):
    return value.strip()[:250] if isinstance(value, str) and value.strip() else None


def decimal_public(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        x = Decimal(str(value))
        if not x.is_finite() or x < 0 or x > Decimal('1e15'):
            return None
        return str(x)
    except (InvalidOperation, ValueError, TypeError):
        return None


def projeter_diagnostic(state) -> DiagnosticPublic | None:
    if state.get('mode') != 'diagnostic_intelligent' or state.get('route') != 'metier':
        return None
    if state['statuts'].get('generation') == 'erreur' or state['statuts'].get('risques') not in ('ok', 'degrade'):
        return None
    result = (state.get('analyse_risques') or {}).get('diagnostiquer_risques_commerce')
    if not isinstance(result, dict):
        return None
    # Le contrat historique n'expose pas le résultat SQL brut. Utiliser le
    # conteneur lots si présent; sinon rechercher les lignes identifiées sans
    # déclarer le résultat exhaustif. Ne jamais interpréter le texte généré.
    lots = result.get('lots')
    direct = isinstance(lots, list)
    if direct:
        groups = lots
    else:
        # Compatibilité prudente avec les résultats imbriqués : un groupe
        # peut associer un objet lot et un objet calcul de risque.
        def groupes(value, list_item=False):
            if isinstance(value, dict):
                ids = {identite(r) for r in objets(value)} - {None}
                if len(ids) == 1 and (list_item or identite(value) is not None):
                    yield value
                elif ids:
                    for child in value.values():
                        yield from groupes(child)
            elif isinstance(value, list):
                for child in value:
                    yield from groupes(child, list_item=True)
        groups = list(groupes(result))
    partial = (not direct or state['statuts'].get('risques') != 'ok'
               or any(r.get('truncated') is True or r.get('tronque') is True for r in objets(result)))
    projected = {}
    conflicts = set()
    for group in groups:
        rows = list(objets(group))
        ids = {identite(r) for r in rows} - {None}
        if len(ids) != 1:
            partial = True
            continue
        key = next(iter(ids))
        facts = [r for r in rows if identite(r) == key]
        # Les faits viennent d'une ligne portant les deux UUID. Les champs
        # de risque peuvent être imbriqués dans le même groupe mono-lot.
        def unique(field, collection):
            values = [r[field] for r in collection if field in r and r[field] is not None]
            if not values:
                return None
            return values[0] if all(v == values[0] for v in values) else None
        qty = unique('quantite_restante', facts)
        expiry = unique('date_peremption', facts)
        days = unique('jours_restants', facts)
        if type(days) is not int:
            days = None
        if type(qty) is not int or qty <= 0 or not isinstance(expiry, str):
            partial = True
            continue
        try:
            expiry_date = date.fromisoformat(expiry)
        except ValueError:
            partial = True
            continue
        if days is not None and days > 7:
            partial = True
            continue
        active = unique('est_actif', facts)
        level = texte(unique('niveau_risque', rows))
        risk = decimal_public(unique('quantite_a_risque', rows))
        if level and 'INDETERM' in level.upper().replace('É', 'E'):
            risk = None
        if risk is not None and Decimal(risk) > qty:
            risk = None
        value = decimal_public(unique('valeur_a_risque_mad', rows)) if risk is not None else None
        try:
            public = LotDiagnostic(id_produit=key[0], id_lot=key[1],
                nom_produit=texte(unique('nom_produit', facts)), numero_lot=texte(unique('numero_lot', facts)),
                quantite_restante=qty, date_peremption=expiry_date, jours_restants=days,
                niveau_risque=level, quantite_a_risque=risk,
                valeur_a_risque_mad=value, prix_vente=decimal_public(unique('prix_vente', facts)),
                est_actif=active if type(active) is bool else None)
        except ValidationError:
            partial = True
            continue
        if key in projected and projected[key] != public:
            conflicts.add(key)
            partial = True
        projected[key] = public
    for key in conflicts:
        projected.pop(key, None)
    by_lot = {}
    for key in projected:
        by_lot.setdefault(key[1], []).append(key)
    for keys in by_lot.values():
        if len(keys) > 1:
            partial = True
            for key in keys:
                projected.pop(key, None)
    if not projected and not (direct and not lots):
        return None
    # Atteindre la limite n'est pas une preuve d'exhaustivité.
    if len(groups) >= 100 or len(projected) >= 100:
        partial = True
    ordered = sorted(projected.values(), key=lambda r: (r.date_peremption, str(r.id_lot)))[:100]
    return DiagnosticPublic(statut='partiel' if partial else 'disponible', lots=ordered)

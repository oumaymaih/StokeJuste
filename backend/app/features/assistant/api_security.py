"""StockJuste Copilote — frontière d'authentification de l'API.

Réutilise le décodeur JWT existant et la session PostgreSQL read-only de
l'assistant. Aucun commerce fourni par le client n'est utilisé. Aucun accès
SQL/LLM lors de l'import ou des autotests. À placer dans features/assistant/.
"""
from __future__ import annotations

from uuid import UUID

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text

bearer_assistant = HTTPBearer(auto_error=False, scheme_name='AssistantBearer')


def _non_authentifie() -> HTTPException:
    return HTTPException(status_code=401, detail='Authentification requise ou jeton invalide.',
                         headers={'WWW-Authenticate': 'Bearer'})


def verifier_jeton(token: str, decoder) -> tuple[UUID, UUID]:
    """Le decoder doit vérifier signature et expiration (decode_access_token)."""
    try:
        claims = decoder(token)
        if not isinstance(claims, dict) or 'purpose' in claims:
            raise ValueError('Type de jeton non autorisé')
        # Les jetons de connexion existants portent toujours une expiration.
        if type(claims.get('exp')) not in (int, float):
            raise ValueError('Expiration manquante')
        if not isinstance(claims.get('sub'), str):
            raise ValueError('Identité manquante')
        commercant = UUID(claims['sub'])
    except (jwt.PyJWTError, TypeError, ValueError, KeyError):
        raise _non_authentifie() from None
    if claims.get('id_commerce') is None:
        raise HTTPException(status_code=403, detail='Aucun commerce autorisé.')
    try:
        if not isinstance(claims['id_commerce'], str):
            raise ValueError('Identifiant invalide')
        commerce = UUID(claims['id_commerce'])
    except (ValueError, TypeError, KeyError):
        raise _non_authentifie() from None
    return commercant, commerce


def verifier_appartenance(commercant: UUID, commerce: UUID, session_factory) -> UUID:
    """Une seule requête d'autorisation paramétrée, dans une transaction read-only."""
    try:
        with session_factory() as db:
            if db.execute(text('SHOW transaction_read_only')).scalar_one() != 'on':
                raise RuntimeError('Transaction non read-only')
            authorised = db.execute(text('''
                SELECT id_commerce FROM commerces
                WHERE id_commerce = CAST(:commerce AS uuid)
                  AND id_commercant = CAST(:commercant AS uuid)
            '''), {'commerce': str(commerce), 'commercant': str(commercant)}).scalar_one_or_none()
            authorised = authorised is not None and UUID(str(authorised)) == commerce
    except Exception:
        # Ne pas exposer le SQL, les identifiants, les traces ou la configuration.
        raise HTTPException(status_code=503, detail='Vérification du commerce indisponible.') from None
    if not authorised:
        raise HTTPException(status_code=403, detail='Aucun commerce autorisé.')
    return commerce


def commerce_authentifie(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_assistant),
) -> UUID:
    """Dépendance FastAPI : vérifie JWT et propriétaire avant tout appel à l'agent."""
    if credentials is None or credentials.scheme.lower() != 'bearer':
        raise _non_authentifie()
    from app.core.security import decode_access_token
    commercant, commerce = verifier_jeton(credentials.credentials, decode_access_token)
    from app.features.assistant.database import get_readonly_session
    return verifier_appartenance(commercant, commerce, get_readonly_session)


def verifier():
    """JWT signés localement avec clé éphémère; DB entièrement simulée."""
    from contextlib import contextmanager
    from datetime import datetime, timedelta, timezone
    from secrets import token_hex
    from uuid import uuid4

    key = token_hex(32)
    owner, shop, other = uuid4(), uuid4(), uuid4()
    now = datetime.now(timezone.utc)
    valid = {'sub': str(owner), 'id_commerce': str(shop), 'exp': now + timedelta(minutes=5)}
    def encode(data, secret=key):
        return jwt.encode(data, secret, algorithm='HS256')
    def decode(token):
        return jwt.decode(token, key, algorithms=['HS256'])
    def expect_status(status, fn):
        try:
            fn()
        except HTTPException as exc:
            assert exc.status_code == status, (status, exc.status_code)
        else:
            raise AssertionError(f'HTTP {status} attendu')

    assert verifier_jeton(encode(valid), decode) == (owner, shop)
    bad = [
        encode(valid, token_hex(32)),
        encode({**valid, 'exp': now - timedelta(minutes=1)}),
        encode({**valid, 'purpose': 'reset'}),
        encode({**valid, 'sub': 'invalide'}),
        encode({**valid, 'id_commerce': 'invalide'}),
        encode({k:v for k,v in valid.items() if k != 'exp'}),
        'not-a-token',
    ]
    for token in bad:
        expect_status(401, lambda: verifier_jeton(token, decode))
    expect_status(403, lambda: verifier_jeton(encode({**valid, 'id_commerce': None}), decode))
    expect_status(401, lambda: commerce_authentifie(None))
    print('JWT valide, jetons invalides/expirés/reset, absence de commerce ou jeton : OK')

    class Result:
        def __init__(self, value): self.value = value
        def scalar_one(self): return self.value
        def scalar_one_or_none(self): return self.value

    def factory(*, readonly=True, failure=False):
        @contextmanager
        def session():
            class DB:
                def execute(self, sql, params=None):
                    if failure: raise RuntimeError('simulated DB outage')
                    if str(sql) == 'SHOW transaction_read_only':
                        return Result('on' if readonly else 'off')
                    assert 'SELECT id_commerce FROM commerces' in str(sql)
                    assert 'AND id_commercant' in str(sql)
                    assert set(params) == {'commerce', 'commercant'}
                    return Result(shop if params == {'commerce':str(shop), 'commercant':str(owner)} else None)
            yield DB()
        return session

    assert verifier_appartenance(owner, shop, factory()) == shop
    expect_status(403, lambda: verifier_appartenance(owner, other, factory()))
    expect_status(403, lambda: verifier_appartenance(other, shop, factory()))
    expect_status(503, lambda: verifier_appartenance(owner, shop, factory(readonly=False)))
    expect_status(503, lambda: verifier_appartenance(owner, shop, factory(failure=True)))
    print('Appartenance, séparation des commerces, transaction read-only, panne DB : OK')
    print('Autotests locaux : aucun accès PostgreSQL, aucun appel LLM.')


if __name__ == '__main__':
    print('=== STOCKJUSTE : SECURITE API ASSISTANT ===')
    verifier()

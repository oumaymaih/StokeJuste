
from contextlib import contextmanager

from sqlalchemy import text

from app.db.session import SessionLocal


@contextmanager
def get_readonly_session():
    """
    Session PostgreSQL en lecture seule
    pour les outils de consultation de l'assistant.
    """

    db = SessionLocal()

    try:
        db.execute(text("SET TRANSACTION READ ONLY"))

        yield db

    finally:
        db.rollback()
        db.close()

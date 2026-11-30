import jwt
from app.core.config import settings
from app.core.security import create_reset_token, decode_reset_token, password_fingerprint
from app.features.auth.mail import send_reset_email
from fastapi import HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.features.auth.schemas import LoginRequest, RegisterRequest, TokenResponse


def register(db: Session, data: RegisterRequest) -> dict:
    email = data.email.strip().lower()

    existe = db.execute(
        text("SELECT 1 FROM commercants WHERE lower(email) = :email"),
        {"email": email},
    ).first()
    if existe:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cet e-mail est déjà utilisé.")

    id_commercant = db.execute(
        text(
            """
            INSERT INTO commercants (id_commercant, nom_complet, email, telephone,
                                     mot_de_passe_hash, date_creation)
            VALUES (gen_random_uuid(), :nom, :email, :tel, :hash, NOW())
            RETURNING id_commercant
            """
        ),
        {
            "nom": data.nom_complet.strip(),
            "email": email,
            "tel": data.telephone.strip(),
            "hash": hash_password(data.mot_de_passe),
        },
    ).scalar_one()

    id_commerce = db.execute(
        text(
            """
            INSERT INTO commerces (id_commerce, id_commercant, nom_commercial,
                                   type_commerce, adresse, ville, date_creation)
            VALUES (gen_random_uuid(), :id_commercant, :nom, :type, :adresse, :ville, NOW())
            RETURNING id_commerce
            """
        ),
        {
            "id_commercant": id_commercant,
            "nom": data.nom_commercial.strip(),
            "type": data.type_commerce,
            "adresse": data.adresse.strip(),
            "ville": data.ville.strip(),
        },
    ).scalar_one()

    db.commit()
    return {"id_commercant": str(id_commercant), "id_commerce": str(id_commerce)}


def login(db: Session, data: LoginRequest) -> TokenResponse:
    row = db.execute(
        text(
            """
            SELECT id_commercant, nom_complet, mot_de_passe_hash
            FROM commercants WHERE lower(email) = :email
            """
        ),
        {"email": data.email.strip().lower()},
    ).first()

    if not row or not verify_password(data.mot_de_passe, row.mot_de_passe_hash or ""):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "E-mail ou mot de passe incorrect.")

    id_commerce = db.execute(
        text(
            """
            SELECT id_commerce FROM commerces
            WHERE id_commercant = :id ORDER BY date_creation LIMIT 1
            """
        ),
        {"id": row.id_commercant},
    ).scalar()

    token = create_access_token(
        {
            "sub": str(row.id_commercant),
            "id_commerce": str(id_commerce) if id_commerce else None,
        }
    )
    return TokenResponse(
        access_token=token,
        nom_complet=row.nom_complet,
        id_commerce=str(id_commerce) if id_commerce else None,
    )
def forgot_password(db: Session, email: str, background) -> dict:
    email = email.strip().lower()
    row = db.execute(
        text("SELECT id_commercant, mot_de_passe_hash FROM commercants WHERE lower(email) = :e"),
        {"e": email},
    ).first()
    if row:
        token = create_reset_token(row.id_commercant, row.mot_de_passe_hash or "")
        link = f"{settings.FRONTEND_URL}/reinitialiser-mot-de-passe?token={token}"
        background.add_task(send_reset_email, email, link)
    # Même réponse que l'e-mail existe ou non (évite de révéler les comptes)
    return {"message": "ok"}


def reset_password(db: Session, token: str, new_password: str) -> dict:
    invalide = HTTPException(status.HTTP_400_BAD_REQUEST, "Lien invalide ou expiré.")
    try:
        data = decode_reset_token(token)
    except jwt.PyJWTError:
        raise invalide

    row = db.execute(
        text("SELECT id_commercant, mot_de_passe_hash FROM commercants WHERE id_commercant = :id"),
        {"id": data["sub"]},
    ).first()
    if not row or data.get("fp") != password_fingerprint(row.mot_de_passe_hash or ""):
        raise invalide

    db.execute(
        text("UPDATE commercants SET mot_de_passe_hash = :h WHERE id_commercant = :id"),
        {"h": hash_password(new_password), "id": row.id_commercant},
    )
    db.commit()
    return {"message": "ok"}
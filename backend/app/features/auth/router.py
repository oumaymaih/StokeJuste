import jwt
from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import text
from sqlalchemy.orm import Session
from fastapi import BackgroundTasks
from app.features.auth.schemas import ForgotPasswordRequest, ResetPasswordRequest

from app.core.security import decode_access_token
from app.db.session import get_db
from app.features.auth import service
from app.features.auth.schemas import (
    LoginRequest,
    ProfilResponse,
    RegisterRequest,
    TokenResponse,
)

router = APIRouter(prefix="/auth", tags=["Authentification"])
bearer = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
) -> dict:
    """Dépendance réutilisable (dashboard, alertes) : renvoie le contenu du token."""
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Non authentifié.")
    try:
        data = decode_access_token(credentials.credentials)
        return decode_access_token(credentials.credentials)
    except jwt.PyJWTError:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token invalide ou expiré.")
    if data.get("purpose"):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Token invalide ou expiré.")
    return data

@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(data: RegisterRequest, db: Session = Depends(get_db)):
    return service.register(db, data)


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, db: Session = Depends(get_db)):
    return service.login(db, data)


@router.get("/me", response_model=ProfilResponse)
def me(user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    row = db.execute(
        text(
            """
            SELECT c.id_commercant, c.nom_complet, c.email, c.telephone,
                   m.id_commerce, m.nom_commercial
            FROM commercants c
            LEFT JOIN commerces m ON m.id_commercant = c.id_commercant
            WHERE c.id_commercant = :id
            ORDER BY m.date_creation LIMIT 1
            """
        ),
        {"id": user["sub"]},
    ).first()
    if not row:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Utilisateur introuvable.")
    return ProfilResponse(
        id_commercant=str(row.id_commercant),
        nom_complet=row.nom_complet,
        email=row.email,
        telephone=row.telephone,
        id_commerce=str(row.id_commerce) if row.id_commerce else None,
        nom_commercial=row.nom_commercial,
    )
@router.post("/forgot-password")
def forgot_password(data: ForgotPasswordRequest, background: BackgroundTasks,
                    db: Session = Depends(get_db)):
    return service.forgot_password(db, data.email, background)


@router.post("/reset-password")
def reset_password(data: ResetPasswordRequest, db: Session = Depends(get_db)):
    return service.reset_password(db, data.token, data.mot_de_passe)
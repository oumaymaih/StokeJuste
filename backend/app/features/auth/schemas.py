from pydantic import BaseModel, Field


class RegisterRequest(BaseModel):
    nom_complet: str = Field(min_length=2, max_length=150)
    email: str = Field(min_length=5, max_length=150, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    telephone: str = Field(min_length=8, max_length=20)
    mot_de_passe: str = Field(min_length=8, max_length=72)
    nom_commercial: str = Field(min_length=1, max_length=150)
    type_commerce: str = Field(min_length=1, max_length=50)
    adresse: str = Field(min_length=1, max_length=255)
    ville: str = Field(min_length=1, max_length=100)


class LoginRequest(BaseModel):
    email: str
    mot_de_passe: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    nom_complet: str
    id_commerce: str | None = None


class ProfilResponse(BaseModel):
    id_commercant: str
    nom_complet: str
    email: str
    telephone: str | None = None
    id_commerce: str | None = None
    nom_commercial: str | None = None

class ForgotPasswordRequest(BaseModel):
    email: str = Field(min_length=5, max_length=150)


class ResetPasswordRequest(BaseModel):
    token: str
    mot_de_passe: str = Field(min_length=8, max_length=72)    
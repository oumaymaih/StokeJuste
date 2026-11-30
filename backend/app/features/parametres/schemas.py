from pydantic import BaseModel, Field


class ProfilUpdate(BaseModel):
    nom_complet: str = Field(min_length=2, max_length=150)
    telephone: str = Field(min_length=8, max_length=20)


class CommerceUpdate(BaseModel):
    nom_commercial: str = Field(min_length=1, max_length=150)
    type_commerce: str = Field(min_length=1, max_length=50)
    adresse: str = Field(min_length=1, max_length=255)
    ville: str = Field(min_length=1, max_length=100)


class PasswordChange(BaseModel):
    mot_de_passe_actuel: str = Field(min_length=1, max_length=72)
    nouveau_mot_de_passe: str = Field(min_length=8, max_length=72)
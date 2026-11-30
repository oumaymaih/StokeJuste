from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.db.session import get_db
from app.features.auth.router import get_current_user
from app.features.parametres.schemas import CommerceUpdate, PasswordChange, ProfilUpdate

router = APIRouter(prefix="/parametres", tags=["Paramètres"])


def _commerce(db: Session, id_commercant: str):
    return db.execute(
        text(
            """
            SELECT id_commerce, nom_commercial, type_commerce, adresse, ville
            FROM commerces WHERE id_commercant = :id
            ORDER BY date_creation LIMIT 1
            """
        ),
        {"id": id_commercant},
    ).first()


@router.get("")
def lire(user: dict = Depends(get_current_user), db: Session = Depends(get_db)):
    c = db.execute(
        text("SELECT nom_complet, email, telephone FROM commercants WHERE id_commercant = :id"),
        {"id": user["sub"]},
    ).first()
    if not c:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Utilisateur introuvable.")
    m = _commerce(db, user["sub"])
    return {
        "profil": {"nom_complet": c.nom_complet, "email": c.email, "telephone": c.telephone or ""},
        "commerce": (
            {
                "nom_commercial": m.nom_commercial,
                "type_commerce": m.type_commerce,
                "adresse": m.adresse,
                "ville": m.ville,
            }
            if m
            else None
        ),
    }


@router.put("/profil")
def modifier_profil(data: ProfilUpdate, user: dict = Depends(get_current_user),
                    db: Session = Depends(get_db)):
    db.execute(
        text("UPDATE commercants SET nom_complet = :n, telephone = :t WHERE id_commercant = :id"),
        {"n": data.nom_complet.strip(), "t": data.telephone.strip(), "id": user["sub"]},
    )
    db.commit()
    return {"message": "ok", "nom_complet": data.nom_complet.strip()}


@router.put("/commerce")
def modifier_commerce(data: CommerceUpdate, user: dict = Depends(get_current_user),
                      db: Session = Depends(get_db)):
    m = _commerce(db, user["sub"])
    if not m:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Aucun établissement associé à ce compte.")
    db.execute(
        text(
            """
            UPDATE commerces
            SET nom_commercial = :n, type_commerce = :t, adresse = :a, ville = :v
            WHERE id_commerce = :id
            """
        ),
        {
            "n": data.nom_commercial.strip(),
            "t": data.type_commerce,
            "a": data.adresse.strip(),
            "v": data.ville.strip(),
            "id": m.id_commerce,
        },
    )
    db.commit()
    return {"message": "ok"}


@router.post("/mot-de-passe")
def changer_mot_de_passe(data: PasswordChange, user: dict = Depends(get_current_user),
                         db: Session = Depends(get_db)):
    row = db.execute(
        text("SELECT mot_de_passe_hash FROM commercants WHERE id_commercant = :id"),
        {"id": user["sub"]},
    ).first()
    if not row or not verify_password(data.mot_de_passe_actuel, row.mot_de_passe_hash or ""):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Mot de passe actuel incorrect.")
    if data.mot_de_passe_actuel == data.nouveau_mot_de_passe:
        raise HTTPException(status.HTTP_400_BAD_REQUEST,
                            "Le nouveau mot de passe doit être différent.")
    db.execute(
        text("UPDATE commercants SET mot_de_passe_hash = :h WHERE id_commercant = :id"),
        {"h": hash_password(data.nouveau_mot_de_passe), "id": user["sub"]},
    )
    db.commit()
    return {"message": "ok"}
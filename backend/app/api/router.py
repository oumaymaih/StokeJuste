from fastapi import APIRouter

from app.features.auth.router import router as auth_router
from app.features.dashboard.router import router as dashboard_router
from app.features.gestion_alertes.router import router as alertes_router
from app.features.parametres.router import router as parametres_router
from app.features.gestion_produits.router import router as produits_router
from app.features.gestion_stock.router import router as stocks_router
from app.features.gestion_ventes.router import router as ventes_router
from app.features.historique_ventes.router import router as historique_router
from app.features.assistant.router import router as assistant_router

api_router = APIRouter()


@api_router.get("/health")
def health_check():
    return {"message": "Connexion au backend réussie !"}


# Authentification
api_router.include_router(auth_router)

# Dashboard
api_router.include_router(dashboard_router)

# Gestion des alertes
api_router.include_router(alertes_router)

# Paramètres
api_router.include_router(parametres_router)

# Gestion des produits
api_router.include_router(produits_router)

# Gestion des stocks
api_router.include_router(stocks_router)

# Gestion des ventes
api_router.include_router(ventes_router)

# Historique des ventes pour le ML
api_router.include_router(historique_router)

# StockJuste Copilote
api_router.include_router(assistant_router)
# StokeJuste

**StokeJuste** est une application web de gestion de stock destinée aux commerçants. Elle permet de suivre les produits, les mouvements de stock et les alertes, tout en aidant à limiter les pertes liées aux produits proches de leur date de péremption.

## Fonctionnalités

- Création d’un compte commerçant et configuration du profil
- Ajout et suivi des produits
- Enregistrement des ventes, réceptions, pertes et corrections de stock
- Calcul et modification du seuil d’alerte
- Alertes de stock faible et de péremption prochaine
- Tableau de bord avec un aperçu de l’activité
- Assistant avec un mode guide et un mode de conseil anti-gaspillage
- Interface responsive avec prise en charge du français et de l’arabe

## Technologies

- **Frontend :** React, TypeScript, Vite
- **Backend :** Python, FastAPI
- **Déploiement prévu :** Railway

## Structure du projet

```text
StokeJuste/
├── frontend/   # Application React
└── backend/    # API FastAPI

Lancer le projet en local
Backend
Depuis le dossier backend, créez un environnement virtuel :
python -m venv .venv

Activez l’environnement virtuel, puis installez les dépendances :
pip install -r requirements.txt

Démarrez l’API :
uvicorn app.main:app --reload

L’API est accessible à l’adresse http://127.0.0.1:8000.
Frontend
Depuis le dossier frontend, installez les dépendances et démarrez l’application :
npm install
npm run dev

L’application est accessible à l’adresse indiquée par Vite, généralement http://localhost:5173.
Équipe
Projet réalisé en équipe dans le cadre d’un projet académique.
Statut
Projet en cours de développement.
# Agentic AI for Social Media Management

Equipe : Ranim & Emna

## Lancer le projet
1. Copier `.env.example` vers `.env` et remplir les valeurs
2. `docker compose up -d`
3. `cd backend`, creer et activer un venv, puis `pip install -r requirements.txt`
4. `uvicorn app.main:app --reload --port 8001`
5. Ouvrir http://localhost:8001/health puis http://localhost:8001/docs

## Tests
Dans `backend/` (venv active) : `python -m pytest -q tests`

## Repartition des agents
- Ranim : business_understanding, research, strategy, content_generation, seo_optimization
- Emna : visual_generation, quality_control, publishing, analytics, learning
- Ensemble : orchestrateur LangGraph, validation humaine, auth multi-tenant, PostState (backend/app/state.py)

## Regles multi-tenant
- Toute table metier a un `tenant_id`.
- Le tenant vient TOUJOURS de l'utilisateur connecte (`user.tenant_id`), jamais du client.
- Toute requete filtre sur `tenant_id` (voir `app/routers/campaigns.py` comme modele).

## Git
- Branches : main / dev / feature-*  (ex. feature/agent-strategy, feature/agent-visual)
- Ne jamais commiter le fichier .env

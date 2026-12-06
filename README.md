# 🤖 Agentic AI for Social Media Management

Plateforme SaaS multi-agents et multi-tenant conçue pour automatiser de bout en bout la recherche, la planification, la génération, l'optimisation, la validation et la gestion des publications sur **Instagram** et **Facebook**, avec une **validation humaine obligatoire (Human-in-the-Loop)**.

## 🚀 Lancer le projet
1. Copier `.env.example` vers `.env` et remplir les valeurs
2. `docker compose up -d`
3. `cd backend`, créer et activer un venv, puis `pip install -r requirements.txt`
4. `uvicorn app.main:app --reload --port 8001`
5. Ouvrir http://localhost:8001/health puis http://localhost:8001/docs

## 🧪 Tests
Dans `backend/` (venv activé) : `python -m pytest -q tests`

---

## 👥 Équipe et Responsabilités
- **Ranim** : Chaîne texte, marque & stratégie (Agents 1, 2, 3, 4, 6)
- **Emna** : Chaîne visuelle, contrôle qualité, publication Meta, données & apprentissage (Agents 5, 7, 8, 9, 10)
- **Ensemble** : Orchestrateur LangGraph (Agent 0), validation humaine (HITL), architecture SaaS multi-tenant, contrat d'état (`PostState`), intégration frontend/backend et tests de bout en bout.

## 🔒 Règles multi-tenant
- Toute table métier a un `tenant_id`.
- Le tenant vient TOUJOURS de l'utilisateur connecté (`user.tenant_id`), jamais du client.
- Toute requête filtre sur `tenant_id` (voir `app/routers/campaigns.py` comme modèle).

---

## 🏗️ Structure Globale du Projet et Rôle de Chaque Fichier

```text
agentic-social-media/
├── docker-compose.yml              # Définition des services d'infrastructure conteneurisés
├── .gitignore                      # Fichiers et dossiers exclus du versionnement Git
├── README.md                       # Documentation centrale détaillée de l'architecture
├── Agentic_AI_Social_Media_Recap.pdf # Spécifications et récapitulatif fonctionnel
├── Plan_de_travail_Ranim_Emna.pdf    # Répartition des tâches, phases et suivi
├── frontend/                       # Application client Web (React + TypeScript)
│   └── .gitkeep                    # Espace réservé pour l'interface utilisateur
└── backend/                        # API et coeur de l'orchestration multi-agents (Python / FastAPI)
    ├── requirements.txt            # Dépendances Python (FastAPI, LangGraph, Celery, etc.)
    └── app/
        ├── __init__.py             # Module racine du package backend
        ├── main.py                 # Point d'entrée de l'API FastAPI et routes HTTP
        ├── config.py               # Gestion centralisée des variables d'environnement
        ├── state.py                # Contrat d'interface et état partagé (PostState)
        └── agents/                 # Les 10 agents d'intelligence artificielle autonomes
            ├── __init__.py
            ├── business_understanding.py  # Agent 1 : Compréhension entreprise & profil de marque
            ├── research.py                # Agent 2 : Recherche de tendances & veille de marché
            ├── strategy.py                # Agent 3 : Définition de la stratégie éditoriale & planning
            ├── content_generation.py      # Agent 4 : Rédaction des textes, titres & accroches
            ├── visual_generation.py       # Agent 5 : Création et déclinaison des visuels
            ├── seo_optimization.py        # Agent 6 : Optimisation SEO, mots-clés et hashtags
            ├── quality_control.py         # Agent 7 : Contrôle conformité, validation & révision
            ├── publishing.py              # Agent 8 : Planification et publication Meta Graph API
            ├── analytics.py               # Agent 9 : Collecte et analyse des statistiques
            └── learning.py                # Agent 10 : Mémorisation & amélioration continue
```

### Rôle détaillé des dossiers et composants techniques :
1. **`docker-compose.yml`** : Orchestre les deux services de base :
   - **PostgreSQL 16 avec extension pgvector** (`pgvector/pgvector:pg16` sur le port `5432`) : Stocke les données relationnelles métier (tenants, utilisateurs, campagnes, posts, logs d'exécutions) et permet la recherche sémantique / embeddings via `pgvector` pour la mémoire à long terme.
   - **Redis 7** (`redis:7` sur le port `6379`) : Sert de broker de messages et backend de résultats pour **Celery** (tâches asynchrones de publication et de scraping de métriques).
2. **`backend/`** :
   - **`requirements.txt`** : Liste les librairies requises (`fastapi`, `uvicorn`, `sqlalchemy`, `alembic`, `psycopg`, `pydantic-settings`, `langgraph`, `celery`, `redis`).
   - **`app/main.py`** : Instancie l'API REST FastAPI. Expose les endpoints de santé (`/health`), de gestion multi-tenant, de validation humaine et de déclenchement des workflows.
   - **`app/config.py`** : Charge les paramètres de configuration via `pydantic-settings` (URL de la base de données, fournisseur LLM, clés API, clés secrètes) à partir du fichier `.env`.
   - **`app/state.py`** : Définit la structure `PostState` (`TypedDict`), qui est le **contrat de données partagé** qui transite de nœud en nœud dans le graphe LangGraph.
   - **`app/agents/`** : Contient l'implémentation modulaire et indépendante de chaque agent spécialisé.
3. **`frontend/`** :
   - Futur tableau de bord développé en **React + TypeScript** pour permettre aux clients d'éditer leur profil de marque, visualiser le calendrier éditorial, consulter les analyses et valider/rejeter les posts générés (**Human-in-the-Loop**).

---

## 🔄 Flux d'Orchestration et Contrat d'Interface (`PostState`)

Le moteur repose sur **LangGraph**. Chaque agent est une fonction pure qui reçoit en entrée l'état partagé `PostState`, exécute son traitement spécifique, et retourne un dictionnaire contenant uniquement les champs qu'il crée ou met à jour.

```mermaid
flowchart TD
    Start([Objectif Campagne & Tenant]) --> A1[1. Business Understanding]
    A1 --> A2[2. Research Agent]
    A2 --> A3[3. Strategy Agent]
    A3 --> A4[4. Content Generation]
    A4 --> A5[5. Visual Generation]
    A5 --> A6[6. SEO & Optimization]
    A6 --> A7[7. Quality Control]
    
    A7 -- "decision == 'revise'" --> A4
    A7 -- "decision == 'accept'" --> HITL{Validation Humaine}
    
    HITL -- "Request Revision" --> A4
    HITL -- "Reject" --> EndReject([Campagne Rejetée])
    HITL -- "Approve / Edit" --> A8[8. Publishing Agent]
    
    A8 --> A9[9. Analytics Agent]
    A9 --> A10[10. Learning Agent]
    A10 -. "Mémoire & Recommandations" .-> A3
    A10 --> EndSuccess([Cycle Terminé])
```

### Champs du `PostState` (`backend/app/state.py`) :

| Champ | Type | Produit par | Consommé par | Rôle |
|---|---|---|---|---|
| `tenant_id` | `str` | Utilisateur / API | Tous | Identifiant de l'entreprise cliente (isolation multi-tenant). |
| `campaign_goal` | `str` | Utilisateur / API | Tous | Objectif marketing formulé par le client. |
| `brand_profile` | `dict` | Agent 1 (Ranim) | Agents 2, 3, 4, 5, 6, 7 | Profil complet de l'entreprise (ton, audience, charte visuelle). |
| `research_report` | `dict` | Agent 2 (Ranim) | Agent 3 | Rapport d'opportunités, tendances et concurrents. |
| `content_plan` | `dict` | Agent 3 (Ranim) | Agent 4, Orchestrateur | Calendrier et stratégie éditoriale (thèmes, formats, dates). |
| `post_draft` | `dict` | Agents 4 & 6 (Ranim) | Agents 5, 7, 8 | Textes rédigés (titre, légende, CTA, variantes par plateforme). |
| `visual_asset` | `dict` | Agent 5 (Emna) | Agents 6, 7, 8 | Visuels générés, dimensions, métadonnées et prompts associés. |
| `quality_report` | `dict` | Agent 7 (Emna) | Orchestrateur, Agent 4 | Évaluation de la conformité, scores et liste des non-conformités. |
| `decision` | `str` | Agent 7 (Emna) | Orchestrateur | Décision automatique de conformité (`"accept"` ou `"revise"`). |
| `approval_status` | `str` | Humain (HITL) | Agent 8, Backend | Statut de validation : `approved`, `edited`, `revision`, `rejected`. |
| `approved_version`| `int` | Humain (HITL) | Agent 8, Backend | Numéro de version approuvé pour prévenir toute modification non certifiée. |
| `publication_results`| `dict` | Agent 8 (Emna) | Agent 9 | Statuts et identifiants de publication (IDs Instagram / Facebook). |
| `analytics_report`| `dict` | Agent 9 (Emna) | Agent 10 | Métriques d'engagement (impressions, clics, réactions, partages). |
| `recommendations` | `dict` | Agent 10 (Emna) | Agent 3 (futurs cycles) | Enseignements stratégiques et vecteurs enregistrés en mémoire. |

---

## 🎯 Rôle Détaillé de Chaque Agent

### Agent 0 — Orchestrateur Central (LangGraph)
- **Responsables** : Ranim & Emna
- **Rôle & Mission** : Jouer le rôle de chef d'orchestre du système. Coordonne le flux d'exécution entre tous les agents spécialisés, gère la persistance de l'état (Checkpointer PostgreSQL), orchestre les points d'interruption pour la validation humaine et pilote les boucles conditionnelles en cas de révision.
- **Entrées** : Objectif marketing initial, identifiant client (`tenant_id`), signaux de reprise humaine.
- **Sorties** : Déclenchement ordonné des nœuds, historisation des étapes dans `agent_runs`.
- **Règle clé** : Interrompt le workflow avant l'étape de publication pour exiger la décision humaine, et applique une limite stricte (2 à 3 boucles) aux demandes de révision automatique.

---

### Agent 1 — Business Understanding Agent
- **Fichier** : `backend/app/agents/business_understanding.py`
- **Responsable** : Ranim
- **Rôle & Mission** : Analyser l'entreprise et bâtir son profil de marque dynamique et structuré.
- **Entrées** : Description libre de l'entreprise, documents d'entreprise, liens URL, objectifs marketing.
- **Traitements** : Extraction du secteur d'activité, formalisation des cibles/audiences, définition du ton rédactionnel (professionnel, amical, percutant), extraction de la charte visuelle (palette de couleurs, typographie, ambiance) et catalogue des produits phares.
- **Sorties** : `brand_profile` (schéma JSON validé par Pydantic et persisté dans `brand_profiles` / `brand_products`).

---

### Agent 2 — Research Agent
- **Fichier** : `backend/app/agents/research.py`
- **Responsable** : Ranim
- **Rôle & Mission** : Explorer le marché et identifier des opportunités de contenu percutantes et sourcées.
- **Entrées** : `brand_profile`, objectif de la campagne (`campaign_goal`).
- **Traitements** : Interrogation d'outils de recherche web / veille sectorielle, identification des tendances virales, analyse des sujets émergents chez les concurrents et sélection d'angles pertinents.
- **Sorties** : `research_report` listant les sujets recommandés, les sources associées (traçabilité garantie) et le contexte du marché.

---

### Agent 3 — Strategy Agent
- **Fichier** : `backend/app/agents/strategy.py`
- **Responsable** : Ranim
- **Rôle & Mission** : Transformer les opportunités en un calendrier éditorial structuré et équilibré.
- **Entrées** : `brand_profile`, `research_report`, mémoire stratégique accumulée (`brand_memories`).
- **Traitements** : Répartition équilibrée des piliers de contenu (éducatif, promotionnel, conversationnel, inspirant), détermination du rythme de publication, choix des formats (carrousel, post unique, story) et dates optimales.
- **Sorties** : `content_plan` détaillé (sauvegardé en base dans `campaigns` / `content_plans`).

---

### Agent 4 — Content Generation Agent
- **Fichier** : `backend/app/agents/content_generation.py`
- **Responsable** : Ranim
- **Rôle & Mission** : Rédiger des textes engageants, adaptés aux codes de chaque réseau social.
- **Entrées** : Élément ciblé du `content_plan`, `brand_profile` et éventuellement rapport de correction (`quality_report`).
- **Traitements** : Rédaction d'accroches percutantes (hooks), rédaction de la légende (caption), conception d'appels à l'action (CTA), adaptation stylistique dédiée à Instagram et Facebook, réécriture ciblée en cas de feedback de l'Agent Qualité.
- **Sorties** : `post_draft` (brouillon textuel stocké dans la table `posts`).

---

### Agent 5 — Visual Generation Agent
- **Fichier** : `backend/app/agents/visual_generation.py`
- **Responsable** : Emna
- **Rôle & Mission** : Concevoir les éléments visuels harmonisés avec l'identité de marque.
- **Entrées** : `post_draft`, identité visuelle contenue dans `brand_profile` (couleurs HEX, style graphique).
- **Traitements** : Élaboration de prompts détaillés pour les modèles de génération d'images (ou canevas graphiques), adaptation des formats et ratios (1:1 carré Instagram/Facebook, 4:5 vertical, 9:16 format story), gestion des déclinaisons et des échecs de rendu.
- **Sorties** : `visual_asset` (fichiers images, métadonnées, formats, enregistrés dans `post_media`).

---

### Agent 6 — SEO & Optimization Agent
- **Fichier** : `backend/app/agents/seo_optimization.py`
- **Responsable** : Ranim
- **Rôle & Mission** : Maximiser la portée organique et le référencement social du post.
- **Entrées** : `post_draft`, `visual_asset`, `brand_profile`.
- **Traitements** : Sélection ciblée de hashtags (taille de niche vs fort volume), intégration des mots-clés recherchés, vérification du respect des limites de caractères et calibrage des textes distincts entre Instagram et Facebook.
- **Sorties** : `post_draft` enrichi et optimisé prêt pour le contrôle qualité.

---

### Agent 7 — Quality Control Agent
- **Fichier** : `backend/app/agents/quality_control.py`
- **Responsable** : Emna
- **Rôle & Mission** : Garantir la conformité éditoriale, factuelle et visuelle avant soumission humaine.
- **Entrées** : `post_draft`, `visual_asset`, `brand_profile`.
- **Traitements** : Grille d'évaluation multicritères : respect de la charte graphique de la marque, détection d'affirmations fausses ou non vérifiées, vérification orthographique et syntaxique, conformité aux politiques Meta.
- **Sorties** :
  - `quality_report` : rapport détaillé contenant les scores et remarques d'amélioration.
  - `decision` : `"accept"` si tout est conforme, `"revise"` si des corrections sont requises (déclenchant le retour vers l'Agent 4 ou 5).

---

### Agent 8 — Publishing Agent
- **Fichier** : `backend/app/agents/publishing.py`
- **Responsable** : Emna
- **Rôle & Mission** : Publier de façon sécurisée et programmée les contenus approuvés via les API officielles.
- **Entrées** : Publication approuvée avec `approval_status == "approved"`, tokens de connexion Meta OAuth valides, date/heure programmée.
- **Traitements** : Vérification stricte des permissions et du verrouillage d'approbation humaine, planification d'envoi différé via **Celery + Redis**, appel sécurisé aux endpoints Meta Graph API (Instagram Graph API & Facebook Page API), suivi séparé du succès/échec par plateforme.
- **Sorties** : `publication_results` (identifiants distants des publications, horodatages et statuts d'envoi).

---

### Agent 9 — Analytics Agent
- **Fichier** : `backend/app/agents/analytics.py`
- **Responsable** : Emna
- **Rôle & Mission** : Collecter et mesurer les indicateurs de performance réels des posts en ligne.
- **Entrées** : Identifiants de publication distants issus de `publication_results`.
- **Traitements** : Récupération périodique asynchrone (tâche de fond) des KPIs Meta : portée (reach), impressions, likes/réactions, commentaires, partages, clics sur liens et enregistrements.
- **Sorties** : `analytics_report` agrégé par publication, campagne et réseau (enregistré dans la table `analytics`).

---

### Agent 10 — Learning Agent
- **Fichier** : `backend/app/agents/learning.py`
- **Responsable** : Emna
- **Rôle & Mission** : Capitaliser sur l'historique de performance pour faire progresser les stratégies futures.
- **Entrées** : `analytics_report`, historique des anciennes campagnes.
- **Traitements** : Analyse comparative des thématiques les plus performantes (ex. pédagogique vs promotionnel), corrélation entre formats d'images et taux de conversion, calcul d'embeddings vectoriels des succès marketing et stockage dans `brand_memories` via `pgvector`.
- **Sorties** : `recommendations` stratégiques qui enrichissent directement le contexte de l'Agent 3 (Strategy) lors du cycle suivant.

---

## 🛡️ La Validation Humaine (Human-in-the-Loop)

La publication autonome non contrôlée est formellement proscrite. Le système implémente une étape d'approbation incontournable :
- **`Approve`** : Le post est validé tel quel et transféré à l'agent de publication pour planification.
- **`Edit`** : L'utilisateur corrige lui-même le texte ou le visuel ; le post modifié doit être validé.
- **`Request Revision`** : L'utilisateur transmet une consigne de révision explicite ; l'orchestrateur relance la boucle de génération.
- **`Reject`** : Le post est définitivement rejeté et archivé sans publication.

> [!IMPORTANT]
> **Règle de sécurité fondamentale** : Toute modification apportée à un contenu après approbation annule automatiquement le statut d'approbation (`approved_version`). Le backend vérifie systématiquement la signature d'approbation avant tout appel vers l'API Meta.

---

## 🏢 Architecture Multi-Tenant & Données

L'application est conçue pour accueillir plusieurs entreprises en toute étanchéité :
- `tenants` : Entreprises clientes abonnées au SaaS.
- `users` : Utilisateurs rattachés à un tenant avec rôles et autorisations spécifiques.
- `brand_profiles` / `brand_products` : Identités de marque, charte et catalogues produits isolés par tenant.
- `social_accounts` : Connexions Meta OAuth des clients avec **chiffrement des tokens d'accès** (jamais exposés au frontend).
- `campaigns` / `content_plans` : Stratégies et plannings marketing.
- `posts` / `post_media` : Brouillons, déclinaisons textuelles et médias générés.
- `approvals` : Traces d'audit des décisions humaines (qui a validé, quand, quelle version).
- `publications` / `analytics` : Logs d'envoi et statistiques de performance.
- `brand_memories` : Espace vectoriel `pgvector` contenant les apprentissages propres à chaque marque.
- `agent_runs` : Journaux d'exécution et traçabilité détaillée de chaque étape agentique.

---

## 🚀 Guide de Démarrage Rapide

### Prérequis
- Docker et Docker Compose
- Python 3.11+
- Git

### 1. Cloner et configurer l'environnement
```bash
# Cloner le dépôt
git clone <url-du-repo>
cd agentic-social-media

# Créer le fichier d'environnement
cp .env.example .env
# Renseigner les variables (DATABASE_URL, LLM_API_KEY, SECRET_KEY, etc.)
```

### 2. Démarrer les bases de données (PostgreSQL + Redis)
```bash
docker compose up -d
```

### 3. Installer les dépendances du Backend
```bash
cd backend
python -m venv venv

# Activation Windows PowerShell :
.\venv\Scripts\Activate.ps1
# Activation Linux / macOS :
# source venv/bin/activate

pip install -r requirements.txt
```

### 4. Lancer le serveur d'API
```bash
uvicorn app.main:app --reload --port 8001
```
- Vérification de l'état : http://localhost:8001/health
- Documentation interactive Swagger : http://localhost:8001/docs

---

## 📌 Règles de Collaboration Git

1. **Branches de fonctionnalités** : Créer une branche par agent ou brique (`feature/agent-strategy`, `feature/agent-visual`, `feature/orchestrator-hitl`).
2. **Revue de code** : Fusion vers `dev` uniquement après revue croisée (Ranim & Emna).
3. **Contrat d'interface strict** : Ne pas modifier unilatéralement `backend/app/state.py` sans concertation préalable.
4. **Sécurité** : Ne **jamais** commiter de fichier `.env`, de tokens Meta ou de clés secrètes.

# FinSwarm — détection de fraude multi-agents

Projet en deux parties :

| Dossier | État | Technologies |
|---|---|---|
| `frontend/` | **Terminé et fonctionnel** | React 18 + TypeScript + Vite |
| `backend/` | **Squelette à compléter** par l'équipe backend | Python FastAPI + PostgreSQL |

Le frontend marche **tout de suite, sans backend**, grâce à un **mode démo** (fausse API dans le navigateur qui imite les 3 agents). Quand le backend est prêt, on change une seule variable.

---

## 1. Lancer le frontend (mode démo)

Prérequis : Node.js 18 ou plus.

```bash
cd frontend
npm install
npm run dev
```

Ouvrir http://localhost:5173

À essayer :
1. **Simulateur** → cliquer sur le scénario « SIM swap » : une notification d'alerte apparaît en bas à droite.
2. **Ouvrir** l'alerte : les 3 agents (détection, comportemental, rapporteur) et le déroulé.
3. Ajouter un commentaire, cliquer sur **Bloquer** : l'alerte passe dans **Historique**.
4. Activer le **trafic automatique** pour générer des transactions en continu.
5. « Réinitialiser la démo » remet les données de départ.

> En mode démo, les « agents » sont de simples règles écrites en TypeScript (`frontend/src/api/mock.ts`). Ce ne sont pas les vrais modèles : ils servent seulement à faire vivre l'interface.

### Pages

| Page | Rôle |
|---|---|
| **Alertes** | Liste minimaliste des transactions à traiter, 4 chiffres clés, recherche, filtres |
| **Détail d'une alerte** | Résultat des 3 agents, rapport, déroulé, décision (Valider / Demander une vérification / Bloquer) |
| **Transactions** | Toutes les transactions avec leur score et leur statut |
| **Simulateur** | Clients, formulaire de transaction, signaux de sécurité, scénarios de fraude, trafic automatique, flux en direct |
| **Historique** | Alertes déjà traitées et décision prise |

---

## 2. Brancher le frontend sur le vrai backend

```bash
cd frontend
cp .env.example .env
# dans .env : VITE_USE_MOCK=false
npm run dev
```

Le serveur Vite redirige `/api` et `/ws` vers `http://localhost:8000` (voir `vite.config.ts`).
Tant qu'une route n'est pas codée, le frontend affiche le message renvoyé par le backend (« Pas encore implémenté… ») avec un bouton « Réessayer ».

---

## 3. Lancer la base et le backend (équipe backend)

### Avec Docker (le plus simple)

```bash
docker compose up -d db        # PostgreSQL avec schema.sql et seed.sql chargés
cd backend
python -m venv .venv
source .venv/bin/activate      # Windows : .venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

Documentation interactive de l'API : http://localhost:8000/docs

### Sans Docker

Créer une base `finswarm` dans PostgreSQL, puis :

```bash
psql -U postgres -d finswarm -f backend/db/schema.sql
psql -U postgres -d finswarm -f backend/db/seed.sql
```

et régler `DATABASE_URL` (voir `backend/.env.example`).

---

## 4. Ce que l'équipe backend doit compléter

Tout est marqué `TODO` dans le code.

| Fichier | À faire |
|---|---|
| `app/api/routes.py` | Les 7 routes REST (seule `/api/health` est faite). Chaque route décrit les requêtes SQL attendues. |
| `app/agents/fraud_detection.py` | Score de fraude : RGTAN (GNN) + Isolation Forest + liens du graphe |
| `app/agents/behavioral.py` | Profil de l'émetteur et écarts (montant, heure, bénéficiaire, signaux, rafale) |
| `app/agents/reporter.py` | Rapport : faits / hypothèses / recommandation |
| `app/pipeline.py` | Enchaînement des agents, création des alertes, événements temps réel |
| `app/realtime.py` | `listen_new_transactions()` : écoute de `NOTIFY new_transaction` |
| `db/seed.sql` | Historique de transactions (90 jours) et fraudes connues |

Déjà prêt : structure FastAPI, CORS, gestion des erreurs 501, WebSocket `/ws/events` et diffusion (`manager.broadcast`), connexion PostgreSQL, schéma SQL complet avec trigger `NOTIFY`, modèles Pydantic du contrat.

---

## 5. Contrat d'API

Les formes JSON exactes sont dans `backend/app/schemas.py`, qui est le miroir de `frontend/src/api/types.ts`. **Le JSON est en camelCase** (les alias Pydantic s'en chargent).

| Méthode | Route | Réponse |
|---|---|---|
| GET | `/api/health` | `Health` |
| GET | `/api/clients` | `Client[]` |
| GET | `/api/transactions?limit=50` | `Transaction[]` (plus récentes d'abord) |
| POST | `/api/transactions` | `Transaction` (corps : `TransactionCreate`) |
| GET | `/api/alerts?status=open\|closed\|all` | `Alert[]` |
| GET | `/api/alerts/{id}` | `AlertDetail` |
| POST | `/api/alerts/{id}/decision` | `AlertDetail` (corps : `{ decision, comment }`) |
| GET | `/api/stats` | `Stats` |
| WS | `/ws/events` | messages `{ type, payload }` |

Événements WebSocket attendus par le frontend :

| `type` | `payload` | Quand |
|---|---|---|
| `transaction.created` | `Transaction` | Transaction insérée |
| `transaction.updated` | `Transaction` | Score calculé, ou décision de l'admin |
| `alert.created` | `Alert` | Score ≥ seuil → affiche la notification |
| `alert.updated` | `Alert` | Agents terminés ou décision prise |

Statuts : transaction `received → approved` (score faible) ou `received → pending_review → approved | blocked`.

---

## 6. Circuit d'une transaction

```
Simulateur ──POST /api/transactions──▶ INSERT transactions ──trigger──▶ NOTIFY new_transaction
                                                                             │
                     ┌───────────────────────────────────────────────────────┘
                     ▼
   pipeline.process_transaction
     1. Agent de détection → score
          < seuil : approved
          ≥ seuil : pending_review + alerte ──WebSocket──▶ notification admin
     2. Agent comportemental → écarts au profil
     3. Agent rapporteur    → faits, hypothèses, recommandation
                                                   ▼
                                   Admin : Valider / Vérifier / Bloquer
```

## Structure

```
finswarm/
├── docker-compose.yml
├── frontend/
│   ├── src/api/        types.ts (contrat), client.ts (HTTP + WebSocket), mock.ts (mode démo)
│   ├── src/pages/      Alerts, AlertDetail, Transactions, Simulator, History
│   ├── src/components/ Layout (barre, notifications), ui (badges, score…)
│   └── src/styles.css
└── backend/
    ├── app/main.py         application FastAPI + WebSocket
    ├── app/api/routes.py   routes REST (TODO)
    ├── app/schemas.py      contrat d'API (Pydantic)
    ├── app/agents/         3 agents (TODO)
    ├── app/pipeline.py     orchestration (TODO)
    ├── app/realtime.py     WebSocket + LISTEN/NOTIFY
    ├── app/db.py           connexion PostgreSQL
    └── db/schema.sql, seed.sql
```

Toutes les données sont fictives. Ne jamais stocker de numéro de carte complet ni de mot de passe en clair.

import os
from pathlib import Path

from dotenv import load_dotenv

# Dossier des agents LangGraph, et leur configuration (base, Ollama, GNN).
# Le backend lit le même fichier agents/.env, pour utiliser la même base que les agents.
AGENTS_DIR = Path(__file__).resolve().parents[2] / "agents"
load_dotenv(AGENTS_DIR / ".env")

# Chaîne de connexion PostgreSQL. Voir backend/.env.example
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/finswarm")

# Origines autorisées à appeler l'API (le serveur de dev Vite par défaut)
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")

# Score à partir duquel une transaction est mise en attente et une alerte est créée
ALERT_THRESHOLD = float(os.getenv("ALERT_THRESHOLD", "0.5"))

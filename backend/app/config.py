import os

# Chaîne de connexion PostgreSQL. Voir backend/.env.example
DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://postgres:postgres@localhost:5432/finswarm")

# Origines autorisées à appeler l'API (le serveur de dev Vite par défaut)
CORS_ORIGINS = os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",")

# Score à partir duquel une transaction est mise en attente et une alerte est créée
ALERT_THRESHOLD = float(os.getenv("ALERT_THRESHOLD", "0.5"))

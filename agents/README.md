# FinSwarm — Supervisor, Compliance et Critic

Depuis la racine du dépôt, exécuter la suite isolée avec Docker Compose.

```sh
docker compose -f agents/compose.test.yml up --build --exit-code-from tests
docker compose -f agents/compose.test.yml down
```

PostgreSQL 16 utilise le schéma du dépôt et des données fictives en mémoire.
Les décisions Groq et les réponses HTTP du GNN sont simulées. Aucune clé requise.
Les tests couvrent les quatre règles simulées, les branches parallèles, les
relances ciblées, les statuts persistés, les références de preuve et une panne.

Le Critic relit la transaction et l’activité du compte dans PostgreSQL.
Il compare les preuves R001 à R004 aux valeurs et seuils attendus, même si
le modèle les valide. Il utilise la même requête d’activité que Compliance.
Une preuve incohérente entraîne une relance ciblée dans la limite prévue.
Le journal conserve la proposition du modèle et la décision après contrôle.

## Intégration

Configurer agents/.env à partir de agents/.env.example. Pour une enquête réelle,
renseigner les paramètres PostgreSQL et Groq et une URL GNN accessible depuis
le conteneur. Remplacer 123 par une transaction existante. Cette commande écrit
dans la base configurée et peut transmettre les éléments du dossier à Groq.

```sh
docker compose run --build --rm agents python agents/src/agent.py 123
```

Avec agents/src dans PYTHONPATH, le backend peut appeler
`from agent import graph` puis `graph.invoke({"target_tx_id": 123})`.
Le résultat contient notamment investigation_id, selected_agents, cycle_count,
critic_feedback et status. Le compteur exclut le premier passage.

Compliance est obligatoire. Le Supervisor peut aussi choisir graph_investigator.
Le Critic relit la dernière preuve de chaque spécialiste. Après deux relances
ou sans cible valide pour une relance vide, le dossier reste pending.
Une exception technique est propagée et le workflow tente de marquer le dossier
failed. Le statut completed indique une vérification terminée, sans préjuger
de la fraude. La génération du rapport final reste à connecter par l’équipe.

## Disponibilité et relances

Seul target_tx_id entre dans une nouvelle enquête. Les anciens résultats
et les demandes de relance ne peuvent pas initialiser le graphe.
Le Supervisor propose le Graph Investigator si GNN_SERVICE_URL est configurée
et si GET /health renvoie status="ok" et model_loaded=true. Le journal
agents_selected indique les spécialistes disponibles et indisponibles.
Une enquête peut donc se terminer avec Compliance seule.

Le Critic revérifie la disponibilité du GNN avant une relance ciblée.
Le journal distingue proposed_retries, rejected_retries et agents_to_retry.
Une demande mixte conserve les cibles valides. Si toutes les cibles sont
refusées, le dossier reste pending sans consommer de cycle supplémentaire.
Une erreur technique pendant une prédiction reste un échec de service.

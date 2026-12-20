"""Orchestration : ce qui se passe quand une transaction arrive — À COMPLÉTER.

Déroulé prévu (le frontend s'attend à ces étapes et à ces événements) :

  1. Charger la transaction depuis PostgreSQL.
  2. FraudDetectionAgent → score.
       - score < ALERT_THRESHOLD : status = 'approved', mettre à jour les soldes,
         diffuser "transaction.updated". Fin.
       - sinon : status = 'pending_review', créer la ligne dans alerts,
         diffuser "transaction.updated" puis "alert.created".
  3. BehavioralAgent → résultat enregistré dans agent_results.
  4. ReporterAgent → rapport enregistré dans reports ; diffuser "alert.updated".
  5. Écrire chaque étape dans audit_events (elles forment le "Déroulé" de l'alerte).

Les diffusions se font avec realtime.manager.broadcast(event_type, modele_pydantic).
"""
from .agents import BehavioralAgent, FraudDetectionAgent, ReporterAgent

fraud_agent = FraudDetectionAgent()
behavioral_agent = BehavioralAgent()
reporter_agent = ReporterAgent()


async def process_transaction(transaction_id: str) -> None:
    """Analyse complète d'une transaction. Appelée par realtime.listen_new_transactions()."""
    # TODO : implémenter les étapes décrites ci-dessus
    raise NotImplementedError("pipeline.process_transaction n'est pas encore implémenté")

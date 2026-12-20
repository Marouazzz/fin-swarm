"""Agent comportemental — À COMPLÉTER.

Rôle : comparer la transaction au comportement habituel de l'émetteur.

À calculer (requêtes SQL sur transactions, beneficiaries, security_events) :
  - montant moyen de l'émetteur sur 90 jours, et l'écart (×N la moyenne) ;
  - heure inhabituelle (ex. nuit) ;
  - bénéficiaire nouveau ou déjà connu (table beneficiaries) ;
  - téléphone / appareil / mot de passe modifiés récemment (security_events ou signaux de la transaction) ;
  - rafale : nombre de transactions de l'émetteur dans les 10 dernières minutes ;
  - part du solde utilisée.

Résultat attendu (AgentResult) :
  agent="behavioral", status="done", score=None,
  summary="Comparé à l'historique de Salma A.",
  findings=[Finding(label="Montant habituel", value="1 320 MAD", severity="info"),
            Finding(label="Écart", value="14× la moyenne", severity="critical"), ...]
"""
from ..schemas import AgentResult
from .base import Agent, InvestigationContext


class BehavioralAgent(Agent):
    name = "behavioral"

    def run(self, ctx: InvestigationContext) -> AgentResult:
        # TODO : calculer le profil de ctx.transaction.sender_id et les écarts
        raise NotImplementedError("BehavioralAgent.run n'est pas encore implémenté")

"""Agent rapporteur — À COMPLÉTER.

Rôle : rédiger le rapport final à partir des résultats des deux autres agents
(ctx.results["fraud_detection"] et ctx.results["behavioral"]).

Règles importantes :
  - séparer les FAITS (constatés dans les données) des HYPOTHÈSES (interprétations) ;
  - ne jamais inventer de preuve absente des résultats ;
  - proposer une action : "block", "request_verification" ou "approve".

Peut être fait par règles (simple, fiable) ou avec un LLM qui reçoit les findings en entrée.

Doit remplir ctx.report (schemas.Report) ET renvoyer un AgentResult :
  agent="reporter", status="done", summary=<la recommandation>, findings=[]
"""
from ..schemas import AgentResult
from .base import Agent, InvestigationContext


class ReporterAgent(Agent):
    name = "reporter"

    def run(self, ctx: InvestigationContext) -> AgentResult:
        # TODO : construire ctx.report = Report(facts=[...], hypotheses=[...], recommendation=..., recommended_action=...)
        raise NotImplementedError("ReporterAgent.run n'est pas encore implémenté")

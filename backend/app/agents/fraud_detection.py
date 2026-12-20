"""Agent de détection de fraude — À COMPLÉTER.

Rôle : donner un score de fraude entre 0 et 1, avec ses raisons.

Pistes prévues dans le projet :
  - RGTAN (GNN) entraîné sur S-FFSD, dépôt https://github.com/AI4Risk/antifraud
    (modèle pré-entraîné : models/rgtan_ckpt.pth, à charger avec map_location="cpu") ;
  - Isolation Forest (scikit-learn) entraîné sur l'historique, comme avis indépendant ;
  - le graphe : le bénéficiaire est-il relié à des transactions is_fraud = true ?

Résultat attendu (AgentResult) :
  agent="fraud_detection", status="done", score=0.91,
  summary="Risque élevé",
  findings=[Finding(label="Graphe", value="Karim B. est relié à 3 transactions frauduleuses", severity="critical"),
            Finding(label="Anomalie", value="Transaction atypique (outlier)", severity="warning")]
"""
from ..schemas import AgentResult
from .base import Agent, InvestigationContext


class FraudDetectionAgent(Agent):
    name = "fraud_detection"

    def __init__(self) -> None:
        # TODO : charger ici les modèles une seule fois (RGTAN, Isolation Forest…)
        pass

    def run(self, ctx: InvestigationContext) -> AgentResult:
        # TODO : calculer le score de ctx.transaction et remplir les findings
        raise NotImplementedError("FraudDetectionAgent.run n'est pas encore implémenté")

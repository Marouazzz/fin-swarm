"""Interface commune aux 3 agents."""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional

from ..schemas import AgentName, AgentResult, Report, Transaction


@dataclass
class InvestigationContext:
    """Ce que les agents partagent pendant l'analyse d'une transaction (le "blackboard").

    Chaque agent lit ce dont il a besoin et ajoute son résultat.
    """

    transaction: Transaction
    results: dict[str, AgentResult] = field(default_factory=dict)
    report: Optional[Report] = None
    extra: dict[str, Any] = field(default_factory=dict)  # données libres (profil, voisins du graphe…)


class Agent(ABC):
    name: AgentName

    @abstractmethod
    def run(self, ctx: InvestigationContext) -> AgentResult:
        """Analyse la transaction de ctx et renvoie un AgentResult (voir schemas.py)."""

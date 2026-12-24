from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


# Define the specialist agents recognized by FinSwarm.
AgentName = Literal[
    "graph_investigator",
    "behavioral_analyst",
    "anomaly_detection",
    "historical_investigator",
    "compliance",
]


# Define the allowed investigation priority levels.
PriorityLevel = Literal[
    "low",
    "medium",
    "high",
    "critical",
]


# Validate the structured decision returned by the Supervisor LLM.
class SupervisorDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    selected_agents: list[AgentName] = Field(
        description="Specialist agents selected for investigation."
    )

    priority: PriorityLevel = Field(
        description="Priority level of the investigation."
    )

    reason: str = Field(
        description="Justification for the agent selection."
    )

# Validate the structured assessment returned by the Critic LLM.
class CriticDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")

    decision: Literal["validated", "reinvestigate"] = Field(
        description="Whether the investigation evidence is sufficient."
    )

    agents_to_retry: list[AgentName] = Field(
        description="Specialists requiring additional investigation."
    )

    missing_evidence: list[str] = Field(
        description="Evidence missing from the investigation."
    )

    contradictions: list[str] = Field(
        description="Detected inconsistencies between findings."
    )

    feedback: str = Field(
        description="Concise justification and feedback for the Supervisor."
    )


# Validate the summary written by the Report LLM.
class ReportNarrative(BaseModel):
    model_config = ConfigDict(extra="forbid")

    executive_summary: str = Field(
        description="Summary of the investigation in 3 to 5 sentences."
    )

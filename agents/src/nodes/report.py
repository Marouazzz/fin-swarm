import json

from prompts.report import REPORT_PROMPT
from tools.audit import log_audit_event
from tools.critic import get_agent_findings
from tools.report import (
    LEVEL_NAMES, assess_risk, build_next_steps, build_open_questions,
    describe_finding, get_rule_ids, remove_currency, save_final_report, summary_issues, template_summary,
)
from tools.supervisor import get_transaction
from utils.llm import get_llm
from utils.schemas import ReportNarrative
from utils.state import InvestigationState


# Ask the LLM to write the summary from facts that are already calculated.
def get_report_narrative(facts: dict) -> ReportNarrative:
    """Write the executive summary using the shared language model."""
    structured_llm = get_llm().with_structured_output(
        ReportNarrative, method="json_schema", strict=True
    )
    return structured_llm.invoke([
        ("system", REPORT_PROMPT),
        ("human", json.dumps(facts, ensure_ascii=False)),
    ])


# Keep the LLM text only if the facts support it.
def write_summary(facts: dict) -> tuple[str, str, list[str]]:
    """Return the summary, its source ("llm" or "template") and any issues."""
    try:
        summary = remove_currency(get_report_narrative(facts).executive_summary.strip())
        issues = summary_issues(summary, facts)
    except Exception as exc:
        # A finished investigation must not be lost because the LLM is down.
        issues = [f"LLM call failed: {type(exc).__name__}"]
    if issues:
        return template_summary(facts), "template", issues
    return summary, "llm", []


def report(state: InvestigationState) -> dict:
    """Build the final report and save it with the risk level."""
    investigation_id = state["investigation_id"]
    impact = state["financial_impact_result"]
    validated = state.get("critic_decision") == "validated"
    transaction = get_transaction(state["target_tx_id"])

    # Keep the latest finding of each selected specialist, as the Critic does.
    findings = {
        f["agent_name"]: f for f in get_agent_findings(investigation_id)
        if f["agent_name"] in state["selected_agents"]
    }

    risk = assess_risk(findings, state.get("gnn_result"), impact, validated)
    contradictions = state.get("contradictions", [])
    open_questions = build_open_questions(state, findings)
    next_steps = build_next_steps(
        risk["level"], get_rule_ids(findings), impact, validated, transaction["source_id"]
    )
    verification_status = "validated" if validated else "unresolved"
    descriptions = {agent: describe_finding(f) for agent, f in findings.items()}

    # The facts are in French, so a small model does not have to translate them.
    facts = {
        "transaction": transaction["tx_id"],
        "montant": transaction["amount"],
        "expediteur": transaction["source_id"],
        "destinataire": transaction["target_id"],
        "niveau_de_risque": LEVEL_NAMES[risk["level"]],
        "facteurs_de_risque": [f["reason"] for f in risk["factors"]],
        "verification": "validée" if validated else "non résolue",
        "constats": list(descriptions.values()),
        "montant_total_expose": impact["total_exposed_amount"],
        "comptes_concernes": impact["affected_account_count"],
        "transactions_liees": impact["related_flow_count"],
        "contradictions": contradictions,
    }
    summary, summary_source, summary_problems = write_summary(facts)

    report_id = save_final_report(investigation_id, {
        "risk_level": risk["level"],
        "financial_impact": impact,
        "contradictions": contradictions,
        "open_questions": open_questions,
        "next_steps": next_steps,
        "report_body": {
            "executive_summary": summary,
            "summary_source": summary_source,
            "verification_status": verification_status,
            "critic_feedback": state.get("critic_feedback", ""),
            "transaction": transaction,
            "risk": risk,
            "findings": [{
                "finding_id": f["finding_id"],
                "agent": f["agent_name"],
                "summary": descriptions[f["agent_name"]],
                "confidence": f["confidence"],
                "evidence": f["evidence_refs"],
            } for f in findings.values()],
            "cycle_count": state.get("cycle_count", 0),
        },
    })

    log_audit_event(
        investigation_id, "report", "report_generated",
        {
            "report_id": report_id,
            "risk_level": risk["level"],
            "risk_score": risk["score"],
            "verification_status": verification_status,
            "summary_source": summary_source,
            "summary_issues": summary_problems,
        },
    )
    return {
        "report_id": report_id,
        "risk_level": risk["level"],
        "report_summary": summary,
        "next_steps": next_steps,
        "open_questions": open_questions,
    }

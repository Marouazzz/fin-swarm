from psycopg import Error
from psycopg.rows import dict_row

from utils.db_pool import get_connection_pool
from utils.exceptions import DatabaseError


# 1. Retrieve specialist findings from the shared Blackboard.
# Only retrieve evidence belonging to the current investigation.
def get_agent_findings(investigation_id: str) -> list[dict]:
    """Fetch all recorded findings for an investigation."""

    query = """
        SELECT finding_id,
               agent_name,
               agent_group,
               summary,
               confidence,
               evidence_refs,
               contradictions
        FROM agent_findings
        WHERE investigation_id = %s
        ORDER BY created_at ASC, finding_id ASC
    """

    try:
        pool = get_connection_pool()

        with pool.connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(query, (investigation_id,))
                return cur.fetchall()

    except Error as e:
        raise DatabaseError(
            "Failed to retrieve agent findings"
        ) from e

# 2. Identify missing evidence from selected specialist agents.
# Support both PostgreSQL findings and the GNN result in LangGraph State.
def check_missing_evidence(
    selected_agents: list[str],
    findings: list[dict],
    gnn_result: dict | None = None
) -> list[str]:
    """Identify specialists that have not provided evidence."""

    # Collect the latest finding from each specialist.
    latest_findings = {}

    for finding in findings:
        latest_findings[finding["agent_name"]] = finding

    missing_agents = []

    for agent in selected_agents:

        # The Graph Investigator currently returns its prediction
        # directly through the LangGraph State.
        if agent == "graph_investigator" and gnn_result:
            if (
                gnn_result.get("fraud_probability") is not None
                and gnn_result.get("predicted_label") is not None
            ):
                continue

        # Check whether the specialist published evidence.
        finding = latest_findings.get(agent)

        if not finding or not finding.get("evidence_refs"):
            missing_agents.append(agent)

    return missing_agents

# 3. Detect logical inconsistencies in specialist findings.
# Different risk assessments are not necessarily contradictions.
def check_contradictions(
    tx_id: int,
    findings: list[dict],
    gnn_result: dict | None = None
) -> list[dict]:
    """Detect inconsistent or invalid investigation evidence."""

    contradictions = []

    # Keep the latest finding from each specialist.
    latest_findings = {}

    for finding in findings:
        latest_findings[finding["agent_name"]] = finding

    # Check evidence consistency.
    for agent, finding in latest_findings.items():

        for evidence in finding.get("evidence_refs") or []:

            if not isinstance(evidence, dict):
                contradictions.append({
                    "agent": agent,
                    "reason": "Invalid evidence format"
                })
                continue

            # Verify that evidence belongs to the target transaction.
            if "tx_id" in evidence and evidence["tx_id"] != tx_id:
                contradictions.append({
                    "agent": agent,
                    "reason": "Evidence belongs to another transaction"
                })

            # Check consistency between compliance status and violations.
            if agent == "compliance":
                is_compliant = evidence.get("is_compliant")
                violations = evidence.get("violations")

                if (
                    not isinstance(is_compliant, bool)
                    or not isinstance(violations, list)
                ):
                    contradictions.append({
                        "agent": agent,
                        "reason": "Invalid compliance evidence"
                    })

                elif is_compliant != (len(violations) == 0):
                    contradictions.append({
                        "agent": agent,
                        "reason": "Compliance status contradicts violations"
                    })

    # Validate the GNN prediction.
    if gnn_result is not None:
        probability = gnn_result.get("fraud_probability")
        label = gnn_result.get("predicted_label")

        # Check probability and binary classification validity.
        if (
            type(probability) not in (int, float)
            or not 0 <= probability <= 1
            or type(label) is not int
            or label not in (0, 1)
        ):
            contradictions.append({
                "agent": "graph_investigator",
                "reason": "Invalid GNN prediction"
            })

        # Check whether the predicted class matches the probability.
        elif (
            (probability > 0.5 and label == 0)
            or (probability < 0.5 and label == 1)
        ):
            contradictions.append({
                "agent": "graph_investigator",
                "reason": "GNN label contradicts fraud probability"
            })

    return contradictions
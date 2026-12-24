from psycopg import Error
from psycopg.rows import dict_row

from config.compliance_rules import (
    MAX_TRANSACTION_AMOUNT, MAX_TRANSACTION_COUNT, MAX_CUMULATIVE_AMOUNT,
    RESTRICTED_ACCOUNTS,
)
from tools.compliance import get_account_activity
from tools.supervisor import get_transaction
from utils.db_pool import get_connection_pool
from utils.exceptions import DatabaseError


def compliance_issues(violations: list, transaction: dict, activity: dict) -> list[str]:
    """Check reported values and omissions against source facts, ignoring prose."""
    limits = {
        "R001": (transaction["amount"], MAX_TRANSACTION_AMOUNT),
        "R002": (activity["transaction_count"], MAX_TRANSACTION_COUNT),
        "R003": (activity["cumulative_amount"], MAX_CUMULATIVE_AMOUNT),
    }
    restricted = [
        account for account in (transaction["source_id"], transaction["target_id"])
        if account in RESTRICTED_ACCOUNTS
    ]
    issues = []
    seen = set()
    for item in violations:
        if not isinstance(item, dict) or not isinstance(item.get("rule_id"), str):
            issues.append("Malformed compliance violation")
            continue
        rule = item["rule_id"]
        if rule == "R004":
            account = item.get("account_id")
            if account in restricted:
                restricted.remove(account)
            else:
                issues.append("R004: unexpected or duplicate restricted account")
        elif rule not in limits:
            issues.append("Unknown compliance rule")
        elif rule in seen:
            issues.append(f"{rule}: duplicate violation")
        else:
            seen.add(rule)
            actual, threshold = limits[rule]
            if actual <= threshold:
                issues.append(f"{rule}: unexpected violation ({actual} <= {threshold})")
            elif item.get("threshold") != threshold or item.get("actual_value") != actual:
                issues.append(f"{rule}: expected actual_value={actual}, threshold={threshold}")

    for rule, (actual, threshold) in limits.items():
        if actual > threshold and rule not in seen:
            issues.append(f"{rule}: missing violation ({actual} > {threshold})")
    if restricted:
        issues.append("R004: missing restricted account violation")
    return issues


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
    latest_findings: dict[str, dict],
    gnn_result: dict | None = None
) -> list[str]:
    """Identify specialists that have not provided evidence."""

    missing_agents = []

    for agent in selected_agents:

        # The Graph Investigator currently returns its prediction
        # directly through the LangGraph State.
        if agent == "graph_investigator" and isinstance(gnn_result, dict):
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
    latest_findings: dict[str, dict],
    gnn_result: dict | None = None
) -> list[dict]:
    """Detect inconsistent or invalid investigation evidence."""

    contradictions = []

    # Check evidence consistency.
    for agent, finding in latest_findings.items():

        refs = finding.get("evidence_refs")
        if not isinstance(refs, list):
            contradictions.append({"agent": agent, "reason": "Invalid evidence list"})
            continue
        if agent == "compliance" and refs:
            if len(refs) != 1:
                contradictions.append({"agent": agent, "reason": "Expected one compliance record"})
                continue
            transaction = get_transaction(tx_id)
            activity = get_account_activity(transaction["source_id"], transaction["time_step"])
        for evidence in refs:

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
                    type(evidence.get("tx_id")) is not int
                    or not isinstance(is_compliant, bool)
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

                if isinstance(violations, list) and evidence.get("tx_id") == tx_id:
                    contradictions.extend(
                        {"agent": agent, "reason": reason}
                        for reason in compliance_issues(violations, transaction, activity)
                    )

    # Validate the GNN prediction.
    if gnn_result is not None and not isinstance(gnn_result, dict):
        contradictions.append({
            "agent": "graph_investigator",
            "reason": "Expected a JSON object for the GNN prediction"
        })
    elif gnn_result is not None:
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

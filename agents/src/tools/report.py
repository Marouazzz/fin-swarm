import json
import re
import unicodedata

from psycopg import Error
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from config.compliance_rules import MAX_TRANSACTION_AMOUNT
from config.risk_rules import (
    EXTREME_AMOUNT_MULTIPLE, EXTREME_AMOUNT_POINTS,
    BEHAVIOR_POINTS, GNN_POINTS, HISTORICAL_FRAUD_RATIO, HISTORICAL_POINTS,
    MIN_HISTORICAL_CASES, NOVELTY_FLAGS, NOVELTY_POINTS, RECEIVER_FRAUD_POINTS,
    RISK_LEVELS, RULE_POINTS, SENDER_FRAUD_POINTS, UNRESOLVED_MINIMUM_LEVEL,
)
from utils.db_pool import get_connection_pool
from utils.exceptions import DatabaseError

LEVEL_ORDER = ("low", "medium", "high", "critical")

# French texts of the report. The database keeps the English codes.
LEVEL_NAMES = {"low": "faible", "medium": "moyen", "high": "élevé", "critical": "critique"}
RULE_NAMES = {
    "R001": "montant de la transaction trop élevé",
    "R002": "trop de transactions sur la période",
    "R003": "montant cumulé trop élevé",
    "R004": "compte sous restriction",
}
FLAG_NAMES = {
    "is_amount_spike": "montant inhabituel",
    "is_velocity_burst": "transactions très rapprochées",
    "is_new_target": "nouveau destinataire",
    "is_new_location": "nouveau lieu",
    "is_new_type": "nouveau type de transaction",
}
AGENT_NAMES = {
    "graph_investigator": "analyse des liens (GNN)",
    "behavioral_analyst": "analyse du comportement",
    "historical_investigator": "recherche de cas similaires",
    "compliance": "contrôle des règles",
}


def first_evidence(findings: dict[str, dict], agent: str) -> dict:
    """Return an agent's evidence record, or {} when missing or malformed."""
    refs = (findings.get(agent) or {}).get("evidence_refs")
    if isinstance(refs, list) and refs and isinstance(refs[0], dict):
        return refs[0]
    return {}


def get_rule_ids(findings: dict[str, dict]) -> list[str]:
    """List the compliance rules violated, without duplicates."""
    violations = first_evidence(findings, "compliance").get("violations")
    if not isinstance(violations, list):
        return []
    return sorted({
        v["rule_id"] for v in violations
        if isinstance(v, dict) and v.get("rule_id") in RULE_POINTS
    })


# 1. Calculate the risk level from the evidence. No LLM is involved.
def assess_risk(findings: dict[str, dict], gnn_result: dict | None,
                impact: dict, validated: bool) -> dict:
    """Score the investigation and list the factors behind the score."""
    factors = []

    def add(source, points, reason):
        factors.append({"source": source, "points": points, "reason": reason})

    # The Critic clears malformed predictions, so use its version of the result.
    if gnn_result is not None:
        probability = gnn_result["fraud_probability"]
        for minimum, points in GNN_POINTS:
            if probability >= minimum:
                add("graph_investigator", points, f"Probabilité de fraude selon le GNN : {probability}")
                break

    for rule in get_rule_ids(findings):
        add("compliance", RULE_POINTS[rule], f"Règle {rule} dépassée : {RULE_NAMES[rule]}")
    amount = impact["breakdown"]["target_transaction"]
    if amount > EXTREME_AMOUNT_MULTIPLE * MAX_TRANSACTION_AMOUNT:
        add("financial_impact", EXTREME_AMOUNT_POINTS,
            f"Montant extrême : plus de {EXTREME_AMOUNT_MULTIPLE} fois la limite")

    flags = first_evidence(findings, "behavioral_analyst").get("flags") or []
    for flag, points in BEHAVIOR_POINTS.items():
        if flag in flags:
            add("behavioral_analyst", points, f"Comportement : {FLAG_NAMES[flag]}")
    if NOVELTY_FLAGS.issubset(flags):
        add("behavioral_analyst", NOVELTY_POINTS,
            "Destinataire, lieu et type de transaction nouveaux pour cet expéditeur")

    history = first_evidence(findings, "historical_investigator")
    cases = history.get("total_similar_cases", 0)
    fraud = history.get("confirmed_fraud_count", 0)
    if cases >= MIN_HISTORICAL_CASES and fraud / cases >= HISTORICAL_FRAUD_RATIO:
        add("historical_investigator", HISTORICAL_POINTS,
            f"{fraud} cas similaires sur {cases} étaient des fraudes confirmées")

    linked = impact["confirmed_fraud"]
    if linked["sender_tx_count"]:
        add("financial_impact", SENDER_FRAUD_POINTS,
            f"L'expéditeur a {linked['sender_tx_count']} autre(s) fraude(s) confirmée(s) sur la période")
    if linked["receiver_tx_count"]:
        add("financial_impact", RECEIVER_FRAUD_POINTS,
            f"Le destinataire a reçu {linked['receiver_tx_count']} fraude(s) confirmée(s) d'autres expéditeurs sur la période")

    score = sum(f["points"] for f in factors)
    level = next(name for minimum, name in RISK_LEVELS if score >= minimum)

    if not validated:
        level = max(level, UNRESOLVED_MINIMUM_LEVEL, key=LEVEL_ORDER.index)

    return {"level": level, "score": score, "factors": factors}


# 2. List what the investigation could not answer.
def build_open_questions(state: dict, findings: dict[str, dict]) -> list[str]:
    """Collect unresolved evidence and the specialists that did not run."""
    questions = [f"Preuve manquante : {item}" for item in state.get("missing_evidence", [])]
    questions += [f"Contradiction non résolue : {item}" for item in state.get("contradictions", [])]

    if state.get("critic_decision") != "validated" and not questions:
        questions.append(f"Le critique n'a pas validé les preuves : {state.get('critic_feedback', '')}")

    if "graph_investigator" not in state.get("available_agents", []):
        questions.append("Le service GNN était indisponible : les liens entre comptes n'ont pas été analysés.")
    for agent in ("graph_investigator", "behavioral_analyst", "historical_investigator"):
        if agent in state.get("available_agents", []) and agent not in state["selected_agents"]:
            questions.append(f"Étape non réalisée : {AGENT_NAMES[agent]}.")

    history = first_evidence(findings, "historical_investigator")
    if history and history.get("total_similar_cases") == 0:
        questions.append("Aucun cas similaire trouvé pour comparer.")
    return questions


# 3. Recommend actions from fixed rules, so they are the same for equal evidence.
def build_next_steps(risk_level: str, rule_ids: list[str], impact: dict,
                     validated: bool, target_account_id: str) -> list[str]:
    """Return the recommended actions for the analyst."""
    steps = []
    if not validated:
        steps.append("Vérifier manuellement les questions ouvertes avant d'utiliser ce rapport.")

    steps.append({
        "low": "Aucune action immédiate. Garder la transaction sous surveillance normale.",
        "medium": f"Faire vérifier la transaction et l'activité récente du compte {target_account_id} par un analyste.",
        "high": f"Transmettre à l'équipe fraude et envisager un blocage temporaire du compte {target_account_id}.",
        "critical": f"Transmettre immédiatement à l'équipe fraude et demander le blocage du compte {target_account_id}.",
    }[risk_level])

    if "R004" in rule_ids:
        steps.append("Confirmer le compte sous restriction avec l'équipe conformité.")
    if impact["confirmed_fraud"]["sender_tx_count"] or impact["confirmed_fraud"]["receiver_tx_count"]:
        steps.append("Examiner les transactions liées déjà confirmées comme fraudes.")
    if risk_level in ("high", "critical") and impact["affected_account_count"] > 2:
        steps.append(f"Vérifier l'activité des {impact['affected_account_count']} comptes concernés.")
    return steps


# 4. Describe the specialist findings in French, from their evidence.
def describe_finding(finding: dict) -> str:
    """Return a French sentence, or the original summary if the evidence is unusual."""
    agent = finding["agent_name"]
    evidence = first_evidence({agent: finding}, agent)
    try:
        if agent == "compliance":
            rules = get_rule_ids({agent: finding})
            if not rules:
                return "Aucune règle de conformité dépassée."
            return "Règles de conformité dépassées : " + "; ".join(
                f"{rule} ({RULE_NAMES[rule]})" for rule in rules
            ) + "."
        if agent == "graph_investigator":
            return (
                f"Probabilité de fraude selon le GNN : {evidence['fraud_probability']}. "
                f"{evidence['neighbor_count']} transaction(s) voisine(s) analysée(s), "
                f"dont {evidence['fraud_neighbor_count']} fraude(s) confirmée(s)."
            )
        if agent == "behavioral_analyst":
            flags = ", ".join(FLAG_NAMES[flag] for flag in evidence["flags"])
            return (
                f"Montant de {evidence['current_amount']} pour une moyenne habituelle de "
                f"{evidence['average_amount']}. Signaux : {flags or 'aucun'}."
            )
        if agent == "historical_investigator":
            return (
                f"{evidence['total_similar_cases']} cas similaire(s) trouvé(s) : "
                f"{evidence['confirmed_fraud_count']} fraude(s) confirmée(s), "
                f"{evidence['legitimate_count']} légitime(s), "
                f"{evidence['false_positive_count']} fausse(s) alerte(s)."
            )
    except (KeyError, TypeError):
        pass
    return finding["summary"]


# 5. Write a summary without the LLM, used when its text cannot be trusted.
def template_summary(facts: dict) -> str:
    """Summarize the facts with fixed sentences."""
    reasons = "; ".join(facts["facteurs_de_risque"]) or "aucun facteur de risque détecté"
    status = (
        "Les preuves ont été validées."
        if facts["verification"] == "validée"
        else "Les preuves ne sont pas entièrement vérifiées."
    )
    return (
        f"La transaction {facts['transaction']} de {facts['montant']}, envoyée par "
        f"{facts['expediteur']} à {facts['destinataire']}, présente un risque "
        f"{facts['niveau_de_risque']}. Raisons : {reasons}. "
        f"Le montant total exposé est de {facts['montant_total_expose']}, pour "
        f"{facts['comptes_concernes']} compte(s) concerné(s). {status}"
    )


def plain_text(text: str) -> str:
    """Lowercase and remove accents, to compare words safely."""
    decomposed = unicodedata.normalize("NFD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


def parse_number(token: str) -> tuple[float, int] | None:
    """Read 12000.5, 12,000.5 or the French 12000,5. Return the value and its decimals."""
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", token):
        token = token.replace(",", "")
    elif re.fullmatch(r"\d+,\d+", token):
        token = token.replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+,\d+", token):
        token = token.replace(".", "").replace(",", ".")
    elif not re.fullmatch(r"\d+(\.\d+)?", token):
        return None
    return float(token), len(token.partition(".")[2])


def remove_currency(summary: str) -> str:
    """Remove a currency added by the LLM. The dataset does not define one."""
    unit = r"(?:[€$£]|(?:euros?|dollars?|EUR|USD|MAD)\b)"
    summary = re.sub(rf"(?<=\d)\s*{unit}", "", summary, flags=re.IGNORECASE)
    return re.sub(r"[€$£]\s*(?=\d)", "", summary)


# 6. Check the LLM text against the facts before saving it.
def summary_issues(summary: str, facts: dict) -> list[str]:
    """Find numbers, identifiers or risk levels that the facts do not support."""
    if not summary.strip():
        return ["Empty summary"]

    pattern = r"[A-Za-z_]*\d+(?:[.,]\d+)*"
    source_tokens = re.findall(pattern, json.dumps(facts))
    identifiers = {t for t in source_tokens if not t[0].isdigit()}
    numbers = {float(t) for t in source_tokens if re.fullmatch(r"\d+(\.\d+)?", t)}

    # French writes 12 000: join the digit groups before reading the numbers.
    joined = re.sub(
        r"(?<!\w)\d{1,3}(?:[ \u00a0\u202f]\d{3})+(?!\d)",
        lambda m: re.sub(r"\s", "", m.group()), summary,
    )

    issues = []
    for token in re.findall(pattern, joined):
        if not token[0].isdigit():
            if token not in identifiers:
                issues.append(f"Unknown identifier {token}")
            continue
        parsed = parse_number(token)
        # Accept a rounded value, and a probability written as a percentage.
        if parsed is None or not any(
            round(n, parsed[1]) == parsed[0]
            or (0 <= n <= 1 and round(n * 100, parsed[1]) == parsed[0])
            for n in numbers
        ):
            issues.append(f"Unsupported number {token}")

    text = plain_text(summary)
    level = plain_text(facts["niveau_de_risque"])
    names = "|".join(plain_text(name) for name in LEVEL_NAMES.values())
    stated = set(re.findall(rf"\b(?:risque|niveau)\s*:?\s*(?:\w+\s+){{0,3}}?({names})", text))
    stated |= set(re.findall(rf"\b({names})\s+risque", text))
    if level not in stated:
        issues.append("Risk level not stated")
    if stated - {level}:
        issues.append("Different risk level stated")
    return issues


# 7. Save the report and the risk level together, or not at all.
def save_final_report(investigation_id: str, report: dict) -> int:
    """Insert the final_reports row and update investigations.risk_level."""
    report_query = """
        INSERT INTO final_reports (
            investigation_id, risk_assessment, financial_impact,
            contradictions, open_questions, next_steps, report_body
        )
        SELECT investigation_id, %s, %s, %s, %s, %s, %s
        FROM investigations
        WHERE investigation_id = %s AND status = 'running'
        ON CONFLICT (investigation_id) DO UPDATE
        SET risk_assessment = EXCLUDED.risk_assessment,
            financial_impact = EXCLUDED.financial_impact,
            contradictions = EXCLUDED.contradictions,
            open_questions = EXCLUDED.open_questions,
            next_steps = EXCLUDED.next_steps,
            report_body = EXCLUDED.report_body,
            created_at = NOW()
        RETURNING report_id
    """
    risk_query = "UPDATE investigations SET risk_level = %s WHERE investigation_id = %s"

    try:
        # The connection block is one transaction: an error rolls back both queries.
        with get_connection_pool().connection() as conn:
            with conn.cursor(row_factory=dict_row) as cur:
                cur.execute(report_query, (
                    report["risk_level"],
                    Jsonb(report["financial_impact"]),
                    Jsonb(report["contradictions"]),
                    Jsonb(report["open_questions"]),
                    "\n".join(report["next_steps"]),
                    Jsonb(report["report_body"]),
                    investigation_id,
                ))
                row = cur.fetchone()
                if row is None:
                    raise DatabaseError("No matching active investigation found")
                cur.execute(risk_query, (report["risk_level"], investigation_id))
                return row["report_id"]
    except Error as e:
        raise DatabaseError("Failed to save final report") from e

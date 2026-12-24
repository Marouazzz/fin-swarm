from functools import wraps

from nodes.behavioral_analyst import behavioral_analyst
from nodes.compliance import compliance
from nodes.critic import critic
from nodes.finalize import finalize, unresolved
from nodes.financial_impact import financial_impact
from nodes.graph_investigator import graph_investigator
from nodes.historical_investigator import historical_investigator
from nodes.initialize import initialize_investigation
from nodes.report import report
from nodes.supervisor import supervisor
from tools.audit import record_failure
from tools.report import LEVEL_NAMES
from workflow import build_graph


def tracked(node):
    """Keep the original exception visible to callers after recording failure."""

    # @wraps assigns  the wrapped function its original name and docstring instead of the decorator's (The default)
    @wraps(node)
    def run(state):
        try:
            return node(state)
        except Exception as exc:
            record_failure(state["investigation_id"], node.__name__, exc)
            raise

    return run


graph = build_graph(
    initialize_investigation=initialize_investigation,
    supervisor=tracked(supervisor),
    graph_investigator=tracked(graph_investigator),
    behavioral_analyst=tracked(behavioral_analyst),
    historical_investigator=tracked(historical_investigator),
    compliance=tracked(compliance),
    critic=tracked(critic),
    financial_impact=tracked(financial_impact),
    report=tracked(report),
    finalize=tracked(finalize),
    unresolved=tracked(unresolved),
)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Investigate a transaction")
    parser.add_argument("tx_id", type=int, nargs="?")
    args = parser.parse_args()
    if args.tx_id is None:
        parser.print_help()
        raise SystemExit(0)
    result = graph.invoke({"target_tx_id": args.tx_id})
    print(result["investigation_id"], result["status"])
    print("Niveau de risque :", LEVEL_NAMES[result["risk_level"]])
    print("Montant total exposé :", result["financial_impact_result"]["total_exposed_amount"])
    print("\nRésumé :\n" + result["report_summary"])
    for title, items in (("Actions conseillées", result["next_steps"]),
                         ("Points non vérifiés", result["open_questions"])):
        if items:
            print(f"\n{title} :")
            for item in items:
                print("-", item)

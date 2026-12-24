import unittest
from unittest.mock import Mock

from config.workflow import MAX_CYCLES
from workflow import build_graph


class WorkflowTests(unittest.TestCase):
    def run_case(self, agents, decisions):
        initialize = Mock(return_value={"cycle_count": 0})
        gnn = Mock(return_value={"gnn_result": {"score": 0.4}})
        compliance = Mock(return_value={"compliance_finding_id": 7})
        critic = Mock(side_effect=decisions)
        financial_impact = Mock(return_value={"financial_impact_result": {"total_exposed_amount": 5}})
        report = Mock(return_value={"report_id": 1, "risk_level": "low"})

        def supervisor(state):
            retry = state.get("agents_to_retry")
            return {"agents_to_run": retry or agents,
                    "cycle_count": state["cycle_count"] + int(bool(retry))}

        graph = build_graph(
            initialize_investigation=initialize, supervisor=supervisor,
            graph_investigator=gnn, behavioral_analyst=Mock(return_value={}),
            historical_investigator=Mock(return_value={}), compliance=compliance, critic=critic,
            financial_impact=financial_impact, report=report,
            finalize=lambda state: {"status": "completed"},
            unresolved=lambda state: {"status": "pending"},
        )
        result = graph.invoke({"target_tx_id": 1})
        initialize.assert_called_once()
        self.assertEqual(critic.call_count, len(decisions))
        # Both agents run exactly once, whatever the outcome and number of retries.
        financial_impact.assert_called_once()
        report.assert_called_once()
        self.assertEqual(report.call_args.args[0]["financial_impact_result"], {"total_exposed_amount": 5})
        return result, gnn, compliance, critic

    def test_parallel_then_targeted_retry(self):
        result, gnn, compliance, critic = self.run_case(
            ["graph_investigator", "compliance"],
            [{"critic_decision": "reinvestigate", "agents_to_retry": ["compliance"]},
             {"critic_decision": "validated"}],
        )
        first = critic.call_args_list[0].args[0]
        self.assertEqual(first["gnn_result"], {"score": 0.4})
        self.assertEqual(first["compliance_finding_id"], 7)
        gnn.assert_called_once()
        self.assertEqual(compliance.call_count, 2)
        self.assertEqual(result["status"], "completed")

    def test_retry_limit(self):
        retry = {"critic_decision": "reinvestigate", "agents_to_retry": ["compliance"]}
        result, gnn, _, _ = self.run_case(["compliance"], [retry] * (MAX_CYCLES + 1))
        gnn.assert_not_called()
        self.assertEqual(result["status"], "pending")
        self.assertEqual(result["cycle_count"], MAX_CYCLES)

    def test_no_retry_target(self):
        result, _, compliance, _ = self.run_case(
            ["graph_investigator"], [{"critic_decision": "reinvestigate"}]
        )
        compliance.assert_not_called()
        self.assertEqual(result["status"], "pending")

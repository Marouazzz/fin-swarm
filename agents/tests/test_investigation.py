"""Run against an empty disposable PostgreSQL database with db/schema.sql."""
import os
import unittest
from unittest.mock import patch


@unittest.skipUnless(os.getenv("FINSWARM_TEST_URL"), "requires a disposable database")
class InvestigationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        os.environ["DATABASE_URL"] = os.environ["FINSWARM_TEST_URL"]
        from utils.db_pool import get_connection_pool, URL
        if URL != os.environ["FINSWARM_TEST_URL"]:
            raise RuntimeError("Unexpected test database")
        cls.pool = get_connection_pool()
        with cls.pool.connection() as db:
            db.execute("""INSERT INTO accounts (account_id, account_type)
                          VALUES ('qa_sender','source'), ('T1001','target'), ('qa_target','target')""")
            cls.tx = db.execute("""INSERT INTO transactions
                (time_step,source_id,target_id,amount,location,tx_type)
                VALUES (1,'qa_sender','qa_target',1900,'qa','transfer')
                RETURNING tx_id""").fetchone()[0]
            db.execute("""INSERT INTO transactions
                (time_step,source_id,target_id,amount,location,tx_type)
                SELECT i,'qa_sender','T1001',2001,'qa','transfer' FROM generate_series(101,116) i""")
            cls.high = db.execute("SELECT tx_id FROM transactions WHERE time_step=116").fetchone()[0]

    def run_flow(self, predictions=None, retry=False, *, initial=None, reviews=None,
                 healthy=True, retry_healthy=True):
        from agent import graph
        from utils.schemas import SupervisorDecision, CriticDecision
        selection = SupervisorDecision(selected_agents=["graph_investigator"] if predictions else [],
                                       reason="test", priority="high")
        review = CriticDecision(decision="reinvestigate" if retry else "validated",
                                feedback="test", agents_to_retry=[], missing_evidence=[], contradictions=[])
        with (
             patch("nodes.supervisor.check_gnn_health", return_value=healthy),
             patch("nodes.critic.check_gnn_health", return_value=retry_healthy),
             patch("nodes.supervisor.get_supervisor_decision", return_value=selection) as planner,
             patch("nodes.critic.get_critic_decision", return_value=review, side_effect=reviews),
             patch("nodes.graph_investigator.call_gnn_service", side_effect=predictions or []) as gnn,
             patch("nodes.report.get_report_narrative", side_effect=RuntimeError("no LLM in tests")),
        ):
            result = graph.invoke({**(initial or {}), "target_tx_id": self.high if predictions else self.tx})
            planner.assert_called_once()
            if not healthy:
                gnn.assert_not_called()
        with self.pool.connection() as db:
            key = (result["investigation_id"],)
            status, cycles, closed = db.execute("""SELECT status, cycle_count, completed_at IS NOT NULL
                FROM investigations WHERE investigation_id=%s""", key).fetchone()
            self.assertEqual((status, cycles, closed),
                             (result["status"], result["cycle_count"], result["status"] == "completed"))
            events = db.execute("""SELECT action, details FROM audit_events
                WHERE investigation_id=%s AND actor NOT IN ('financial_impact', 'report')
                ORDER BY event_id""", key).fetchall()
            self.assertEqual(events[0][0], "investigation_created")
            self.assertEqual(events[-2][1]["finding_ids"], [result["compliance_finding_id"]])
            self.assertEqual(events[-2][1]["feedback"], result["critic_feedback"])
            self.assertEqual(events[-2][1]["proposed_feedback"], "test")
        self.events = events
        return result

    def test_limit_is_inclusive(self):
        result = self.run_flow()
        self.assertTrue(result["compliance_result"]["is_compliant"])
        self.assertIn("no configured rule violations", result["critic_feedback"])
        self.assertEqual(result["status"], "completed")

    def test_no_target(self):
        self.assertEqual(self.run_flow(retry=True)["status"], "pending")

    def test_contradiction_then_recovery(self):
        result = self.run_flow([{"fraud_probability": .9, "predicted_label": i} for i in (0, 1)])
        self.assertEqual((result["status"], result["cycle_count"]), ("completed", 1))
        self.assertEqual({v["rule_id"] for v in result["compliance_result"]["violations"]},
                         {"R001", "R002", "R003", "R004"})

    def test_missing_evidence(self):
        from config.workflow import MAX_CYCLES
        result = self.run_flow([{}] * (MAX_CYCLES + 1))
        self.assertEqual((result["status"], result["cycle_count"]), ("pending", MAX_CYCLES))

    def test_feedback_uses_distinct_verified_values(self):
        result = self.run_flow([{"fraud_probability": .2, "predicted_label": 0}])
        feedback = result["critic_feedback"]
        self.assertIn(f"finding #{result['compliance_finding_id']}", feedback)
        self.assertIn("R001 transaction amount 2001.0 > 1900.0", feedback)
        self.assertIn("R002 transaction count 16 > 15", feedback)
        self.assertIn("R003 cumulative amount 32016.0 > 3640.0", feedback)
        self.assertIn("R004 restricted account T1001", feedback)
        self.assertIn("GNN fraud probability: 0.2", feedback)

    def test_service_failure(self):
        with self.assertRaises(TimeoutError):
            self.run_flow([TimeoutError("private service details")])
        with self.pool.connection() as db:
            row = db.execute("""SELECT status, details FROM investigations
                JOIN audit_events USING (investigation_id)
                WHERE target_tx_id=%s AND action='investigation_failed'""", (self.high,)).fetchone()
            self.assertEqual(row, ("failed", {"error_type": "TimeoutError"}))

    def test_missing_amount_violation_retries_only_compliance(self):
        from tools.compliance import evaluate_compliance

        valid = evaluate_compliance(self.high)
        invalid = dict(valid, violations=[v for v in valid["violations"] if v["rule_id"] != "R001"],
                       violation_count=valid["violation_count"] - 1)
        # One GNN response only. A second call would fail the test.
        with patch("nodes.compliance.evaluate_compliance", side_effect=[invalid, valid]):
            result = self.run_flow([{"fraud_probability": .2, "predicted_label": 0}])
        self.assertEqual((result["status"], result["cycle_count"]), ("completed", 1))
        with self.pool.connection() as db:
            event, = db.execute("""SELECT details FROM audit_events
                WHERE investigation_id=%s AND action='reinvestigation_requested'""",
                (result["investigation_id"],)).fetchone()
        self.assertEqual(event["proposed_decision"], "validated")
        self.assertEqual(event["agents_to_retry"], ["compliance"])
        self.assertIn("R001: missing violation", event["feedback"])

    def test_persistent_false_violation_stays_pending(self):
        from config.workflow import MAX_CYCLES

        invalid = dict(tx_id=self.tx, is_compliant=False, violation_count=1,
                       violations=[dict(rule_id="R001", actual_value=1900, threshold=1900)])
        with patch("nodes.compliance.evaluate_compliance", return_value=invalid):
            result = self.run_flow()
        self.assertEqual((result["status"], result["cycle_count"]), ("pending", MAX_CYCLES))
        self.assertIn("R001: unexpected violation", result["critic_feedback"])

    def test_old_state_cannot_skip_initial_selection(self):
        result = self.run_flow(initial=dict(
            investigation_id="old", critic_decision="reinvestigate", cycle_count=2,
            agents_to_retry=["graph_investigator"], selected_agents=["graph_investigator"],
            status="failed", gnn_result={"predicted_label": 1},
        ))
        self.assertEqual(result["selected_agents"], ["compliance"])
        self.assertEqual(result["cycle_count"], 0)
        self.assertIsNone(result["gnn_result"])
        self.assertNotEqual(result["investigation_id"], "old")

    def test_offline_gnn_is_excluded_even_if_proposed(self):
        result = self.run_flow(predictions=[{}], healthy=False)
        self.assertEqual(result["available_agents"], ["compliance"])
        self.assertEqual(result["selected_agents"], ["compliance"])
        self.assertEqual(self.events[1][1]["unavailable_agents"], ["graph_investigator"])

    def review(self, *targets):
        from utils.schemas import CriticDecision
        return CriticDecision(decision="reinvestigate" if targets else "validated",
                              feedback="test", agents_to_retry=list(targets),
                              missing_evidence=[], contradictions=[])

    def test_rejected_only_is_pending(self):
        result = self.run_flow(reviews=[self.review("behavioral_analyst", "graph_investigator")])
        self.assertEqual((result["status"], result["cycle_count"]), ("pending", 0))
        self.assertEqual(result["agents_to_retry"], [])
        self.assertEqual(self.events[-2][1]["rejected_retries"],
                         ["behavioral_analyst", "graph_investigator"])

    def test_mixed_retry_is_filtered_and_audited(self):
        result = self.run_flow(reviews=[self.review("behavioral_analyst", "compliance"),
                                        self.review()])
        self.assertEqual((result["status"], result["cycle_count"]), ("completed", 1))
        retry = self.events[2][1]
        self.assertEqual(retry["agents_to_retry"], ["compliance"])
        self.assertEqual(retry["rejected_retries"], ["behavioral_analyst"])

    def test_gnn_goes_offline_before_retry(self):
        result = self.run_flow(predictions=[{}], retry_healthy=False)
        self.assertEqual((result["status"], result["cycle_count"]), ("pending", 0))
        self.assertEqual(self.events[-2][1]["available_agents"], ["compliance"])
        self.assertEqual(self.events[-2][1]["rejected_retries"], ["graph_investigator"])

    def test_malformed_gnn_response_recovers_with_targeted_retry(self):
        valid = {"fraud_probability": 0.2, "predicted_label": 0}
        for payload in ([], [1], "invalid", 42, {"fraud_probability": "bad", "predicted_label": 0}):
            with self.subTest(payload=payload):
                result = self.run_flow(predictions=[payload, valid])
                self.assertEqual((result["status"], result["cycle_count"]), ("completed", 1))
                self.assertEqual(result["gnn_result"], valid)
                retry = self.events[2][1]
                self.assertEqual(retry["agents_to_retry"], ["graph_investigator"])
                self.assertIsNone(retry["gnn_result"])
                self.assertTrue(retry["contradictions"])
                self.assertEqual(retry["finding_ids"], [result["compliance_finding_id"]])

    def test_repeated_malformed_gnn_response_stays_pending(self):
        from config.workflow import MAX_CYCLES
        result = self.run_flow(predictions=[[1]] * (MAX_CYCLES + 1))
        self.assertEqual((result["status"], result["cycle_count"]), ("pending", MAX_CYCLES))
        self.assertIsNone(result["gnn_result"])

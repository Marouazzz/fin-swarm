import unittest
from unittest.mock import patch


class SupervisorTests(unittest.TestCase):
    def check_amount(self, amount, exceeded, priority="low", reason=None):
        from nodes.supervisor import supervisor
        from utils.schemas import SupervisorDecision

        tx = dict(source_id="qa", amount=amount, location="L", tx_type="TP", label=0)
        proposal = SupervisorDecision(selected_agents=["compliance"], priority=priority,
                                      reason=reason or ("Routine transaction" if priority == "low" else "Review excess"))
        with patch("nodes.supervisor.check_gnn_health", return_value=False), \
             patch("nodes.supervisor.get_transaction", return_value=tx), \
             patch("nodes.supervisor.get_supervisor_decision", return_value=proposal) as model, \
             patch("nodes.supervisor.log_audit_event") as audit:
            result = supervisor({"target_tx_id": 1, "investigation_id": "qa"})
        context = model.call_args.args[0]
        event = audit.call_args.args[-1]
        self.assertNotIn("label", context)
        self.assertEqual(context["R001"], event["R001"])
        self.assertEqual(context["R001"]["exceeded"], exceeded)
        self.assertEqual(result["reason"], event["reason"])
        self.assertEqual(event["proposed_reason"], proposal.reason)
        self.assertEqual(result["priority"], priority)
        self.assertEqual(result["selected_agents"], ["compliance"])
        if exceeded:
            self.assertIn("R001", result["reason"])
            self.assertNotIn("Routine", result["reason"])
        else:
            self.assertEqual(result["reason"], proposal.reason)
        return result["reason"]

    def test_amount_explained_once(self):
        for prefix in ("", "R001 "):
            reason = self.check_amount(800000, True, "critical",
                                       prefix + "Amount 800000 exceeds 1900.")
            self.assertEqual(reason.count("800000"), 1)
            self.assertEqual(reason.count("1900"), 1)
            self.assertEqual(reason.count("R001"), 1)

    def test_small_amount(self):
        self.check_amount(13.74, False)

    def test_run_all_agents_setting(self):
        from nodes.supervisor import supervisor
        from utils.schemas import SupervisorDecision
        proposal = SupervisorDecision(selected_agents=[], priority="low", reason="Routine")
        tx = dict(source_id="qa", amount=98, location="L", tx_type="TP")
        everyone = ["behavioral_analyst", "compliance", "graph_investigator", "historical_investigator"]
        for value, healthy, expected in (
            ("true", True, everyone),
            ("true", False, [a for a in everyone if a != "graph_investigator"]),
            ("false", True, ["compliance"]),
            ("", True, ["compliance"]),
        ):
            with self.subTest(value=value, healthy=healthy), \
                 patch.dict("os.environ", {"RUN_ALL_AGENTS": value}), \
                 patch("nodes.supervisor.check_gnn_health", return_value=healthy), \
                 patch("nodes.supervisor.get_transaction", return_value=tx), \
                 patch("nodes.supervisor.get_supervisor_decision", return_value=proposal), \
                 patch("nodes.supervisor.log_audit_event"):
                result = supervisor({"target_tx_id": 1, "investigation_id": "qa"})
                self.assertEqual(result["agents_to_run"], expected)

    def test_exact_limit(self):
        self.check_amount(1900, False)

    def test_rounded_multiple(self):
        self.check_amount(1900.01, True, "medium")

    def test_extreme_amount_with_routine_proposal(self):
        self.check_amount(800000, True)

    def test_health_requires_loaded_model(self):
        from tools.graph_investigator import check_gnn_health
        import httpx
        with patch("tools.graph_investigator.GNN_SERVICE_URL", "http://test"), \
             patch("tools.graph_investigator.httpx.get") as get:
            for loaded in (True, False, "true", None):
                get.return_value.json.return_value = {"status": "ok", "model_loaded": loaded}
                self.assertEqual(check_gnn_health(), loaded is True)
            get.side_effect = httpx.ConnectError("offline")
            self.assertFalse(check_gnn_health())
        with patch("tools.graph_investigator.GNN_SERVICE_URL", ""):
            self.assertFalse(check_gnn_health())

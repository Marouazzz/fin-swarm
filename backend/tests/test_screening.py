"""Tests du contrôle automatique, sans base."""
import unittest
from unittest.mock import patch

from app.investigations import add_agents_to_path
from app.screening import _gnn_prediction, _hijack_reason

add_agents_to_path()

HIJACKED = {
    "current_amount": 176.0, "average_amount": 35.14, "history_tx_count": 60,
    "is_amount_spike": True, "is_velocity_burst": False,
    "is_new_target": True, "is_new_location": True, "is_new_type": True,
}


class HijackTests(unittest.TestCase):
    def test_everything_new_with_an_unusual_amount(self):
        reason = _hijack_reason(HIJACKED)
        self.assertTrue(reason.startswith("Suspicion de compte piraté : montant 5 fois"))

    def test_other_cases_are_not_a_hijack(self):
        for change in ({"is_new_location": False}, {"is_amount_spike": False}, {"history_tx_count": 2}):
            self.assertIsNone(_hijack_reason({**HIJACKED, **change}))


class GnnTests(unittest.TestCase):
    def test_the_model_never_receives_the_answer(self):
        data = {"target": {"tx_id": 1, "label": 1}, "neighbors": []}
        tools = "tools.graph_investigator."
        with (
            patch(tools + "check_gnn_health", return_value=True),
            patch(tools + "get_neighbor_transactions", return_value=data),
            patch(tools + "call_gnn_service", return_value={"fraud_probability": 0.5}) as gnn,
        ):
            self.assertEqual(_gnn_prediction(1), {"fraud_probability": 0.5})
        self.assertEqual(gnn.call_args.args[0]["label"], 2)


if __name__ == "__main__":
    unittest.main()

"""Test du soupçon de compte piraté, sans base."""
import unittest

from app.screening import _hijack_reason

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


if __name__ == "__main__":
    unittest.main()

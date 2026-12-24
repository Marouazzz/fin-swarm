import unittest


class ComplianceEvidenceTests(unittest.TestCase):
    def check(self, violations):
        from tools.critic import compliance_issues
        return compliance_issues(
            violations, dict(source_id="S10000", target_id="T1001", amount=2000),
            dict(transaction_count=16, cumulative_amount=4000),
        )

    def setUp(self):
        self.valid = [
            dict(rule_id="R001", actual_value=2000, threshold=1900),
            dict(rule_id="R002", actual_value=16, threshold=15),
            dict(rule_id="R003", actual_value=4000, threshold=3640),
            dict(rule_id="R004", account_id="T1001"),
            dict(rule_id="R004", account_id="S10000"),
        ]

    def test_both_restricted_accounts_allowed(self):
        self.assertEqual(self.check(self.valid), [])

    def test_missing_violations(self):
        for item in self.valid:
            with self.subTest(item=item):
                issues = self.check([v for v in self.valid if v != item])
                self.assertEqual(len(issues), 1)
                self.assertIn(item["rule_id"], issues[0])

    def test_wrong_amount_or_limit(self):
        for i in range(3):
            for field in ("threshold", "actual_value"):
                with self.subTest(index=i, field=field):
                    evidence = self.valid.copy()
                    evidence[i] = dict(evidence[i], **{field: 999})
                    self.assertIn(evidence[i]["rule_id"], self.check(evidence)[0])

    def test_extra_or_malformed_claims(self):
        for extra in [None, {}, dict(rule_id=[]), dict(rule_id="R999"), *self.valid]:
            with self.subTest(extra=extra):
                self.assertTrue(self.check(self.valid + [extra]))

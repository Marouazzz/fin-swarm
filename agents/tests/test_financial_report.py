"""Unit tests for the Financial Impact and Report agents. No database or LLM needed."""
import unittest
from decimal import Decimal
from unittest.mock import patch

from tools.financial_impact import calculate_financial_impact
from tools.report import (
    assess_risk, build_next_steps, build_open_questions, describe_finding, remove_currency, summary_issues, template_summary,
)

WINDOW = {"start": 1, "end": 100, "size": 100}


def flow(tx_id, source, target, amount, fraud=False):
    return dict(tx_id=tx_id, time_step=tx_id, source_id=source, target_id=target,
                amount=Decimal(amount), confirmed_fraud=fraud)


def make_impact(*flows):
    target = dict(tx_id=1, time_step=100, source_id="S1", target_id="T1", amount=Decimal("100.10"))
    return calculate_financial_impact(target, list(flows), WINDOW)


class FinancialImpactTests(unittest.TestCase):
    def test_transaction_without_related_flows(self):
        impact = make_impact()
        self.assertEqual(impact["total_exposed_amount"], 100.10)
        self.assertEqual(impact["affected_account_count"], 2)
        self.assertEqual(impact["related_flow_count"], 0)

    def test_total_counts_each_exposed_flow_once(self):
        impact = make_impact(
            flow(2, "S1", "T2", "10.20"),                # sender, other receiver
            flow(3, "S1", "T1", "5.00", fraud=True),     # sender AND same receiver
            flow(4, "S2", "T1", "50.00", fraud=True),    # confirmed fraud, same receiver
            flow(5, "S3", "T1", "999.00"),               # ordinary payment: context only
        )
        self.assertEqual(impact["total_exposed_amount"], 165.30)
        self.assertEqual(impact["breakdown"], {
            "target_transaction": 100.10,
            "sender_other_transactions": 15.20,
            "confirmed_fraud_to_same_receiver": 50.00,
        })
        self.assertAlmostEqual(sum(impact["breakdown"].values()), impact["total_exposed_amount"])
        self.assertEqual(impact["related_flow_count"], 3)
        self.assertEqual(impact["receiver_context"],
                         {"other_sender_tx_count": 2, "other_sender_amount": 1049.0})
        roles = {a["account_id"]: a["role"] for a in impact["affected_accounts"]}
        self.assertEqual(roles, {"S1": "target_sender", "T1": "target_receiver",
                                 "T2": "other_receiver", "S2": "linked_fraud_sender"})
        self.assertEqual(impact["confirmed_fraud"]["sender_tx_count"], 1)
        self.assertEqual(impact["confirmed_fraud"]["receiver_tx_count"], 1)

    def test_long_lists_are_capped_but_totals_are_not(self):
        impact = make_impact(*[flow(i, "S1", f"T{i}", "1") for i in range(2, 32)])
        self.assertEqual(len(impact["related_flows"]), 20)
        self.assertEqual(impact["related_flow_count"], 30)
        self.assertEqual(impact["total_exposed_amount"], 130.10)
        self.assertTrue(impact["lists_truncated"])


class RiskTests(unittest.TestCase):
    def finding(self, **evidence):
        return {"evidence_refs": [evidence]}

    def test_no_signal_is_low(self):
        risk = assess_risk({}, None, make_impact(), validated=True)
        self.assertEqual((risk["level"], risk["score"], risk["factors"]), ("low", 0, []))

    def test_unresolved_is_never_low(self):
        self.assertEqual(assess_risk({}, None, make_impact(), validated=False)["level"], "medium")

    def test_restricted_account_is_high(self):
        findings = {"compliance": self.finding(violations=[{"rule_id": "R004", "account_id": "T1001"}])}
        self.assertEqual(assess_risk(findings, None, make_impact(), True)["level"], "high")

    def test_signals_add_up_to_critical(self):
        findings = {
            "compliance": self.finding(violations=[{"rule_id": "R001"}]),
            "behavioral_analyst": self.finding(flags=["is_amount_spike", "is_new_target"]),
            "historical_investigator": self.finding(total_similar_cases=10, confirmed_fraud_count=6),
        }
        risk = assess_risk(findings, {"fraud_probability": 0.9}, make_impact(), True)
        self.assertEqual((risk["level"], risk["score"]), ("critical", 6))
        self.assertEqual(sum(f["points"] for f in risk["factors"]), risk["score"])

    def test_malformed_evidence_is_ignored(self):
        for refs in (None, [], ["text"], [{"violations": "bad"}], [{"violations": ["bad", {}]}]):
            findings = {"compliance": {"evidence_refs": refs}}
            self.assertEqual(assess_risk(findings, None, make_impact(), True)["score"], 0)


class ReportTests(unittest.TestCase):
    facts = {
        "transaction": 110, "montant": 11.98, "expediteur": "S10098", "destinataire": "T1008",
        "niveau_de_risque": "élevé", "facteurs_de_risque": ["Probabilité de fraude selon le GNN : 0.8234"],
        "verification": "validée", "constats": [], "montant_total_expose": 12000.5,
        "comptes_concernes": 3, "transactions_liees": 2, "contradictions": [],
    }

    def test_supported_summary_is_accepted(self):
        for text in (
            "La transaction 110 de S10098 présente un risque élevé. Le montant exposé est de 12000.5.",
            "Le niveau de risque est élevé, avec 12 000,50 exposés et une probabilité de 82 %.",
            "Le risque est jugé élevé. Montant : 12,000.50. Le critique a validé les preuves.",
        ):
            self.assertEqual(summary_issues(text, self.facts), [], text)

    def test_unsupported_summary_is_rejected(self):
        for text in ("", "Risque élevé, avec 9999 exposés.", "Risque élevé pour le compte S99999.",
                     "Risque élevé, avec 1200,05 exposés.", "Le risque est faible, pas élevé.",
                     "Rien à signaler.", "The risk level is high."):
            self.assertTrue(summary_issues(text, self.facts), text)

    def test_invented_currency_is_removed(self):
        for text in ("Total de 12000,00 €.", "Total de 12000,00 euros.", "Total de €12000,00."):
            self.assertEqual(remove_currency(text), "Total de 12000,00.")

    def test_findings_are_described_in_french(self):
        finding = {"agent_name": "compliance", "summary": "original",
                   "evidence_refs": [{"violations": [{"rule_id": "R001"}]}]}
        self.assertIn("R001 (montant", describe_finding(finding))
        self.assertEqual(describe_finding({"agent_name": "graph_investigator", "summary": "original",
                                           "evidence_refs": [{}]}), "original")

    def test_template_passes_its_own_check(self):
        for status in ("validée", "non résolue"):
            facts = dict(self.facts, verification=status)
            self.assertEqual(summary_issues(template_summary(facts), facts), [])

    def test_llm_failure_or_invention_uses_template(self):
        from nodes.report import write_summary
        from utils.schemas import ReportNarrative
        invented = ReportNarrative(executive_summary="Risque élevé : 7 millions volés.")
        for behavior in ({"side_effect": TimeoutError()}, {"return_value": invented}):
            with patch("nodes.report.get_report_narrative", **behavior):
                text, source, issues = write_summary(self.facts)
            self.assertEqual((text, source), (template_summary(self.facts), "template"))
            self.assertTrue(issues)

    def test_open_questions_and_next_steps(self):
        state = {"critic_decision": "reinvestigate", "missing_evidence": ["Missing evidence from compliance"],
                 "contradictions": ["R001: missing violation"], "available_agents": ["compliance"],
                 "selected_agents": ["compliance"]}
        questions = build_open_questions(state, {})
        self.assertTrue(any("R001" in q for q in questions))
        self.assertTrue(any("service GNN était indisponible" in q for q in questions))
        steps = build_next_steps("critical", ["R004"], make_impact(), False, "S1")
        self.assertIn("Vérifier manuellement", steps[0])
        self.assertTrue(any("restriction" in s for s in steps))


if __name__ == "__main__":
    unittest.main()

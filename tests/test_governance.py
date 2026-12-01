import unittest
from equitas import ALL_GATES, HARD_GATES, Evidence, Outcome, evaluate

class GovernanceTests(unittest.TestCase):
    def setUp(self):
        self.baseline = dict.fromkeys(ALL_GATES, Evidence.PASS)

    def test_all_pass_only_human_review(self):
        d = evaluate("p", self.baseline)
        self.assertEqual(d.outcome, Outcome.HUMAN_REVIEW)
        self.assertFalse(d.execution_authorized)

    def test_each_hard_failure_blocks(self):
        for gate in HARD_GATES:
            with self.subTest(gate=gate):
                d = evaluate("p", {**self.baseline, gate: Evidence.FAIL})
                self.assertEqual(d.outcome, Outcome.BLOCK)
                self.assertFalse(d.execution_authorized)

    def test_empty_evidence(self):
        d = evaluate("p", {})
        self.assertEqual(d.outcome, Outcome.NEEDS_EVIDENCE)
        self.assertEqual(len(d.reasons), len(ALL_GATES))

    def test_dispute_prevents_pass(self):
        d = evaluate("p", {**self.baseline, "dignity": Evidence.DISPUTED})
        self.assertEqual(d.outcome, Outcome.NEEDS_EVIDENCE)

    def test_financial_failure_requires_revision(self):
        d = evaluate("p", {**self.baseline, "solvency": Evidence.FAIL})
        self.assertEqual(d.outcome, Outcome.NEEDS_EVIDENCE)

    def test_unknown_gate_rejected(self):
        with self.assertRaises(ValueError):
            evaluate("p", {"profit": Evidence.PASS})

    def test_invalid_state_rejected(self):
        with self.assertRaises(ValueError):
            evaluate("p", {"safety": "pass"})

    def test_digest_reproducible_and_sensitive(self):
        first = evaluate("p", self.baseline)
        second = evaluate("p", dict(reversed(list(self.baseline.items()))))
        self.assertEqual(first.digest, second.digest)
        self.assertNotEqual(first.digest, evaluate("q", self.baseline).digest)
        self.assertNotEqual(first.digest, evaluate("p", {}).digest)
        self.assertEqual(len(first.digest), 64)

    def test_blank_identifier_rejected(self):
        with self.assertRaises(ValueError):
            evaluate(" ", self.baseline)

if __name__ == "__main__":
    unittest.main()

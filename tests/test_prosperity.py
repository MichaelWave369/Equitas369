import unittest
from dataclasses import replace
from equitas import ALL_GATES, Evidence, Outcome
from equitas.council import ROLES, Seat, Review, Position, deliberate
from equitas.prosperity import Cohort, Policy, Scenario, assess, prepare_review

class ProsperityTests(unittest.TestCase):
    def setUp(self):
        self.policy = Policy(2000, 10, 5000, 2000)
        self.scenario = Scenario(1000000, 30000000, 2000000, 2000000, 1000000, (
            Cohort("workers", 3, 2000, 2500, 0),
            Cohort("parttime", 1, 1000, 2500, 0),
            Cohort("executive", 1, 2000, 3000, 0, True),
        ))

    def test_cash_and_allocation_conservation(self):
        d = assess(self.scenario, self.policy)
        self.assertEqual(d.payroll, 23500000)
        self.assertEqual(d.operating_surplus, 4500000)
        self.assertEqual(d.available_surplus, 2500000)
        self.assertEqual(d.worker_pool, 1250000)
        self.assertEqual(dict(d.allocations), {"workers": 1071429, "parttime": 178571})
        self.assertEqual(d.worker_pool + d.residual_surplus, d.available_surplus)
        self.assertEqual(d.closing_cash_after_worker_pool, 3250000)
        self.assertFalse(d.execution_authorized)

    def test_reserve_caps_distribution(self):
        d = assess(replace(self.scenario, minimum_closing_cash=4000000), self.policy)
        self.assertEqual(d.available_surplus, 500000)
        self.assertGreaterEqual(d.closing_cash_after_worker_pool, 4000000)

    def test_no_distribution_of_opening_cash(self):
        d = assess(replace(self.scenario, opening_cash=100000000), self.policy)
        self.assertEqual(d.available_surplus, 3500000)

    def test_reinvestment_cannot_consume_opening_cash_to_inflate_pool(self):
        d = assess(replace(self.scenario, opening_cash=100000000,
                           planned_reinvestment=5000000), self.policy)
        self.assertEqual(d.worker_pool, 0)

    def test_wage_floor_before_bonus(self):
        workers = replace(self.scenario.cohorts[0], wage_cents_per_hour=1999, other_cash_each=1000000)
        d = assess(replace(self.scenario, cohorts=(workers, *self.scenario.cohorts[1:])), self.policy)
        self.assertIn("workers:below_wage_floor", d.fairness_issues)
        self.assertEqual(d.worker_pool, 0)

    def test_executive_bonus_counts(self):
        executive = replace(self.scenario.cohorts[-1], other_cash_each=50000000)
        d = assess(replace(self.scenario, cohorts=(*self.scenario.cohorts[:-1], executive)), self.policy)
        self.assertIn("executive:executive_ratio_exceeded", d.fairness_issues)

    def test_deficit_or_reserve_shortfall(self):
        for change, issue in (({"cash_receipts": 100}, "operating_deficit"),
                              ({"minimum_closing_cash": 100000000}, "reserve_shortfall")):
            with self.subTest(issue=issue):
                d = assess(replace(self.scenario, **change), self.policy)
                self.assertIn(issue, d.solvency_issues)
                self.assertEqual(d.worker_pool, 0)

    def test_rounding_and_tie_break(self):
        s = Scenario(0, 3, 0, 0, 0, (Cohort("b", 1, 1, 1, 0),
                                       Cohort("a", 1, 1, 1, 0)))
        d = assess(s, Policy(1, 1, 1))
        self.assertEqual(d.worker_pool, 1)
        self.assertEqual(d.allocations, (("a", 1), ("b", 0)))

    def test_zero_share_flag(self):
        d = assess(self.scenario, replace(self.policy, worker_share_bps=0))
        self.assertIn("zero_worker_share_policy", d.fairness_issues)

    def test_order_independence_and_policy_binding(self):
        d = assess(self.scenario, self.policy)
        self.assertEqual(d.digest, assess(replace(self.scenario, cohorts=tuple(reversed(self.scenario.cohorts))), self.policy).digest)
        self.assertNotEqual(d.digest, assess(self.scenario, replace(self.policy, max_executive_ratio=11)).digest)

    def test_invalid_numbers_and_duplicates(self):
        for s, p in ((replace(self.scenario, opening_cash=True), self.policy),
                     (replace(self.scenario, cash_receipts=-1), self.policy),
                     (replace(self.scenario, cohorts=(self.scenario.cohorts[0],)*2), self.policy),
                     (replace(self.scenario, cohorts=(self.scenario.cohorts[-1],)), self.policy),
                     (self.scenario, replace(self.policy, worker_share_bps=10001)),
                     (self.scenario, replace(self.policy, max_executive_ratio=1.5))):
            with self.subTest(s=s, p=p), self.assertRaises(ValueError):
                assess(s, p)

    def test_no_upgrade_of_unknown_or_disputed_evidence(self):
        for status in (Evidence.UNKNOWN, Evidence.DISPUTED, Evidence.FAIL):
            _, states, gate = prepare_review("p", {"economic_fairness": status}, self.scenario, self.policy)
            self.assertIs(states["economic_fairness"], status)
            self.assertEqual(gate.outcome, Outcome.NEEDS_EVIDENCE)

    def test_adverse_arithmetic_and_rights_survive_council(self):
        states = dict.fromkeys(ALL_GATES, Evidence.PASS)
        states["safety"] = Evidence.FAIL
        d, evidence, gate = prepare_review("p", states, replace(self.scenario, cash_receipts=1), self.policy)
        self.assertIs(evidence["solvency"], Evidence.FAIL)
        seats = [Seat(r, "person-"+r, "group-"+r) for r in ROLES]
        reviews = [Review(s.role, s.principal, d.digest, gate.digest, Position.SUPPORT,
                          "synthetic review", False) for s in seats]
        result = deliberate("p", d.digest, "proposer", "executive", evidence, seats, reviews)
        self.assertEqual(result.outcome, Outcome.BLOCK)
        self.assertFalse(result.execution_authorized)
        revised, new_evidence, _ = prepare_review("p", states, self.scenario, self.policy)
        with self.assertRaises(ValueError):
            deliberate("p", revised.digest, "proposer", "executive", new_evidence, seats, reviews)

    def test_adverse_fairness_cannot_be_marked_pass(self):
        d, states, gate = prepare_review("p", dict.fromkeys(ALL_GATES, Evidence.PASS),
                                        self.scenario, replace(self.policy, max_executive_ratio=1))
        self.assertTrue(d.fairness_issues)
        self.assertIs(states["economic_fairness"], Evidence.FAIL)
        self.assertEqual(gate.outcome, Outcome.NEEDS_EVIDENCE)

if __name__ == "__main__":
    unittest.main()

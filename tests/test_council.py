import unittest
from dataclasses import replace
from equitas import ALL_GATES, Evidence, Outcome, evaluate
from equitas.council import ROLES, Seat, Review, Position, deliberate

class CouncilTests(unittest.TestCase):
    def setUp(self):
        self.evidence = dict.fromkeys(ALL_GATES, Evidence.PASS)
        self.revision = "a" * 64
        self.seats = [Seat(r, f"person-{r}", f"group-{r}") for r in ROLES]
        self.reviews = self.bound(self.evidence)

    def bound(self, evidence):
        digest = evaluate("p", evidence).digest
        return [Review(s.role, s.principal, self.revision, digest,
                       Position.SUPPORT, "synthetic rationale", False) for s in self.seats]

    def run_case(self, seats=None, reviews=None, evidence=None):
        return deliberate("p", self.revision, "proposer", "executive",
                          self.evidence if evidence is None else evidence,
                          self.seats if seats is None else seats,
                          self.reviews if reviews is None else reviews)

    def test_complete_review_is_advisory(self):
        result = self.run_case()
        self.assertEqual(result.outcome, Outcome.HUMAN_REVIEW)
        self.assertFalse(result.execution_authorized)

    def test_missing_seat(self):
        result = self.run_case(self.seats[:-1], self.reviews[:-1])
        self.assertEqual(result.outcome, Outcome.NEEDS_EVIDENCE)
        self.assertIn("oversight:missing_seat", result.reasons)

    def test_missing_review(self):
        self.assertEqual(self.run_case(reviews=[]).outcome, Outcome.NEEDS_EVIDENCE)

    def test_every_role_can_object(self):
        for i, role in enumerate(ROLES):
            with self.subTest(role=role):
                reviews = self.reviews.copy()
                reviews[i] = replace(reviews[i], position=Position.OBJECT)
                d = self.run_case(reviews=reviews)
                self.assertEqual(d.outcome, Outcome.NEEDS_EVIDENCE)
                self.assertIn(f"{role}:object", d.reasons)
                self.assertEqual(d.reviews[i].position, Position.OBJECT)

    def test_abstention_and_conflict(self):
        for change in ({"position": Position.ABSTAIN}, {"conflict": True}):
            with self.subTest(change=change):
                reviews = [replace(self.reviews[0], **change), *self.reviews[1:]]
                self.assertEqual(self.run_case(reviews=reviews).outcome, Outcome.NEEDS_EVIDENCE)

    def test_duplicate_principal_role_or_affiliation(self):
        for change in ({"principal": self.seats[1].principal}, {"role": self.seats[1].role},
                       {"affiliation": self.seats[1].affiliation}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.run_case(seats=[replace(self.seats[0], **change), *self.seats[1:]])

    def test_proposer_cannot_review(self):
        for change in ({"principal": "proposer"}, {"affiliation": "executive"}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.run_case(seats=[replace(self.seats[0], **change), *self.seats[1:]])

    def test_stale_spoofed_and_malformed_review(self):
        for change in ({"principal": "impostor"}, {"revision": "b"*64},
                       {"decision_digest": "0"*64}, {"conflict": 0},
                       {"position": "support"}, {"reason": " "}):
            with self.subTest(change=change), self.assertRaises(ValueError):
                self.run_case(reviews=[replace(self.reviews[0], **change), *self.reviews[1:]])

    def test_duplicate_review(self):
        with self.assertRaises(ValueError):
            self.run_case(reviews=[*self.reviews, self.reviews[0]])

    def test_rights_block_survives_unanimity(self):
        evidence = {**self.evidence, "safety": Evidence.FAIL}
        d = self.run_case(evidence=evidence, reviews=self.bound(evidence))
        self.assertEqual(d.outcome, Outcome.BLOCK)
        self.assertFalse(d.execution_authorized)

    def test_unknown_evidence_survives_unanimity(self):
        evidence = {**self.evidence, "solvency": Evidence.UNKNOWN}
        self.assertEqual(self.run_case(evidence=evidence, reviews=self.bound(evidence)).outcome,
                         Outcome.NEEDS_EVIDENCE)

    def test_canonical_order_and_dissent_digest(self):
        d = self.run_case()
        self.assertEqual(d.digest, self.run_case(list(reversed(self.seats)),
                                                list(reversed(self.reviews))).digest)
        reviews = [replace(self.reviews[0], reason="different rationale"), *self.reviews[1:]]
        self.assertNotEqual(d.digest, self.run_case(reviews=reviews).digest)

    def test_invalid_revision(self):
        with self.assertRaises(ValueError):
            deliberate("p", "bad", "proposer", "executive", self.evidence, self.seats, self.reviews)

if __name__ == "__main__":
    unittest.main()

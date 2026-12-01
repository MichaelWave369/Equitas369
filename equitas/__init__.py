"""Simulation-only constitutional decision gate."""
from dataclasses import dataclass
from enum import Enum
import hashlib
import json
from collections.abc import Mapping

POLICY_VERSION = "0.1"
HARD_GATES = ("dignity", "safety", "privacy", "non_discrimination")
REVIEW_GATES = ("economic_fairness", "transparency", "environment",
                "solvency", "participation", "accountability",
                "long_term", "non_domination")
ALL_GATES = HARD_GATES + REVIEW_GATES

class Evidence(str, Enum):
    PASS = "pass"
    FAIL = "fail"
    UNKNOWN = "unknown"
    DISPUTED = "disputed"

class Outcome(str, Enum):
    BLOCK = "block"
    NEEDS_EVIDENCE = "needs_evidence_or_revision"
    HUMAN_REVIEW = "eligible_for_human_review"

@dataclass(frozen=True)
class Decision:
    proposal_id: str
    policy_version: str
    outcome: Outcome
    reasons: tuple[str, ...]
    digest: str
    execution_authorized: bool = False

def evaluate(proposal_id: str, evidence: Mapping[str, Evidence]) -> Decision:
    """Evaluate synthetic assertions, not verified facts. Never authorize action."""
    if not isinstance(proposal_id, str) or not proposal_id.strip():
        raise ValueError("proposal_id must be nonempty")
    if not isinstance(evidence, Mapping) or set(evidence) - set(ALL_GATES):
        raise ValueError("unknown gate or invalid evidence mapping")
    if any(not isinstance(v, Evidence) for v in evidence.values()):
        raise ValueError("evidence states must be Evidence values")
    states = {k: evidence.get(k, Evidence.UNKNOWN) for k in ALL_GATES}
    blocked = tuple(k for k in HARD_GATES if states[k] is Evidence.FAIL)
    unresolved = tuple(k for k in ALL_GATES if states[k] is not Evidence.PASS)
    if blocked:
        outcome = Outcome.BLOCK
    elif unresolved:
        outcome = Outcome.NEEDS_EVIDENCE
    else:
        outcome = Outcome.HUMAN_REVIEW
    reasons = tuple(f"{k}:{states[k].value}" for k in unresolved)
    if not reasons:
        reasons = ("independent_human_review_required",)
    payload = {"proposal_id": proposal_id, "policy_version": POLICY_VERSION,
               "evidence": {k: v.value for k, v in states.items()},
               "outcome": outcome.value, "reasons": reasons,
               "execution_authorized": False}
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True,
                           separators=(",", ":")).encode("utf-8")).hexdigest()
    return Decision(proposal_id, POLICY_VERSION, outcome, reasons, digest)

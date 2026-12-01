"""Synthetic stakeholder review; never grants execution authority."""
from dataclasses import dataclass
from enum import Enum
import hashlib
import json
import re
from . import Evidence, Outcome, evaluate

ROLES = ("labor", "consumers", "community", "environment", "finance",
         "innovation", "rights", "future_generations", "oversight")
COUNCIL_VERSION = "0.1"

class Position(str, Enum):
    SUPPORT = "support"
    OBJECT = "object"
    ABSTAIN = "abstain"

@dataclass(frozen=True)
class Seat:
    role: str
    principal: str
    affiliation: str

@dataclass(frozen=True)
class Review:
    role: str
    principal: str
    revision: str
    decision_digest: str
    position: Position
    reason: str
    conflict: bool

@dataclass(frozen=True)
class CouncilDecision:
    outcome: Outcome
    gate_digest: str
    revision: str
    reasons: tuple[str, ...]
    reviews: tuple[Review, ...]
    digest: str

    @property
    def execution_authorized(self) -> bool:
        return False

def _identifier(value):
    return isinstance(value, str) and bool(re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,127}", value))

def deliberate(proposal_id, revision, proposer, proposer_affiliation, evidence, seats, reviews):
    """Bind declared synthetic reviewers to a proposal revision and fresh gate result.

    A revision is a caller-supplied SHA-256 identifier, not proof of content.
    Roster and conflicts are caller assertions, not authenticated identities.
    """
    if not isinstance(revision, str) or not re.fullmatch(r"[0-9a-f]{64}", revision):
        raise ValueError("revision must be a lowercase SHA-256 identifier")
    if not _identifier(proposer) or not _identifier(proposer_affiliation):
        raise ValueError("invalid proposer identity")
    gate = evaluate(proposal_id, evidence)
    roster = {}
    principals = set()
    affiliations = set()
    for seat in seats:
        if (not isinstance(seat, Seat) or seat.role not in ROLES
                or not _identifier(seat.principal) or not _identifier(seat.affiliation)):
            raise ValueError("invalid seat")
        if (seat.role in roster or seat.principal in principals
                or seat.affiliation in affiliations
                or seat.principal == proposer or seat.affiliation == proposer_affiliation):
            raise ValueError("duplicate or proposer-controlled declared seat")
        roster[seat.role] = seat
        principals.add(seat.principal)
        affiliations.add(seat.affiliation)
    recorded = {}
    for review in reviews:
        if not isinstance(review, Review) or review.role not in roster or review.role in recorded:
            raise ValueError("unknown or duplicate review")
        if (review.principal != roster[review.role].principal
                or review.revision != revision or review.decision_digest != gate.digest):
            raise ValueError("unbound or stale review")
        if (not isinstance(review.position, Position) or type(review.conflict) is not bool
                or not isinstance(review.reason, str) or not review.reason.strip()):
            raise ValueError("invalid review")
        recorded[review.role] = review
    reasons = list(gate.reasons if gate.outcome is not Outcome.HUMAN_REVIEW else ())
    for role in ROLES:
        if role not in roster:
            reasons.append(f"{role}:missing_seat")
        elif role not in recorded:
            reasons.append(f"{role}:missing_review")
        else:
            review = recorded[role]
            if review.conflict:
                reasons.append(f"{role}:declared_conflict")
            if review.position is not Position.SUPPORT:
                reasons.append(f"{role}:{review.position.value}")
    if gate.outcome is Outcome.BLOCK:
        outcome = Outcome.BLOCK
    elif reasons:
        outcome = Outcome.NEEDS_EVIDENCE
    else:
        outcome = Outcome.HUMAN_REVIEW
        reasons.append("independent_human_review_required")
    ordered = tuple(recorded[r] for r in ROLES if r in recorded)
    payload = {
        "council_version": COUNCIL_VERSION, "gate_digest": gate.digest,
        "revision": revision, "proposer": proposer, "proposer_affiliation": proposer_affiliation,
        "roster": [vars(roster[r]) for r in ROLES if r in roster],
        "reviews": [{**vars(r), "position": r.position.value} for r in ordered],
        "outcome": outcome.value, "reasons": reasons, "execution_authorized": False,
    }
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True,
                            separators=(",", ":")).encode("utf-8")).hexdigest()
    return CouncilDecision(outcome, gate.digest, revision, tuple(reasons), ordered, digest)

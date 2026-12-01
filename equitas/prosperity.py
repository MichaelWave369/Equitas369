"""Fictional annual cash-budget and distribution scenarios; no payroll authority."""
from dataclasses import asdict, dataclass
import hashlib
import json
import re

from . import ALL_GATES, Evidence, evaluate

VERSION = "0.1"
BPS = 10_000

@dataclass(frozen=True)
class Cohort:
    key: str
    count: int
    hours_each: int
    wage_cents_per_hour: int
    other_cash_each: int
    executive: bool = False

@dataclass(frozen=True)
class Policy:
    living_wage_cents_per_hour: int
    max_executive_ratio: int
    worker_share_bps: int
    annual_reference_hours: int = 2080

@dataclass(frozen=True)
class Scenario:
    opening_cash: int
    cash_receipts: int
    non_payroll_obligations: int
    minimum_closing_cash: int
    planned_reinvestment: int
    cohorts: tuple[Cohort, ...]

@dataclass(frozen=True)
class Assessment:
    payroll: int
    operating_surplus: int
    available_surplus: int
    worker_pool: int
    allocations: tuple[tuple[str, int], ...]
    residual_surplus: int
    closing_cash_after_worker_pool: int
    fairness_issues: tuple[str, ...]
    solvency_issues: tuple[str, ...]
    digest: str

    @property
    def execution_authorized(self) -> bool:
        return False

def _integer(value, minimum=0, maximum=None):
    if type(value) is not int or value < minimum or (maximum is not None and value > maximum):
        raise ValueError("invalid integer amount or policy parameter")

def assess(scenario: Scenario, policy: Policy) -> Assessment:
    """Calculate an illustrative allocation; amounts are integer cents.

    Cohorts describe identical fictional compensation and hours per member.
    Cash receipts and obligations are annual modeled flows, not accrual profit.
    """
    if not isinstance(scenario, Scenario) or not isinstance(policy, Policy):
        raise ValueError("scenario and policy required")
    _integer(policy.living_wage_cents_per_hour, 1)
    _integer(policy.max_executive_ratio, 1)
    _integer(policy.worker_share_bps, 0, BPS)
    _integer(policy.annual_reference_hours, 1, 8760)
    for amount in (scenario.opening_cash, scenario.cash_receipts,
                   scenario.non_payroll_obligations, scenario.minimum_closing_cash,
                   scenario.planned_reinvestment):
        _integer(amount)
    if not isinstance(scenario.cohorts, tuple) or not scenario.cohorts:
        raise ValueError("nonempty cohort tuple required")
    keys = set()
    for c in scenario.cohorts:
        if not isinstance(c, Cohort) or not isinstance(c.key, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", c.key):
            raise ValueError("invalid cohort")
        if c.key in keys or type(c.executive) is not bool:
            raise ValueError("duplicate cohort or invalid role")
        keys.add(c.key)
        _integer(c.count, 1)
        _integer(c.hours_each, 1, 8760)
        _integer(c.wage_cents_per_hour)
        _integer(c.other_cash_each)
    cohorts = sorted(scenario.cohorts, key=lambda c: c.key)
    workers = [c for c in cohorts if not c.executive]
    if not workers:
        raise ValueError("at least one non-executive cohort required")
    def compensation(c):
        return c.hours_each * c.wage_cents_per_hour + c.other_cash_each
    payroll = sum(c.count * compensation(c) for c in cohorts)
    fairness = [f"{c.key}:below_wage_floor" for c in cohorts
                if c.wage_cents_per_hour < policy.living_wage_cents_per_hour]
    # Compare annual executive cash compensation against the lowest worker
    # base wage annualized to reference hours. Integer comparison is exact.
    floor = min(c.wage_cents_per_hour for c in workers) * policy.annual_reference_hours
    fairness += [f"{c.key}:executive_ratio_exceeded" for c in cohorts if c.executive
                 and compensation(c) > floor * policy.max_executive_ratio]
    if policy.worker_share_bps == 0:
        fairness.append("zero_worker_share_policy")
    surplus = scenario.cash_receipts - scenario.non_payroll_obligations - payroll
    pre_distribution_cash = scenario.opening_cash + surplus - scenario.planned_reinvestment
    solvency = []
    if surplus < 0:
        solvency.append("operating_deficit")
    if pre_distribution_cash < scenario.minimum_closing_cash:
        solvency.append("reserve_shortfall")
    # Never distribute preexisting cash principal or cash needed for reserves.
    available = max(0, min(surplus - scenario.planned_reinvestment,
                           pre_distribution_cash - scenario.minimum_closing_cash))
    # Do not propose a distribution while any modeled constraint is unresolved.
    if fairness or solvency:
        available = 0
    pool = (available * policy.worker_share_bps + BPS - 1) // BPS
    # Allocate by modeled total work hours; largest remainders, stable ties.
    total_hours = sum(c.count * c.hours_each for c in workers)
    shares = {}
    remainders = []
    for c in workers:
        share, remainder = divmod(pool * c.count * c.hours_each, total_hours)
        shares[c.key] = share
        remainders.append((remainder, c.key))
    remaining = pool - sum(shares.values())
    for _, key in sorted(remainders, key=lambda pair: (-pair[0], pair[1]))[:remaining]:
        shares[key] += 1
    allocations = tuple(sorted(shares.items()))
    residual = available - pool
    closing_cash = pre_distribution_cash - pool
    results = dict(payroll=payroll, operating_surplus=surplus, available_surplus=available,
                   worker_pool=pool, allocations=allocations, residual_surplus=residual,
                   closing_cash_after_worker_pool=closing_cash, fairness_issues=tuple(fairness),
                   solvency_issues=tuple(solvency))
    inputs = {**asdict(scenario), "cohorts": [asdict(c) for c in cohorts]}
    payload = {"version": VERSION, "scenario": inputs, "policy": asdict(policy),
               "results": results, "execution_authorized": False}
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True,
                            separators=(",", ":")).encode()).hexdigest()
    return Assessment(**results, digest=digest)

def prepare_review(proposal_id, evidence, scenario, policy):
    """Return assessment, conservative gate inputs and a bound decision.

    Passing arithmetic never upgrades missing/disputed stakeholder evidence.
    Use assessment.digest as the council revision for this economic scenario.
    """
    evaluate(proposal_id, evidence)  # validate without discarding unknown keys
    result = assess(scenario, policy)
    states = {key: evidence.get(key, Evidence.UNKNOWN) for key in ALL_GATES}
    if result.fairness_issues:
        states["economic_fairness"] = Evidence.FAIL
    if result.solvency_issues:
        states["solvency"] = Evidence.FAIL
    return result, states, evaluate(proposal_id, states)

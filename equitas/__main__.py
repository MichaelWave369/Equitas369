"""Demonstrate fictional proposals only."""
from dataclasses import asdict
import json
from . import ALL_GATES, Evidence, evaluate

baseline = dict.fromkeys(ALL_GATES, Evidence.PASS)
for name, states in (
    ("synthetic-benefit-sharing", baseline),
    ("synthetic-unsafe-cost-cutting", {**baseline, "safety": Evidence.FAIL}),
    ("synthetic-unverified-plan", {}),
):
    print(json.dumps(asdict(evaluate(name, states)), sort_keys=True))

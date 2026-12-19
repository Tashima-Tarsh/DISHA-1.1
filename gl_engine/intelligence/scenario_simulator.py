"""Retired legacy demo/reference implementation.

Use the evidence-bound matchday runtime instead. Historical code remains in Git.
"""


def _retired(*args, **kwargs):
    raise RuntimeError("Legacy demo retired; use the evidence-bound matchday runtime")

class MatchScenarioSimulator:
    __init__ = _retired

run_scenario_simulation = _retired
run_all_scenarios = _retired

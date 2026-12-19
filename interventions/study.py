"""Finite factorial comparison of trace localization and repair outcomes."""

from dataclasses import asdict, dataclass
from itertools import product

from trajectorydiff.model import analyze, moves, pair, table

from .episode import FAULTS, Scenario, oracle, replay
from .repairs import RepairGame


def possible_stages(baseline, candidate, optimal_cost):
    """First mismatches on any optimal edit path, without enumerating paths.

    Everything preceding a first mismatch must be an identical diagonal.
    A nonmatching outgoing edge is feasible if its own cost plus the
    optimal suffix cost reaches the global optimum.
    """
    x, y = pair({"baseline": baseline.trace(), "candidate": candidate.trace()})
    reverse = table(x[::-1], y[::-1])
    stages = []
    for k in range(min(len(x), len(y)) + 1):
        for di, dj in ((1, 0), (0, 1), (1, 1)):
            i, j = k + di, k + dj
            if i > len(x) or j > len(y):
                continue
            for u, v, weight, event in moves(x, y, i, j):
                if (u, v) != (k, k) or event == "match":
                    continue
                if weight + reverse[len(x) - i][len(y) - j] == optimal_cost:
                    owner = (candidate if dj else baseline).steps[k].owner
                    if owner not in stages:
                        stages.append(owner)
        if k == min(len(x), len(y)) or x[k] != y[k]:
            break
    return stages


def diagnosis(baseline, candidate):
    """Map the aligner's chosen first event to the policy stage that emitted it."""
    alignment = analyze({"baseline": baseline.trace(), "candidate": candidate.trace()})
    first = alignment["first_difference"]
    owner = None
    if first is not None:
        if first["candidate"] is None:
            owner = baseline.steps[first["baseline"]].owner
        else:
            owner = candidate.steps[first["candidate"]].owner
    options = possible_stages(baseline, candidate, alignment["edit_cost"])
    if first is not None and owner not in options:
        raise RuntimeError("The chosen path is missing from the optimal stage set")
    return {
        "event": first,
        "stage": owner,
        "optimal_stages": options,
        "edit_cost": alignment["edit_cost"],
    }


def explain(scenario, faults):
    game = RepairGame.simulate(scenario, faults)
    baseline = replay(scenario)
    candidate = replay(scenario, game.players)
    return {
        "scenario": asdict(scenario),
        "faults": game.players,
        "baseline": baseline.trace(),
        "candidate": candidate.trace(),
        "success": candidate.success,
        "first_difference": diagnosis(baseline, candidate),
        "one_repair_successes": game.single_hits(),
        "minimal_repairs": game.minimal_sets(),
        "harmful_edges": [
            {"already_repaired": names, "next": action}
            for names, action in game.harms()
        ],
        "shapley": game.shapley(),
        "interactions": game.interactions(),
        "table": [
            {"repaired": game.names(mask), "success": bool(value)}
            for mask, value in enumerate(game.values)
        ],
    }


@dataclass
class Summary:
    episodes: int = 0
    failed: int = 0
    passing_with_difference: int = 0
    failed_with_harmful_edge: int = 0
    single_repair_possible: int = 0
    aligned_stage_enabled: int = 0
    aligned_hits: int = 0
    ambiguous_stage: int = 0
    every_tie_hits: int = 0
    some_tie_hits: int = 0
    uniform_expected_hits: float = 0
    shapley_expected_hits: float = 0

    def add(self, game: RepairGame, label):
        self.episodes += 1
        if game.values[0]:
            self.passing_with_difference += label["event"] is not None
            return
        self.failed += 1
        hits = game.single_hits()
        self.single_repair_possible += bool(hits)
        self.failed_with_harmful_edge += any(game.harms())
        self.aligned_stage_enabled += label["stage"] in game.players
        self.aligned_hits += label["stage"] in hits
        options = label["optimal_stages"]
        self.ambiguous_stage += len(options) > 1
        self.every_tie_hits += bool(options) and all(stage in hits for stage in options)
        self.some_tie_hits += any(stage in hits for stage in options)
        self.uniform_expected_hits += len(hits) / len(game.players)
        scores = game.shapley()
        highest = max(scores.values())
        tied = [k for k, v in scores.items() if abs(v - highest) < 1e-12]
        self.shapley_expected_hits += sum(k in hits for k in tied) / len(tied)

    def report(self):
        def rate(number):
            return round(number / self.failed, 6) if self.failed else None

        return {
            "episodes": self.episodes,
            "passed_with_difference": self.passing_with_difference,
            "failed": self.failed,
            "failed_with_harmful_edge": self.failed_with_harmful_edge,
            "single_repair_possible": self.single_repair_possible,
            "aligned_stage_enabled": self.aligned_stage_enabled,
            "aligned_hits": self.aligned_hits,
            "ambiguous_stage": self.ambiguous_stage,
            "every_tie_hits": self.every_tie_hits,
            "some_tie_hits": self.some_tie_hits,
            "success_per_failed_episode": {
                "first_aligned_difference": rate(self.aligned_hits),
                "uniform_enabled_fault": rate(self.uniform_expected_hits),
                "maximum_shapley": rate(self.shapley_expected_hits),
                "best_single_repair": rate(self.single_repair_possible),
            },
        }


def factorial():
    """Enumerate the complete grid. Each world also supplies all its counterfactuals."""
    grid = {
        "demand": list(range(1, 9)),
        "snapshot_bias": [-4, 0, 4],
        "lost_ack": [False, True],
        "budget": [4, 5, 6, 7],
    }
    by_budget = {n: Summary() for n in grid["budget"]}
    overall = Summary()
    for inputs in product(*grid.values()):
        scenario = Scenario(*inputs)
        # Disabling any subset of the full fault set gives every possible policy.
        all_repairs = RepairGame.simulate(scenario, FAULTS)
        baseline = replay(scenario)
        for mask, expected in enumerate(all_repairs.values):
            game = all_repairs.restrict(mask)
            active = game.players
            candidate = replay(scenario, active)
            if oracle(scenario, active) != expected or expected != candidate.success:
                raise RuntimeError(
                    f"Static and replay results disagree for {scenario} {active}"
                )
            label = diagnosis(baseline, candidate)
            overall.add(game, label)
            by_budget[scenario.budget].add(game, label)
    return {
        "grid": grid,
        "case_size": 4,
        "fault_switches": FAULTS,
        "overall": overall.report(),
        "by_budget": {str(n): summary.report() for n, summary in by_budget.items()},
    }

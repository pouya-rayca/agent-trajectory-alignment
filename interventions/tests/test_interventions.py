import json
from itertools import permutations, product
from math import factorial
from pathlib import Path

import pytest

from interventions import FAULTS, RepairGame, Scenario, replay
from interventions.episode import oracle
from interventions.study import diagnosis, explain
from interventions.study import factorial as study


@pytest.mark.parametrize(
    "args",
    [
        (0, 0, False, 4),
        (1, 0, 1, 4),
        (1, 0, True, 3),
        (1, 0, True, 4, 0),
        (True, 1, False, 7),
    ],
)
def test_bad_world(args):
    with pytest.raises(ValueError):
        Scenario(*args)


def test_unknown_switch():
    with pytest.raises(ValueError):
        replay(Scenario(2, 0, False, 4), ["unknown"])


@pytest.mark.parametrize("size", [1, 3, 7])
def test_oracle_off_grid(size):
    for demand, bias, ack, budget in product(
        [1, 7, 9], [-30, 2], [True, False], [4, 7]
    ):
        scenario = Scenario(demand, bias, ack, budget, size)
        for mask in range(32):
            active = [f for i, f in enumerate(FAULTS) if mask & (1 << i)]
            outcome = replay(scenario, active)
            assert len(outcome.steps) <= budget
            assert outcome.success == oracle(scenario, active)


def test_exhausted_budget_prevents_commit():
    result = replay(Scenario(1, 0, False, 4), ["prefetch"])
    assert result.reserved == 1
    assert not result.committed
    assert not result.success


def test_acknowledgement_is_separate_from_side_effect():
    world = Scenario(5, 0, True, 6)
    result = replay(world, ["retry"])
    assert result.success
    assert result.steps[1].response == {"ack": False}
    assert result.steps[3].response["cases"] == 4
    assert result.steps[4].arguments["delta"] == -2
    assert replay(world, ["retry", "skip_audit"]).reserved == 4


def test_empty_game():
    game = RepairGame.simulate(Scenario(2, 1, True, 4), [])
    assert game.minimal_sets() == ((),)
    assert game.shapley() == {}
    assert game.interactions() == [{"repairs": (), "coefficient": 1}]


def test_nonmonotonicity_can_hide_winning_subsets():
    game = RepairGame.simulate(
        Scenario(1, 4, False, 4), ["prefetch", "stale", "rounding"]
    )
    assert game.values == (0, 1, 0, 0, 0, 0, 0, 1)
    assert game.minimal_sets() == (("prefetch",),)
    assert list(game.harms()) == [(("prefetch",), "stale"), (("prefetch",), "rounding")]


def test_restricted_games_equal_new_replays():
    scenario = Scenario(9, -2, True, 5)
    game = RepairGame.simulate(scenario, FAULTS)
    for mask in range(32):
        assert game.restrict(mask) == RepairGame.simulate(
            scenario, set(FAULTS) - set(game.names(mask))
        )


def test_all_binary_three_player_games():
    for values in product([0, 1], repeat=8):
        game = RepairGame(("a", "b", "c"), values)
        # Independent combinatorial definition based on strict set inclusion.
        wins = {frozenset(game.names(i)) for i, v in enumerate(values) if v}
        assert set(map(frozenset, game.minimal_sets())) == {
            s for s in wins if not any(t < s for t in wins)
        }
        for mask, value in enumerate(values):
            active = set(game.names(mask))
            assert (
                sum(
                    t["coefficient"]
                    for t in game.interactions()
                    if active.issuperset(t["repairs"])
                )
                == value
            )
        marginals = dict.fromkeys(game.players, 0)
        for order in permutations(game.players):
            selected = frozenset()
            for item in order:
                nxt = selected | {item}
                marginals[item] += (nxt in wins) - (selected in wins)
                selected = nxt
        assert game.shapley() == pytest.approx(
            {k: v / factorial(3) for k, v in marginals.items()}
        )
        assert sum(game.shapley().values()) == pytest.approx(values[-1] - values[0])


def test_default_example():
    explanation = explain(
        Scenario(5, 0, False, 5), ["prefetch", "rounding", "skip_audit"]
    )
    assert explanation["minimal_repairs"] == (("rounding",), ("prefetch", "skip_audit"))
    assert explanation["first_difference"]["stage"] == "prefetch"
    assert explanation["shapley"]["rounding"] == pytest.approx(2 / 3)


def exhaustive(a, b):
    # Enumerate every complete edit path, with no dynamic table.
    def walk(i, j, cost, first):
        if i == len(a) and j == len(b):
            yield cost, first
        if i < len(a):
            yield from walk(i + 1, j, cost + 2, first or a[i])
        if j < len(b):
            yield from walk(i, j + 1, cost + 2, first or b[j])
        if i < len(a) and j < len(b):
            increment = (
                3 if a[i].tool != b[j].tool else int(a[i].arguments != b[j].arguments)
            )
            same = not increment and a[i].response == b[j].response
            yield from walk(
                i + 1, j + 1, cost + increment, first if same else first or b[j]
            )

    paths = list(walk(0, 0, 0, None))
    cost = min(c for c, _ in paths)
    return {s.owner for c, s in paths if c == cost and s is not None}


@pytest.mark.parametrize(
    "active",
    [
        [],
        ["prefetch"],
        ["skip_audit"],
        ["stale", "retry"],
        ["prefetch", "skip_audit", "rounding"],
        FAULTS,
    ],
)
def test_ties_against_all_paths(active):
    world = Scenario(5, -4, True, 6)
    a, b = replay(world), replay(world, active)
    assert set(diagnosis(a, b)["optimal_stages"]) == exhaustive(a.steps, b.steps)


def test_recorded_study():
    expected = json.loads((Path(__file__).parents[1] / "results.json").read_text())
    assert json.loads(json.dumps(study())) == expected

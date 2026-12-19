"""Exact cooperative game on interventions that disable policy faults."""

from dataclasses import dataclass
from math import comb

from .episode import FAULTS, replay


def subsets(mask):
    """All submasks, including the empty set, in descending integer order."""
    current = mask
    while True:
        yield current
        if not current:
            return
        current = (current - 1) & mask


@dataclass(frozen=True)
class RepairGame:
    """The bit at position i indicates that player i has been repaired."""

    players: tuple[str, ...]
    values: tuple[int, ...]

    def __post_init__(self):
        if len(set(self.players)) != len(self.players):
            raise ValueError("Expected distinct repair names")
        if len(self.values) != 1 << len(self.players) or any(
            v not in (0, 1) for v in self.values
        ):
            raise ValueError("Expected one binary outcome per subset")

    @classmethod
    def simulate(cls, scenario, faults):
        active = frozenset(faults)
        if active.difference(FAULTS):
            raise ValueError("Unknown policy switch")
        players = tuple(f for f in FAULTS if f in active)
        values = []
        for mask in range(1 << len(players)):
            remaining = [name for i, name in enumerate(players) if not mask & (1 << i)]
            values.append(int(replay(scenario, remaining).success))
        return cls(players, tuple(values))

    def restrict(self, repaired):
        """Fix some switches in the repaired position and reindex remaining bits."""
        if type(repaired) is not int or not 0 <= repaired < len(self.values):
            raise ValueError("Invalid subset")
        bits = [1 << i for i in range(len(self.players)) if not repaired & (1 << i)]
        remaining = self.names((len(self.values) - 1) ^ repaired)
        values = tuple(
            self.values[repaired | sum(b for j, b in enumerate(bits) if i & (1 << j))]
            for i in range(1 << len(bits))
        )
        return RepairGame(remaining, values)

    def names(self, mask):
        return tuple(f for i, f in enumerate(self.players) if mask & (1 << i))

    def minimal_sets(self):
        """Keep all inclusion-minimal winning coalitions, even in nonmonotone games."""
        winners = []
        for mask, value in enumerate(self.values):
            if value and not any(prior & mask == prior for prior in winners):
                winners.append(mask)
        return tuple(self.names(mask) for mask in winners)

    def single_hits(self):
        return tuple(name for i, name in enumerate(self.players) if self.values[1 << i])

    def harms(self):
        """Return edges where one more repair changes success into failure."""
        for i, name in enumerate(self.players):
            bit = 1 << i
            for mask, value in enumerate(self.values):
                if not mask & bit and value and not self.values[mask | bit]:
                    yield self.names(mask), name

    def shapley(self):
        """Average each signed marginal over uniformly random repair orders."""
        n = len(self.players)
        scores = {}
        for i, player in enumerate(self.players):
            bit = 1 << i
            score = 0
            for mask in subsets((1 << n) - 1 - bit):
                effect = self.values[mask | bit] - self.values[mask]
                score += effect / (n * comb(n - 1, mask.bit_count()))
            scores[player] = score
        return scores

    def interactions(self):
        """Nonzero terms of the unique multilinear expansion around zero repairs."""
        coefficients = list(self.values)
        for i in range(len(self.players)):
            bit = 1 << i
            for mask in range(len(coefficients)):
                if mask & bit:
                    coefficients[mask] -= coefficients[mask ^ bit]
        return [
            {"repairs": self.names(mask), "coefficient": value}
            for mask, value in enumerate(coefficients)
            if value
        ]

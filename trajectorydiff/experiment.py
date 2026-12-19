"""Verify ambiguity counts against exhaustive edit scripts."""

import json
from itertools import product

from .audit import audit
from .model import analyze


def scripts(x, y, i=0, j=0, cost=0, witness=None):
    if i == len(x) and j == len(y):
        yield cost, witness
        return
    if i < len(x):
        yield from scripts(x, y, i + 1, j, cost + 2, witness or (i, "missing"))
    if j < len(y):
        yield from scripts(x, y, i, j + 1, cost + 2, witness or (i, "extra"))
    if i < len(x) and j < len(y):
        match = x[i] == y[j]
        first = witness if match else witness or (i, "tool")
        yield from scripts(x, y, i + 1, j + 1, cost + (0 if match else 3), first)


def experiment():
    sequences = [s for n in range(4) for s in product("ab", repeat=n)]

    def run(seq):
        return {"prompt": "v1", "steps": [[t, {}, 0] for t in seq]}

    errors = []
    ambiguous = 0
    for x, y in product(sequences, repeat=2):
        paths = list(scripts(x, y))
        best = min(c for c, _ in paths)
        labels = [w for c, w in paths if c == best]
        expected = set(labels) - {None}
        data = {"baseline": run(x), "candidate": run(y)}
        result = analyze(data)
        checked = audit(data, result)
        actual = {(r["prefix"], r["event"]) for r in checked["possible_first_events"]}
        if len(labels) > 1:
            ambiguous += 1
        if (
            expected != actual
            or len(labels) != checked["optimal_paths"]
            or result["edit_cost"] != best
        ):
            errors.append([x, y])
    return {
        "pairs": len(sequences) ** 2,
        "ambiguous": ambiguous,
        "disagreements": errors,
    }


if __name__ == "__main__":
    print(json.dumps(experiment(), sort_keys=True, allow_nan=False, indent=2))

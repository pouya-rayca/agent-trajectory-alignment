"""Minimum edit cost alignment of typed tool invocations."""

import json


def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(",", ":"), allow_nan=False)


def parse(run):
    out = []
    for tool, args, response in run["steps"]:
        if not isinstance(tool, str) or not tool or not isinstance(args, dict):
            raise ValueError("malformed call")
        out.append((tool, canonical(args), canonical(response)))
    return out


def pair(data):
    a, b = data["baseline"], data["candidate"]
    if (
        not isinstance(a["prompt"], str)
        or not a["prompt"]
        or a["prompt"] != b["prompt"]
    ):
        raise ValueError("prompt revision mismatch")
    x, y = parse(a), parse(b)
    if (len(x) + 1) * (len(y) + 1) > 2000000:
        raise ValueError("trace exceeds cell budget")
    return x, y


def moves(x, y, i, j):
    if i and j:
        a, b = x[i - 1], y[j - 1]
        if a[0] != b[0]:
            yield i - 1, j - 1, 3, "tool"
        elif a[1] != b[1]:
            yield i - 1, j - 1, 1, "arguments"
        else:
            yield i - 1, j - 1, 0, "match" if a[2] == b[2] else "observation"
    if i:
        yield i - 1, j, 2, "missing"
    if j:
        yield i, j - 1, 2, "extra"


def table(x, y):
    cost = [[0] * (len(y) + 1) for _ in range(len(x) + 1)]
    for i, row in enumerate(cost):
        for j in range(len(row)):
            if i or j:
                row[j] = min(cost[u][v] + w for u, v, w, _ in moves(x, y, i, j))
    return cost


def analyze(data):
    x, y = pair(data)
    cost = table(x, y)
    i, j = len(x), len(y)
    path = []
    while i or j:
        u, v, _, tag = next(
            m for m in moves(x, y, i, j) if cost[m[0]][m[1]] + m[2] == cost[i][j]
        )
        path.append(
            {
                "baseline": u if i != u else None,
                "candidate": v if j != v else None,
                "event": tag,
            }
        )
        i, j = u, v
    path.reverse()
    return {
        "edit_cost": cost[-1][-1],
        "alignment": path,
        "first_difference": next((r for r in path if r["event"] != "match"), None),
    }

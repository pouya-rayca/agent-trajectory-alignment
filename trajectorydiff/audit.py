"""Count optimal edit paths with saturation at one million. Walk backward through all optimal predecessors to identify every possible first divergence following a matching prefix. Multiple paths can share one witness."""

from .model import moves, pair, table


def audit(data, result):
    x, y = pair(data)
    cost = table(x, y)
    bound = 1000000
    counts = [[0] * len(row) for row in cost]
    counts[0][0] = 1
    for i in range(len(x) + 1):
        for j in range(len(y) + 1):
            if not (i or j):
                continue
            counts[i][j] = min(
                bound + 1,
                sum(
                    counts[u][v]
                    for u, v, w, _ in moves(x, y, i, j)
                    if cost[u][v] + w == cost[i][j]
                ),
            )
    prefix = 0
    for a, b in zip(x, y):
        if a != b:
            break
        prefix += 1
    stack = [(len(x), len(y))]
    seen = set()
    witnesses = set()
    while stack:
        i, j = stack.pop()
        if (i, j) in seen:
            continue
        seen.add((i, j))
        for u, v, w, tag in moves(x, y, i, j):
            if cost[u][v] + w != cost[i][j]:
                continue
            if tag != "match" and u == v and u <= prefix:
                witnesses.add((u, tag))
            stack.append((u, v))
    n = counts[-1][-1]
    return {
        "optimal_paths": min(n, bound),
        "saturated": n > bound,
        "possible_first_events": [
            {"prefix": k, "event": t} for k, t in sorted(witnesses)
        ],
    }

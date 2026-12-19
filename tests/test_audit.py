from trajectorydiff.audit import audit


def test_retry():
    a = ["read", {}, 1]
    d = dict(
        baseline=dict(prompt="p", steps=[a]), candidate=dict(prompt="p", steps=[a, a])
    )
    r = audit(d, {})
    assert r["optimal_paths"] == 2
    assert r["possible_first_events"] == [dict(prefix=i, event="extra") for i in [0, 1]]


def test_saturation():
    a = ["read", {}, True]
    d = dict(
        baseline=dict(prompt="v", steps=[a] * 20),
        candidate=dict(prompt="v", steps=[a] * 40),
    )
    assert audit(d, {})["saturated"]

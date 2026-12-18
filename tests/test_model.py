import pytest

from trajectorydiff.model import analyze


def run(x, y):
    return analyze(
        {
            "baseline": {"prompt": "p", "steps": x},
            "candidate": {"prompt": "p", "steps": y},
        }
    )


a = ["read", {"x": 1, "y": 2}, 1]


@pytest.mark.parametrize(
    "b,tag",
    [
        (["read", {"y": 2, "x": 1}, 2], "observation"),
        (["read", {}, 1], "arguments"),
        (["write", {}, 1], "tool"),
    ],
)
def test_class(b, tag):
    assert run([a], [b])["first_difference"]["event"] == tag


def test_empty():
    assert run([], [])["first_difference"] is None
    assert run([], [a])["edit_cost"] == 2
    assert run([a], [])["first_difference"]["candidate"] is None


def test_versions():
    with pytest.raises(ValueError):
        analyze({"baseline": {"prompt": "a"}, "candidate": {"prompt": "b"}})

from trajectorydiff.experiment import experiment


def test_oracle():
    r = experiment()
    assert r["pairs"] == 225
    assert r["ambiguous"] > 0
    assert not r["disagreements"]

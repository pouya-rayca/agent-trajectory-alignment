# Experimental protocol

**Verify ambiguity counts against exhaustive edit scripts**

Generate every pair of binary tool sequences with at most three calls per side. Independently enumerate insertions, deletions and pairings without dynamic programming. Compare the minimum cost, number of optimum scripts and complete set of first divergence witnesses.

## Reproduction

```sh
python -m trajectorydiff.experiment > reproduced.json
python -m pytest -q tests/test_experiment.py tests/test_audit.py
```

Run these commands from the repository root. The study constructs its own cases in [experiment.py](../trajectorydiff/experiment.py). Editing the CLI example changes a separate run. Keep both inputs when reporting a discrepancy.

## Recorded observation

Exhaustive enumeration matched the dynamic program on all 225 short trace pairs. There were 80 cases with multiple optimal alignments.

[Inspect the recorded values](../examples/experiment.json). The numbers describe one scripted experiment. Signal strength, sampling scheme and input distribution constrain any extrapolation.

## A falsification exercise

Change only a result value while leaving the arguments fixed. The optimum cost should stay at zero and the event should be classified as an observation difference.

Keep the original file unchanged and write the altered data to `alternative.json`. Run the following comparison before inspecting any aggregate metric.

```sh
trajectory-diff examples/input.json > baseline.json
trajectory-diff alternative.json > alternative-report.json
diff -u baseline.json alternative-report.json
```

A nonzero diff exit status is expected when the output changes. Check which fields moved, whether the change propagated to the audit and whether it is consistent with the mechanism above.

## What to record in a replication

Include the exact Git revision, input, Python version, dependencies, random seed where applicable and both reports. Describe any excluded cases, changed denominators or unavailable metrics. Record a null result as carefully as a positive one.

Inspect prompt identity before interpreting a mismatch. A tool observation can differ on a zero-cost alignment because only intent enters the cost. The first changed response is a useful place to inspect the simulator state and input version.

# Trajectory Diff

Align tool-use traces to locate divergent decisions, missing calls and inconsistent observations.

## Research question

Where do two tool runs first diverge after accounting for retries? Dynamic programming globally aligns calls by tool name and canonical arguments. Identical calls cost zero, changed arguments cost one, a gap costs two and different tools cost three. Returned values are compared only after alignment to avoid using outcomes to infer intent.

## Run an experiment

Use Python 3.11 or 3.12. The example runs locally without API keys or a network connection after installation.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test]'
trajectory-diff examples/input.json
python -m pytest -q
```

[Input fixture](examples/input.json) · [Example output](examples/report.json) · [Implementation](trajectorydiff/model.py)

## Data and interpretation

Provide baseline and candidate records with matching nonempty prompt revision IDs. Steps are triples of tool name, JSON arguments and observed result. Indices start at zero. Object order is ignored. Array order and JSON numeric representation matter. Ties prefer diagonals, missing calls and then extra calls.

## Scope

A divergent observation can indicate changed state or nondeterminism. It does not assign responsibility. This offline comparator never executes recorded calls. Memory and runtime grow with the product of trace lengths. The example uses synthetic data. Its results are a check on the implementation and carry no empirical performance claim.

## Validation study

Distinguish ambiguous alignments from unique failure witnesses. Count optimal edit paths with saturation at one million. Walk backward through all optimal predecessors to identify every possible first divergence following a matching prefix. Multiple paths can share one witness.

See the [analysis](trajectorydiff/audit.py) and [regression cases](tests/test_audit.py). The command includes these results under `audit`.

## Reproduce the experiment

**Verify ambiguity counts against exhaustive edit scripts**

Generate every pair of binary tool sequences with at most three calls per side. Independently enumerate insertions, deletions and pairings without dynamic programming. Compare the minimum cost, number of optimum scripts and complete set of first divergence witnesses.

```sh
python -m trajectorydiff.experiment
```

[Experiment code](trajectorydiff/experiment.py) · [Recorded results](examples/experiment.json) · [Checks](tests/test_experiment.py)

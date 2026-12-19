# Finding the first defensible difference between agent traces

[![Tracked source bytes by language, including tests](docs/source-bytes.svg)](#implementation-map)

A retry can shift every subsequent call by one row. A line-by-line comparison then turns one extra action into dozens of apparent failures. The aligner compares entire sequences and records ambiguity when more than one explanation fits.

Align tool-use traces to locate divergent decisions, missing calls and inconsistent observations. The package runs as a Python command or as a local experiment service. The included study uses synthetic examples.

```mermaid
flowchart LR
    A["Versioned traces"]
    B["Canonical arguments"]
    C["Minimum edit table"]
    D["Optimal predecessor graph"]
    E["First divergence witnesses"]
    A --> B --> C --> D --> E
```

## Interactive explorer

**[Inspect alignments with Vue 3](explorer/README.md)**

Compare the best alignment with other plausible explanations, inspect the first disagreement, and change the temperature of the path distribution. The bundled synthetic example runs locally. Imported JSON stays in the browser.

```sh
cd explorer
npm ci
npm test
npm start
```

## Additional analysis

**[How uncertain is the first divergence?](docs/advanced-engine.md)**

A deterministic alignment can disguise the fact that many explanations have similar edit costs. The [Go implementation](engines/main.go) assigns a Gibbs distribution to every complete edit path. Its output includes the probability of each possible first difference, posterior gap probabilities and path entropy.

```sh
go run ./engines < examples/input.json
```

[Go implementation](engines/main.go) · [Test cases](engines/main_test.go) · [Example result](engines/result.json)

## Implementation map

The chart counts bytes in tracked source and test files by extension. It excludes data, documentation, lockfiles and workflow configuration. Rebuild it from the repository root with `python scripts/source_bytes.py` after staging new files. GitHub Linguist uses its own classification rules.

| Language | Module | Responsibility |
| --- | --- | --- |
| Python | [Model](trajectorydiff/model.py) · [FastAPI](trajectorydiff/service.py) | Research computation and experiment API |
| Go | [Batch client](cmd/batch/batch.go) | Concurrent submissions with ordered receipts |
| Rust | [Independent calculation](native/check.rs) | Recompute selected measurements from tabular observations |
| Java | [Comparison utility](native/Compare.java) | Validate keys and numerical tolerances |
| SQL | [SQLite schema](trajectorydiff/schema.sql) | Transactional storage and windowed comparisons |
| Shell | [Verification script](scripts/check.sh) | Build and run the cross-language checks |

## Run the study

Use Python 3.11 or 3.12 from the repository root.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test,service]'
trajectory-diff examples/input.json
python -m trajectorydiff.experiment
python -m pytest -q
```

The first command after installation reads [this input](examples/input.json) and writes a JSON report to standard output. The second runs the [controlled study](trajectorydiff/experiment.py). Compare your output with the [reference report](examples/report.json) and [recorded experiment](examples/experiment.json). Minor floating-point differences can occur across numerical libraries.

## What to look for

Exhaustive enumeration matched the dynamic program on all 225 short trace pairs. There were 80 cases with multiple optimal alignments.

Inspect prompt identity before interpreting a mismatch. A tool observation can differ on a zero-cost alignment because only intent enters the cost. The first changed response is a useful place to inspect the simulator state and input version.

## Read the implementation

| Question | Start here |
| --- | --- |
| Which assumptions drive the result? | [Derivation, worked example and failure modes](docs/methods.md) |
| What does the estimator actually compute? | [Core implementation](trajectorydiff/model.py) and [audit](trajectorydiff/audit.py) |
| Which checks are independent? | [Verification protocol](docs/verification.md) and [Rust computation](native/check.rs) |
| How are runs stored and compared? | [Architecture and transaction model](docs/architecture.md) |
| How do I replay a batch? | [Operator guide](docs/operations.md) |
| How do I challenge the assumptions? | [Tests](tests) and [experiment design](docs/experiment.md) |

## Scope and provenance

A divergent observation can indicate changed state or nondeterminism. It does not assign responsibility. This offline comparator never executes recorded calls. Memory and runtime grow with the product of trace lengths. The example uses synthetic data. Its results are a check on the implementation and carry no empirical performance claim.

This research prototype includes AI-assisted code and documentation. The model, audit, experiment and Rust calculation are specific to this project. The local run service, Go client and Java comparison utility follow a shared implementation across the portfolio so each repository can run independently.

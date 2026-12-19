# Which retry was the extra call?

[Project overview](README.md) · [Baseline report](examples/report.json) · [Method notes](docs/methods.md) · [Model tests](tests/test_model.py)

## An ambiguity with a closed-form answer

Take the read from the [inventory fixture](examples/input.json). Repeat it *n* times in the baseline and *n* + 1 times in the candidate. Keep the tool, arguments and response identical on every invocation. Both traces retain the same prompt revision.

| Baseline reads | Candidate reads | Minimum cost | Optimal paths | Matching calls before first difference |
|---:|---:|---:|---:|---|
| 1 | 2 | 2 | 2 | 0 or 1 |
| 2 | 3 | 2 | 3 | 0 through 2 |
| 3 | 4 | 2 | 4 | 0 through 3 |
| 5 | 6 | 2 | 6 | 0 through 5 |

A path needs at least one insertion because the lengths differ. One insertion costs two, and all other calls can match at zero cost. Any of the candidate positions can absorb the insertion. This proves there are exactly *n* + 1 optima in this example.

```text
baseline     —  R  R      R  —  R      R  R  —
candidate    R  R  R      R  R  R      R  R  R
prefix          0            1            2
```

## Reproduce the comparison

After [installing the project](README.md#run-the-study), run this block from the repository root. It works on copies of the synthetic fixture and leaves the original files unchanged.

```sh
python - <<'PYTHON'
import json
from copy import deepcopy
from pathlib import Path
from trajectorydiff.model import analyze
from trajectorydiff.audit import audit

data = json.loads(Path("examples/input.json").read_text())
for repeats in (1, 2, 3, 5):
    d = deepcopy(data)
    step = d["baseline"]["steps"][1]
    d["baseline"]["steps"] = [step] * repeats
    d["candidate"]["steps"] = [step] * (repeats + 1)
    result = analyze(d)
    checks = audit(d, result)
    print(repeats, result["edit_cost"], checks["optimal_paths"],
          [x["prefix"] for x in checks["possible_first_events"]])
PYTHON
```

## How to describe the difference

A review can safely say that the candidate made one extra read. Choosing an exact insertion position requires additional evidence, such as a request identifier or a retry marker. Record the full set of possible prefixes when passing the finding to a human reviewer.

When the response alone changes, the [edit rule](trajectorydiff/model.py) gives the pair zero alignment cost but marks it as an observation change. A changed response may reflect the environment. The trace alone cannot identify its cause.

The [enumeration study](examples/experiment.json) flags ambiguity in 80 of 225 pairs. For paths close to the optimum, inspect the [temperature-dependent analysis](docs/advanced-engine.md). Its probability mass follows the chosen costs and temperature. It has no empirical calibration to the true location of an error.

## Trace the calculation

[Model](trajectorydiff/model.py) · [Audit](trajectorydiff/audit.py) · [Audit tests](tests/test_audit.py) · [Controlled experiment](trajectorydiff/experiment.py)

## Related experiment

[Counterfactual replay of interacting agent errors](interventions/README.md)

In a [controlled replay study](interventions/results.json), 2,883 synthetic episodes failed. Correcting the first aligned difference repaired 1,245, while a search across stages found a single repair for 2,329. Replaying a correction can also expose another failure.

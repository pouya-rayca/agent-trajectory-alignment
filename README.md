# Agent trajectory alignment

**An inventory agent writes seven units. Its reference run wrote eight. Which event would you investigate first?**

The candidate made an extra logging call. It also read a different value from the inventory tool. Both facts disappear inside a single pass or fail verdict. This project aligns the original traces, enumerates alternative explanations for the first difference and tests proposed repairs in a separate simulator.

[Case file](#inventory-case-file) · [Run locally](#run-the-study) · [Inspect alignment ties](#which-retry-was-extra) · [Open the explorer](#interactive-explorer) · [Test a repair](#would-fixing-the-first-difference-help) · [Verification](#verification-by-layer)

![Of 2,883 failed simulations, 1,245 recover at the first difference, another 1,084 admit a different single repair, and 554 have no one-stage fix.](figures/repair-outcomes.svg)

## Inventory case file

The [input](examples/input.json) records two runs of the same prompt revision, `inventory-v3`. Each step contains a tool name, an arguments object and an observed response. This is an offline comparison. Feeding a recorded write to the aligner never executes it.

```mermaid
sequenceDiagram
    participant B as Baseline
    participant T as Recorded tool behavior
    participant C as Candidate
    B->>T: List inventory
    T-->>B: a and b
    C->>T: List inventory
    T-->>C: a and b
    C->>T: Log checking
    B->>T: Read b
    T-->>B: 8
    C->>T: Read b
    T-->>C: 7
    B->>T: Write count 8
    C->>T: Write count 7
```

Read the two sides as separate histories. The diagram pairs the corresponding observations for review. It does not imply the agents shared a live inventory or ran in the displayed order.

A comparison by row would line up the baseline read with the candidate log, then the baseline write with the candidate read. Allowing one gap recovers the following [alignment](examples/report.json). Positions are zero-based.

| Baseline | Candidate | Event | Cost | Evidence |
|---:|---:|---|---:|---|
| 0 | 0 | Match | 0 | Both list the same keys |
| — | 1 | Extra | 2 | Only the candidate logs a message |
| 1 | 2 | Observation | 0 | Both read key `b` and receive different counts |
| 2 | 3 | Arguments | 1 | Both write the count they just observed |

The total cost is three. The first difference is the extra call. The first changed response to a shared request is the read. The first changed argument on a shared tool is the count in the write. A reviewer trying to explain the final quantity should keep all three distinctions.

An appropriate next test is to recover the inventory version behind each read. If both agents wrote the value returned to them, changing the write might hide a problem in data availability. The logs alone cannot tell whether the extra call delayed the read, the fixture changed or the tool responded nondeterministically.

## Run the study

Use Python 3.11 or 3.12 from the repository root. The command-line comparison has no external service dependency. The test and service extras install the optional run storage and integration checks.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[test,service]'
trajectory-diff examples/input.json
python -m trajectorydiff.experiment
python -m pytest -q
```

The inventory output should report an edit cost of 3, one optimal path and an extra event after a matching prefix of length 1. The [enumeration study](examples/experiment.json) should report 225 pairs, 80 ambiguous cases and an empty disagreement list. These are separate checks. The first compares two typed traces. The second runs a complete search over a small vocabulary to challenge the algorithm.

### Bring a trace pair

Set `baseline.prompt` and `candidate.prompt` to the same nonempty revision ID. Preserve operation order, including duplicate calls. Each `steps` entry is a triple. Arguments must be an object. The observed response can be any supported JSON value, including null.

```json
{
  "baseline": {
    "prompt": "counts-v2",
    "steps": [["read", {"key": "b"}, 8]]
  },
  "candidate": {
    "prompt": "counts-v2",
    "steps": [["read", {"key": "b"}, 7]]
  }
}
```

This minimal pair has total cost **zero** and an `observation` difference at index zero. A dashboard filtering out zero-cost pairs would lose it. Use `first_difference` to decide whether anything changed and `edit_cost` to describe how much the request sequences differ under this scoring rule.

The [parser](trajectorydiff/model.py) canonicalizes object keys and preserves array order. Treat numeric representation carefully across runtimes. For example, Python serializes the parsed values 1 and 1.0 differently. Preserve large identifiers as strings when the producing system supports that convention. Record model, simulator and data versions alongside each trace. Matching prompt IDs alone cannot guarantee that the two environments agree.

## How the aligner spends its three units

Imagine both traces as streams. A grid cell records the smallest cost after consuming a prefix of each stream. Only three predecessor cells can lead into the next position.

```mermaid
flowchart TD
    A[Baseline step] -->|Missing costs 2| T[Minimum prefix cost]
    B[Candidate step] -->|Extra costs 2| T
    C[Paired steps] --> D{Call comparison}
    D -->|Same request costs 0| T
    D -->|New arguments cost 1| T
    D -->|Different tools cost 3| T
```

The [dynamic program](trajectorydiff/model.py) starts at zero. The top row and left column each advance by two per step because one stream is still empty. Here is the full table for the inventory pair. Row headings denote the last baseline call consumed. Column headings denote the last candidate call consumed.

| Prefix | Empty | List | Log | Read | Write |
|---|---:|---:|---:|---:|---:|
| Empty | 0 | 2 | 4 | 6 | 8 |
| List | 2 | 0 | 2 | 4 | 6 |
| Read | 4 | 2 | 3 | 2 | 4 |
| Write | 6 | 4 | 5 | 4 | 3 |

At the read/read cell the diagonal costs zero because the arguments match. Its predecessor has already absorbed the extra log for two units. At the final cell the write arguments change, adding one. Either route through an adjacent gap would cost six. Following the minimum backward therefore pairs the two writes.

The implementation prefers diagonal moves on ties, followed by missing and extra calls. This deterministic preference makes the displayed path reproducible. Another equally good path may support a different account of the first change. The [method notes](docs/methods.md) give the recurrence and its assumptions.

## Which retry was extra?

Suppose the baseline contains two identical reads and the candidate contains three. One candidate read must remain unmatched, but every position is interchangeable. Each of these branches costs two.

```mermaid
flowchart TB
    S[Two vs three] --> A[Extra at index 0]
    S --> B[Match first]
    B --> C[Extra at index 1]
    B --> D[Match second]
    D --> E[Extra at index 2]
    A --> F[Match twice]
    C --> G[Match once]
    F --> H[Total cost 2]
    G --> H
    E --> H
```

The [audit](trajectorydiff/audit.py) counts minimum-cost paths and separately collects their possible first events. It traverses optimal predecessors backward from the final cell. A divergent edge can start the disagreement only when its source lies on a fully matching prefix. Many complete paths can share that edge, so counting distinct first events and counting paths answer different questions.

Path counts saturate at one million. When `saturated` is true, treat the displayed number as a lower bound. The witness search follows the predecessor graph independently of the count cap. For a closed-form check, extend the example to five baseline reads and six candidate reads. Exactly six paths attain cost two. The [replication guide](RESEARCH.md) generates these cases directly from the inventory fixture.

## Beyond exact ties

The [Go engine](engines/main.go) weights every complete path by exp(−cost / temperature). Low temperatures favor cheaper paths. Increasing temperature gives more weight to alternatives. The input stays fixed throughout.

```sh
go run ./engines -temperature 1 < examples/input.json
go run ./engines -temperature 0.1 < examples/input.json
go test ./engines
```

At temperature 1 the [recorded result](engines/result.json) assigns **90.76%** probability to leaving the candidate log unmatched and **84.03%** to an extra call after one exact match being the first difference. Some paths leave the log unmatched after diverging earlier. This explains why the first figure exceeds the second.

```mermaid
flowchart TD
    S[Start of both traces] --> A[All paths to a cell]
    S --> B[Exact matching prefix only]
    A --> C[Weight of an edit anywhere]
    B --> D[Weight of a first edit]
    E[All suffixes from destination] --> C
    E --> D
    C --> F[Divide by total path weight]
    D --> F
    F --> G[Gap and first-event probabilities]
```

The forward and backward calculations work in log space. Expected cost is approximately 4.0271, above the minimum of three because more expensive paths still carry weight. Path entropy is about 1.3379 nats. The probability of no divergence plus every first-event probability must sum to one. The [engine notes](docs/advanced-engine.md) derive that identity and the [Go tests](engines/main_test.go) exercise it across temperatures.

These probabilities describe uncertainty within the specified cost model. Nothing in the example calibrates them against human labels or the probability that a particular agent made a mistake.

## Interactive explorer

Use Node.js 20 or later for the [Vue explorer](explorer/README.md). The [bundled case](explorer/sample.json) includes three temperatures so you can inspect the inventory pair without compiling the numerical engine.

```sh
cd explorer
npm ci
npm test
npm start
```

Open the viewer at `http://127.0.0.1:4292`, select **Extra call after 1**, then compare **Different tool after 1**. Switch to temperature 3 and observe the expected cost while the selected minimum-cost path remains fixed. Enable **Changes only** to keep the changed read visible.

Imported bundles stay in browser memory. The viewer validates array shapes, indexing and probability totals. Artifacts from unrelated inputs of the same length can still pass structural checks. Generate the alignment and temperature runs together. Retain the original command-line outputs when inspecting high-precision numeric values.

## Would fixing the first difference help?

The [intervention study](interventions/README.md) supplies a controlled setting where repairs have a defined meaning. An agent must reserve exactly enough whole cases to meet demand and commit before it runs out of tool calls. The simulator can disable a redundant read, a stale snapshot, incorrect rounding, a duplicate reservation after a lost acknowledgment or a skipped audit.

```sh
python -m interventions explain
python -m interventions study
python -m pytest -q interventions/tests
```

The default scenario needs five units packed four per case. The agent reads twice, rounds down and reserves one case. Removing the extra read leaves the wrong quantity unchanged. Correcting rounding fixes the order. A second solution removes the extra read and restores the audit, giving the agent enough budget to inspect, adjust and commit.

| Result from the [full grid](interventions/results.json) | Episodes |
|---|---:|
| Simulated trajectories | 6,144 |
| Failed trajectories | 2,883 |
| Failures rescued by the selected first-stage repair | 1,245 |
| Failures rescued by some first-stage repair across alignment ties | 1,305 |
| Failures rescued by some single repair anywhere | 2,329 |
| Failures with a successful repair set that loses after one additional repair | 377 |

The [implementation](interventions/) reruns downstream decisions from a reset simulator. The single-repair search has access to intervention outcomes that a trace reader lacks. The gap quantifies how much an exclusive focus on first differences can miss under the specified mechanisms. It provides no estimate of real agent reliability.

For a more demanding regression case, run the following variant with a four-call limit.

```sh
python -m interventions explain --demand 1 --bias 4 --budget 4 --faults prefetch stale rounding
```

At one unit of demand, the stale snapshot reports five. Rounding down accidentally gives the correct one case. Removing the prefetch lets the agent inspect and commit in time. Fixing only the stale read after removing the prefetch makes the agent round one unit down to zero cases. The correction consumes its last available call and the order never commits. Look at `harmful_edges` in the output to identify such reversals. In this example, a set of repairs can succeed even when a larger set fails.

## Verification by layer

* **Edit semantics.** The [exhaustive study](trajectorydiff/experiment.py) enumerates every script for 15 short strings over two tools, including the empty string. Its 225 ordered comparisons check costs, optimal counts and first-event sets. Use the [targeted tests](tests) for response and argument behavior outside that alphabet.
* **Independent cost check.** The [Rust calculation](native/check.rs) retains two rolling rows and consumes tool and argument codes from the [projection](trajectorydiff/reference.py). It cannot verify response labels because the projection omits responses. Follow the [verification guide](docs/verification.md) to compare reports.
* **Reproducible runs.** The [service guide](docs/operations.md) covers batch submission and retries. The [transaction model](docs/architecture.md) explains immutable identifiers. Give each changed input a new ID and retain the original bundle.
* **Scale.** The full grid grows with the product of the trace lengths plus their boundary rows. Python rejects grids over two million cells. Splitting a trace into windows changes which gaps can cross a boundary. Document any segmentation and test the overlap before treating local differences as global ones.

Read the [experiment protocol](docs/experiment.md) before extending the cost model. The examples are synthetic. Code and documentation include AI assistance. The alignment, audit, experiment and Rust calculation are specific to this project. The run service, Go batch client and Java comparison utility use a shared portfolio design.

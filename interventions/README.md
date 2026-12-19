# If we repair the first difference, does the agent succeed?

A tool trace tells us where an agent departed from a reference. A controlled replay can ask what would happen if the agent changed that decision. These two questions give different answers even when every observation is deterministic.

In a grid of 6,144 simulated episodes, 2,883 failed. Repairing the policy stage associated with the first aligned difference rescued **1,245** of them. A search over all single repairs rescued **2,329**. Even choosing the most helpful first difference across every equally cheap alignment could only rescue 1,305.

[Recorded study](results.json) · [Simulator](episode.py) · [Repair analysis](repairs.py) · [Alignment comparison](study.py) · [Tests](tests/test_interventions.py)

## Run from the repository root

The simulator and study use Python 3.11 or later and the repository's [trace aligner](../trajectorydiff/model.py). All tools are local functions with in-memory state. The study has no random draws, model downloads or external actions.

```sh
python -m interventions explain
python -m interventions explain --demand 1 --bias 4 --budget 4 --faults prefetch stale rounding
python -m interventions study > measured.json
python -m pytest -q interventions/tests
```

The first command prints a trace pair, the first observed difference, every repair outcome, minimal successful sets, signed marginal contributions and interactions. The second isolates an example where two errors cancel. The tests compare the computed grid with the recorded results.

## The task and the five interventions

A synthetic order asks for the smallest whole number of cases that can fill a demand in units. A correct run must commit the exact case count before exhausting the call budget. All calls cost one, including retries, corrections and the commit. The simulator resets the ledger for every replay and holds demand, snapshot error, acknowledgment status and budget fixed.

```mermaid
flowchart LR
    A[Optional prefetch] --> B[Read demand]
    B --> C[Convert units and reserve cases]
    C --> D{Retry after lost receipt?}
    D -->|Yes| E[Reserve again]
    D -->|No| F{Audit enabled?}
    E --> F
    F -->|Yes| G[Inspect and adjust if needed]
    G --> H[Commit]
    F -->|No| H
```

| Switch | Enabled policy | Repair |
|---|---|---|
| `prefetch` | Read live demand and discard the response | Remove the redundant read |
| `stale` | Use a snapshot with a fixed bias, clipped at zero units | Read live demand |
| `rounding` | Round the case count down | Round up |
| `retry` | Reserve again after losing the first acknowledgment | Leave the original reservation in place |
| `skip_audit` | Proceed directly to commit | Inspect the ledger and adjust any error |

A lost receipt always follows a successful reservation in this model. The retry rule therefore models duplicate execution. A different tool contract could reverse the preferred decision. Changing a switch reruns every downstream decision against the new state. Editing a line of the saved trace would miss those effects.

## A trace with two minimal repairs

In the default example, demand is five units, cases contain four units and the agent has five calls. The candidate reads twice, reserves one case and commits without checking. The aligned first difference is the extra read.

| Repaired stages | What changes | Outcome |
|---|---|---|
| Prefetch | More calls remain, but the wrong quantity is committed | Failure |
| Rounding | The order receives two cases | Success |
| Audit | Inspection and adjustment use the remaining calls before commit | Failure |
| Prefetch and audit | Removing the extra read leaves enough calls to correct and commit | Success |

The successful pair is inclusion-minimal even though another successful set has size one. A global minimum-size search alone would discard that explanation.

The second command illustrates the reverse effect. At one unit of demand, the stale snapshot reports five. Rounding down gives one case by accident. After removing the prefetch, four calls suffice to commit. Fixing **either** the stale read or the rounding rule in isolation then produces a quantity error and consumes the commit slot during adjustment. Repairing both restores success.

## Exact analysis

Let F contain the enabled fault switches and let v(S) equal one if replay succeeds when switches in S are repaired. The table contains every subset of F, with at most 32 entries.

* **Minimal repairs** retain winning sets with no winning strict subset. Testing only direct predecessors can fail when success is nonmonotone.
* **Harmful edges** record a winning subset that loses after one additional repair. At least one such edge appears in 377 of the 2,883 failed episodes. The harmful change can occur after earlier interventions.
* **Shapley scores** average the signed change in success when each repair is added to a uniformly random repair order. A predecessor set of size k among n switches has weight 1 / [n × C(n−1, k)]. The scores sum to the difference between fully repaired and original success.
* **Interaction coefficients** come from subset Möbius inversion. Summing the coefficients for subsets of S reconstructs v(S). For the first example, with binary repair indicators P, R and A for prefetch, rounding and audit, the expansion is R + PA − PRA. This gives scores of 1/6, 2/3 and 1/6 respectively.

### Handling ties in alignment

The comparison uses the existing aligner's first difference, including observation changes. The policy stage is the emitter of the candidate call, or the reference call if the candidate omitted it. If that stage has no enabled switch, the proposed repair has no effect. This is a deliberately simple localization heuristic. A changed tool argument can originate several steps before the call that reveals it.

To find every possible first stage, walk the common prefix of identical calls. At each position, test whether the cost of a divergent edge plus the optimal remaining edit cost equals the global optimum. One dynamic table on the reversed traces supplies all suffix costs. Of the failed episodes, 774 admit more than one first stage. Every tie choice leads to a successful repair in 1,044 failures and at least one choice succeeds in 1,305.

## Results by call budget

The study crosses demand from 1 through 8 units, snapshot offsets of −4, 0 and +4, both receipt outcomes, four budgets and every binary switch configuration. The case size is four. Each budget has 1,536 episodes. Rates below use failures **within each row** as the denominator.

| Calls | Failures | First aligned stage | Uniform enabled switch | Largest Shapley score | Best one-switch repair |
|---:|---:|---:|---:|---:|---:|
| 4 | 1,105 | 38.28% | 31.56% | 62.62% | 62.62% |
| 5 | 783 | 44.06% | 48.30% | 84.55% | 85.82% |
| 6 | 537 | 48.60% | 59.42% | 93.85% | 94.41% |
| 7 | 458 | 47.16% | 61.19% | 100% | 100% |
| All | 2,883 | 43.18% | 46.00% | 80.33% | 80.78% |

Uniform selection and tied maximum scores use exact expected hit rates. The uniform baseline knows which switches are active. Shapley ranking additionally sees all counterfactual outcomes. The best single repair only needs single-switch replays. These methods have unequal access to evidence. If one immediate fix is the objective and replay is available, checking each singleton directly is cheaper than constructing the full game.

## Verification and limits

A separate static oracle computes the final quantity and call requirement algebraically. It checks every configuration before aggregation. Tests also enumerate complete edit paths for short examples, verify scores by enumerating all repair orders for all 256 three-player binary games, and compare restricted outcome tables with fresh replay.

The grid weights its configurations equally. The frequencies describe this designed simulator, with no sampling claim about deployed agents. In a real trace, hidden state, tool nondeterminism, missing interventions and an unknown policy can prevent identification. A successful replay establishes a sufficient repair under the specified mechanism and fixed scenario. It does not establish a unique cause of an observed production failure.

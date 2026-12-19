# Finding the first defensible difference between agent traces

Where do two tool runs first diverge after accounting for retries? Dynamic programming globally aligns calls by tool name and canonical arguments. Identical calls cost zero, changed arguments cost one, a gap costs two and different tools cost three. Returned values are compared only after alignment to avoid using outcomes to infer intent.

## Mathematical model

$$
D_{ij}=\min\{D_{i-1,j}+2, D_{i,j-1}+2,D_{i-1,j-1}+c(i,j)\}
$$

Compare a single read with two identical reads. The extra call could precede the matched read or follow it. Both scripts cost two. The selected display path is deterministic, but the audit returns two possible first-event positions. Blaming a particular retry would require additional state evidence.

## Input contract

Provide baseline and candidate records with matching nonempty prompt revision IDs. Steps are triples of tool name, JSON arguments and observed result. Indices start at zero. Object order is ignored. Array order and JSON numeric representation matter. Ties prefer diagonals, missing calls and then extra calls.

Read the [complete JSON fixture](../examples/input.json) alongside the [input handling code](../trajectorydiff/model.py). Keep the fixture order when comparing the saved output. If a data transformation changes units, document the conversion before fitting or replaying the model.

## Why this validation design

Count optimal edit paths with saturation at one million. Walk backward through all optimal predecessors to identify every possible first divergence following a matching prefix. Multiple paths can share one witness.

Inspect prompt identity before interpreting a mismatch. A tool observation can differ on a zero-cost alignment because only intent enters the cost. The first changed response is a useful place to inspect the simulator state and input version.

## Cost and failure modes

The Python audit retains the full grid and caps path counts. The Rust cost check keeps only adjacent rows. Exhaustive enumeration is deliberately restricted to short strings because the number of scripts grows combinatorially.

A divergent observation can indicate changed state or nondeterminism. It does not assign responsibility. This offline comparator never executes recorded calls. Memory and runtime grow with the product of trace lengths. The example uses synthetic data. Its results are a check on the implementation and carry no empirical performance claim.

[Study protocol](experiment.md) · [Cross-language verification](verification.md)

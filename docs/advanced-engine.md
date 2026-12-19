# How uncertain is the first divergence?

A deterministic alignment can disguise the fact that many explanations have similar edit costs. The [Go implementation](../engines/main.go) assigns a Gibbs distribution to every complete edit path. Its output includes the probability of each possible first difference, posterior gap probabilities and path entropy.

```sh
go run ./engines -temperature 1 < examples/input.json
go run ./engines -temperature 0.1 < examples/input.json
go test ./engines
```

The example assigns about 0.840 probability to an extra action after one matching step at temperature 1. This describes the specified cost model. It does not estimate a real agent's probability of making an error.

## Model

For path p with cost C(p), its unnormalized weight is exp(−C(p)/T). Insertion and deletion cost 2, different tools cost 3, different arguments cost 1, and an observation change costs zero. An observation change still counts as a divergence. The prompt revisions must agree.

```mermaid
flowchart LR
    S[Source] --> F[Forward log partition]
    F --> E[Candidate edit]
    E --> B[Backward log partition]
    B --> Z[Sink]
    P[Exact match prefix] --> E
```

The forward value at a cell sums all incoming path weights. The backward value sums all possible suffixes. Multiplying both by the weight of a connecting edge and dividing by the full partition gives its marginal probability. Summing those marginals over events yields expected counts. Entropy in nats equals log Z plus expected cost divided by T.

For first-event probabilities there is only one possible matching prefix, so its weight is one. Using the full forward partition would count paths that already diverged. The no-divergence probability plus all first-event probabilities must equal one. This identity is tested across multiple temperatures and trace lengths.

## Limits and sensitivity

The full grid uses two arrays of float64 values and rejects inputs above two million cells. The computation runs in O(nm) time apart from string comparisons and output sorting. Arguments are canonicalized with Go's JSON encoder while retaining numeric text. Exact numeric representations matter.

Very low temperatures emphasize the least expensive alignments. Two interchangeable retries can still have equal mass, with a limiting entropy of log 2. Compare the first two explanations across several temperatures before reporting a single witness.

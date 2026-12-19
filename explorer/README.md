# Trace explorer

A local Vue 3 interface for comparing a minimum-cost tool alignment with the distribution over all alignments. It reads the [Python report](../examples/report.json) and [Go posterior](../docs/advanced-engine.md) for a shared pair of traces. The embedded [inventory example](sample.json) includes three temperatures so you can inspect a result before running either estimator.

## Start the viewer

From this directory, with Node.js 20 or later, run the following.

```sh
npm ci
npm test
npm start
```

Open [the viewer](http://127.0.0.1:4292). Set `PORT` to change the loopback port. Vue is served locally from the pinned dependency. The server exposes only the application files. The browser reads imports in memory without uploading the bundle or persisting it in local storage.

## Walk through the example

1. At temperature 1, select **Extra call after 1**. The candidate inserted a log call. Its 90.8% gap probability is larger than the 84.0% probability that this insertion was the first difference. Some paths include an earlier discrepancy.
2. Select **Different tool after 1**. The inspector compares the two calls immediately after the common prefix. This alternative can differ from the selected optimal path.
3. Switch to temperature 3. More expensive alignments now receive more weight. The expected cost and entropy change while the optimal alignment remains fixed.
4. Enable **Changes only** and inspect the read observation. A changed response still costs zero because the edit model aligns tool intent. The event remains visible.

## Import another case

From the repository root with the Python package installed and Go available, create a bundle. Substitute your own input for the example in every command.

```sh
trajectory-diff examples/input.json > explorer/alignment.local.json
go run ./engines -temperature 0.1 < examples/input.json > explorer/cold.local.json
go run ./engines -temperature 1 < examples/input.json > explorer/warm.local.json
python explorer/bundle.py examples/input.json explorer/alignment.local.json \
  0.1=explorer/cold.local.json 1=explorer/warm.local.json > explorer/study.local.json
```

Select **Open bundle** and choose `study.local.json`. The temperature buttons select precomputed runs. No interpolation or refitting occurs. The fixture uses an additional run at temperature 3.

## Bundle contract

| Field | Source | Requirements |
| --- | --- | --- |
| `input` | Original input JSON | Baseline and candidate share a nonempty prompt revision. Each step is a triple of tool name, arguments object and observation. |
| `report` | Python CLI | The alignment covers both traces once in order, using null for absent calls. The edit cost agrees with its event labels. |
| `runs` | Array of 1–20 objects | Each entry has a distinct positive `temperature` and the complete Go report under `posterior`. |
| `posterior.first_events` | Go CLI | Each class and matching-prefix pair is unique. The probabilities and the no-divergence mass sum to one within numerical tolerance. |
| Gap vectors | Go CLI | One baseline missing probability per original baseline call and one candidate extra probability per original candidate call. |

Indices are zero-based. The viewer accepts up to 5,000 calls per trace and files up to 8 MiB. JSON numbers are displayed using JavaScript numeric precision. Retain the original CLI artifacts for exact decimal representations and large identifiers. Validation checks shape, indexing and mass consistency. It cannot establish that two same-length artifacts came from the same input. Generate them together and protect confidential tool outputs.

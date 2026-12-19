import test from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {validate, hypotheses, witness, pairDetails} from "../model.js";

const sample = JSON.parse(readFileSync(new URL("../sample.json",import.meta.url), "utf8"));

test("sample temperatures change posterior cost without changing the selected edit cost", () => {
  const d = validate(sample);
  const costs = d.runs.map(r => r.posterior.expected_cost);
  assert.ok(d.report.edit_cost <= costs[0] && costs[0] < costs[1] && costs[1] < costs[2]);
});

test("hypothesis indices follow paired prefixes independent of the selected alignment", () => {
  const d = validate(sample);
  const posterior = d.runs[1].posterior;
  const first = hypotheses(posterior)[0];
  const cells = pairDetails(d, posterior, witness(first));
  assert.equal(cells[0].call, null);
  assert.equal(cells[1].call[0], "log");
  assert.ok(cells[1].gap > first.probability);
  assert.deepEqual(witness({class:"missing", matching_prefix:2}), {
    baseline:2, candidate:null, event:"missing",
  });
});

test("identical empty traces have a single no-divergence hypothesis", () => {
  const trace = {prompt:"p", steps:[]};
  const d = validate({
    input:{baseline:trace,candidate:trace},
    report:{alignment:[],edit_cost:0},
    runs:[{temperature:1,posterior:{
      path_entropy_nats:0,expected_cost:0,baseline_missing_probability:[],
      candidate_extra_probability:[],no_divergence_probability:1,first_events:[],
    }}],
  });
  assert.equal(witness(hypotheses(d.runs[0].posterior)[0]), null);
});

for (const [failure, mutate] of Object.entries({
  "incompatible prompt": d => d.input.baseline.prompt = "v2",
  "repeated temperature": d => d.runs.push(d.runs[0]),
  "bad gap probability": d => d.runs[0].posterior.candidate_extra_probability[1] = -1,
  "unbalanced distribution": d => d.runs[1].posterior.first_events.pop(),
  "unknown event": d => d.report.alignment[1].event = "skipped",
  "misaligned index": d => d.report.alignment[1].candidate = 3,
})) {
  test("rejects " + failure, () => {
    const d = structuredClone(sample);
    mutate(d);
    assert.throws(() => validate(d));
  });
}

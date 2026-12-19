// Pure validation and view-model functions for trace bundles.
export const labels = Object.freeze({
  match: "Match", extra: "Extra call", missing: "Missing call",
  tool: "Different tool", arguments: "Arguments", observation: "Observation",
});
const costs = { match: 0, extra: 2, missing: 2, tool: 3, arguments: 1, observation: 0 };

function expect(condition, message) {
  if (!condition) throw new Error(message);
}
function probability(value) {
  // Permit only rounding noise from the log-space forward/backward recurrence.
  return Number.isFinite(value) && value >= -1e-7 && value <= 1 + 1e-7;
}
function traceSteps(trace) {
  expect(Array.isArray(trace?.steps), "Each trace needs a steps array.");
  expect(trace.steps.length <= 5000, "Display limit is 5,000 calls per trace.");
  for (const step of trace.steps) {
    expect(Array.isArray(step) && step.length === 3 && typeof step[0] === "string"
      && step[0] && step[1] && typeof step[1] === "object" && !Array.isArray(step[1]),
      "Each call needs a tool name, an arguments object and an observation.");
  }
  return trace.steps;
}
function verifyAlignment(report, n, m) {
  expect(Array.isArray(report?.alignment), "Missing Python alignment.");
  let i = 0, j = 0, cost = 0;
  for (const row of report.alignment) {
    expect(row && Object.hasOwn(labels, row.event), "Unknown alignment event.");
    const left = row.event === "extra" ? null : i++;
    const right = row.event === "missing" ? null : j++;
    expect(row.baseline === left && row.candidate === right,
      "The alignment contains an invalid call index or gap.");
    cost += costs[row.event];
  }
  expect(i === n && j === m, "The alignment does not cover both input traces.");
  expect(cost === report.edit_cost, "The event costs differ from the reported edit cost.");
}
function verifyRun(run, n, m) {
  expect(Number.isFinite(run?.temperature) && run.temperature > 0, "Invalid temperature.");
  const p = run.posterior;
  expect(Number.isFinite(p?.path_entropy_nats) && p.path_entropy_nats >= 0
    && Number.isFinite(p?.expected_cost) && p.expected_cost >= 0,
    "The posterior needs a finite entropy and expected cost.");
  for (const [vector, size] of [[p.baseline_missing_probability, n], [p.candidate_extra_probability, m]]) {
    expect(Array.isArray(vector) && vector.length === size && vector.every(probability),
      "Gap probabilities must have one valid entry per call.");
  }
  expect(probability(p.no_divergence_probability) && Array.isArray(p.first_events),
    "Missing first-event distribution.");
  const seen = new Set();
  let total = p.no_divergence_probability;
  for (const event of p.first_events) {
    const k = event?.matching_prefix, kind = event?.class;
    expect(Number.isInteger(k) && k >= 0 && k <= Math.min(n, m)
      && Object.hasOwn(labels, kind) && kind !== "match" && probability(event.probability)
      && (kind === "extra" || k < n) && (kind === "missing" || k < m),
      "Invalid first-event position, class or probability.");
    const key = k + "/" + kind;
    expect(!seen.has(key), "Duplicated first-event entry.");
    seen.add(key);
    total += event.probability;
  }
  expect(Math.abs(total - 1) < 1e-5, "First-event probabilities must sum to one.");
}
export function validate(data) {
  const {input, report, runs} = data ?? {};
  const left = traceSteps(input?.baseline), right = traceSteps(input?.candidate);
  expect(typeof input.baseline.prompt === "string" && input.baseline.prompt
    && input.baseline.prompt === input.candidate.prompt, "Prompt revisions must match.");
  verifyAlignment(report, left.length, right.length);
  expect(Array.isArray(runs) && runs.length && runs.length <= 20,
    "Include between one and twenty posterior runs.");
  for (const run of runs) verifyRun(run, left.length, right.length);
  expect(new Set(runs.map(r => r.temperature)).size === runs.length,
    "Temperatures must be distinct.");
  return {...data, runs: [...runs].sort((a,b) => a.temperature - b.temperature)};
}

export function hypotheses(posterior) {
  const events = [...posterior.first_events];
  if (posterior.no_divergence_probability > 0) {
    events.push({class:"match", matching_prefix:null, probability:posterior.no_divergence_probability});
  }
  return events.sort((a,b) => b.probability - a.probability);
}

// A first divergence follows k *paired matches*. It need not occur at
// alignment row k on the selected minimum-cost path.
export function witness(event) {
  const k = event.matching_prefix;
  if (k === null) return null;
  return {event:event.class,
    baseline:event.class === "extra" ? null : k,
    candidate:event.class === "missing" ? null : k};
}
export function pairDetails(data, posterior, pair) {
  if (!pair) return [];
  return ["baseline", "candidate"].map((side, i) => {
    const index = pair[side];
    const vector = i ? posterior.candidate_extra_probability : posterior.baseline_missing_probability;
    const call = index === null ? null : data.input[side].steps[index];
    return {side, index, call, gap: call ? vector[index] : null};
  });
}

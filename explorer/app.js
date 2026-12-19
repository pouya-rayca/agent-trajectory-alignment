import {createApp, computed, ref, shallowRef} from "/vue.js";
import {validate, hypotheses, witness, pairDetails, labels} from "./model.js";

createApp({
  setup() {
    const data = shallowRef(null), error = ref(""), filename = ref("");
    const runIndex = ref(0), onlyChanges = ref(false), selectedRow = ref(-1), hypothesis = shallowRef(null);
    const run = computed(() => data.value.runs[runIndex.value]);
    const posterior = computed(() => run.value.posterior);
    const events = computed(() => hypotheses(posterior.value));
    const pairs = computed(() => data.value.report.alignment.map((pair, i) => ({
      ...pair, i, details: pairDetails(data.value, posterior.value, pair),
    })).filter(r => !onlyChanges.value || r.event !== "match"));
    const selected = computed(() => hypothesis.value ? witness(hypothesis.value)
      : data.value.report.alignment[selectedRow.value]);
    const details = computed(() => pairDetails(data.value, posterior.value, selected.value));
    function setRun(index) {
      runIndex.value = index;
      hypothesis.value = null;
    }
    function choose(row) {
      selectedRow.value = row.i;
      hypothesis.value = null;
    }
    function install(payload, name) {
      const result = validate(payload);
      data.value = result;
      setRun(Math.max(0, result.runs.findIndex(r => r.temperature === 1)));
      onlyChanges.value = false;
      const first = result.report.alignment.findIndex(r => r.event !== "match");
      selectedRow.value = Math.max(0, first);
      filename.value = name;
      error.value = "";
    }
    async function example() {
      try {
        const response = await fetch("/sample.json");
        install(await response.json(), "Inventory demo");
      } catch (e) { error.value = e.message; }
    }
    async function open(event) {
      const file = event.target.files[0];
      if (!file) return;
      try {
        if (file.size > 8 * 1024 * 1024) throw new Error("Bundle exceeds 8 MiB.");
        install(JSON.parse(await file.text()), file.name);
      } catch (e) { error.value = e.message; }
      finally { event.target.value = ""; }
    }
    example();
    return {data, error, filename, runIndex, run, posterior, events, pairs, selected, details,
      onlyChanges, selectedRow, hypothesis, install, choose, setRun, open, example, labels,
      json: value => JSON.stringify(value, null, 2),
      percent: x => (100 * Math.max(0, Math.min(1, x))).toFixed(1) + "%"};
  },
}).mount("#app");

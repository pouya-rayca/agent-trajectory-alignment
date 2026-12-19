// Command engines computes a distribution over globally consistent edit paths.
package main

import (
	"bytes"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"math"
	"os"
	"sort"
)

type Call struct{ Tool, Arguments, Response string }

func (c *Call) UnmarshalJSON(raw []byte) error {
	var parts []any
	d := json.NewDecoder(bytes.NewReader(raw))
	d.UseNumber()
	if err := d.Decode(&parts); err != nil {
		return err
	}
	if len(parts) != 3 {
		return errors.New("expected [tool, arguments, result]")
	}
	tool, ok := parts[0].(string)
	if !ok || tool == "" {
		return errors.New("missing tool")
	}
	if _, ok := parts[1].(map[string]any); !ok {
		return errors.New("arguments must be a JSON object")
	}
	args, err := json.Marshal(parts[1])
	if err != nil {
		return err
	}
	result, err := json.Marshal(parts[2])
	if err != nil {
		return err
	}
	*c = Call{tool, string(args), string(result)}
	return nil
}

type Trace struct {
	Prompt string
	Steps  []Call
}
type Input struct{ Baseline, Candidate Trace }
type First struct {
	Prefix      int     `json:"matching_prefix"`
	Class       string  `json:"class"`
	Probability float64 `json:"probability"`
}
type Report struct {
	LogPartition   float64            `json:"log_partition"`
	Entropy        float64            `json:"path_entropy_nats"`
	ExpectedCost   float64            `json:"expected_cost"`
	ExpectedCounts map[string]float64 `json:"expected_events"`
	NoChange       float64            `json:"no_divergence_probability"`
	FirstEvents    []First            `json:"first_events"`
	Missing        []float64          `json:"baseline_missing_probability"`
	Extra          []float64          `json:"candidate_extra_probability"`
}
type Edge struct {
	row, col int
	event    string
	cost     float64
}

func classify(a, b Call) (string, float64) {
	switch {
	case a.Tool != b.Tool:
		return "tool", 3
	case a.Arguments != b.Arguments:
		return "arguments", 1
	case a.Response != b.Response:
		return "observation", 0
	default:
		return "match", 0
	}
}
func edges(a, b []Call, i, j int, visit func(Edge)) {
	if i < len(a) {
		visit(Edge{i + 1, j, "missing", 2})
	}
	if j < len(b) {
		visit(Edge{i, j + 1, "extra", 2})
	}
	if i < len(a) && j < len(b) {
		event, cost := classify(a[i], b[j])
		visit(Edge{i + 1, j + 1, event, cost})
	}
}
func logAdd(a, b float64) float64 {
	if a < b {
		a, b = b, a
	}
	if math.IsInf(b, -1) {
		return a
	}
	return a + math.Log1p(math.Exp(b-a))
}
func negativeInfinity(size int) []float64 {
	x := make([]float64, size)
	for i := range x {
		x[i] = math.Inf(-1)
	}
	return x
}

// Forward and backward log partition functions avoid exponentiating long path costs.
func posterior(input Input, temperature float64) (Report, error) {
	if input.Baseline.Prompt == "" || input.Baseline.Prompt != input.Candidate.Prompt {
		return Report{}, errors.New("different or missing prompt revision")
	}
	if !(temperature >= 1e-4 && temperature <= 1e4) {
		return Report{}, errors.New("temperature must be between 0.0001 and 10000")
	}
	a, b := input.Baseline.Steps, input.Candidate.Steps
	n, m := len(a)+1, len(b)+1
	if n > 2_000_000/m {
		return Report{}, errors.New("alignment exceeds 2 million cells")
	}
	forward, backward := negativeInfinity(n*m), negativeInfinity(n*m)
	forward[0] = 0
	for i := 0; i < n; i++ {
		for j := 0; j < m; j++ {
			edges(a, b, i, j, func(e Edge) {
				z := e.row*m + e.col
				forward[z] = logAdd(forward[z], forward[i*m+j]-e.cost/temperature)
			})
		}
	}
	backward[n*m-1] = 0
	for i := n - 1; i >= 0; i-- {
		for j := m - 1; j >= 0; j-- {
			edges(a, b, i, j, func(e Edge) {
				backward[i*m+j] = logAdd(backward[i*m+j], backward[e.row*m+e.col]-e.cost/temperature)
			})
		}
	}
	z := forward[n*m-1]
	r := Report{LogPartition: z, ExpectedCounts: map[string]float64{}, Missing: make([]float64, n-1), Extra: make([]float64, m-1), FirstEvents: []First{}}
	prefix := 0
	for prefix < len(a) && prefix < len(b) && a[prefix] == b[prefix] {
		prefix++
	}
	if prefix == len(a) && prefix == len(b) {
		r.NoChange = math.Exp(-z)
	}
	for i := 0; i < n; i++ {
		for j := 0; j < m; j++ {
			edges(a, b, i, j, func(e Edge) {
				suffix := backward[e.row*m+e.col] - e.cost/temperature
				mass := math.Exp(forward[i*m+j] + suffix - z)
				r.ExpectedCounts[e.event] += mass
				r.ExpectedCost += mass * e.cost
				if e.event == "extra" {
					r.Extra[j] += mass
				}
				if e.event == "missing" {
					r.Missing[i] += mass
				}
				// The matching prefix is a single zero-cost path. Using forward here
				// would count alignments with an earlier divergence a second time.
				if i == j && i <= prefix && e.event != "match" {
					r.FirstEvents = append(r.FirstEvents, First{i, e.event, math.Exp(suffix - z)})
				}
			})
		}
	}
	r.Entropy = math.Max(0, z+r.ExpectedCost/temperature)
	sort.SliceStable(r.FirstEvents, func(i, j int) bool { return r.FirstEvents[i].Probability > r.FirstEvents[j].Probability })
	return r, nil
}
func run() error {
	temperature := flag.Float64("temperature", 1, "edit cost temperature")
	flag.Parse()
	var data Input
	if err := json.NewDecoder(os.Stdin).Decode(&data); err != nil {
		return err
	}
	report, err := posterior(data, *temperature)
	if err != nil {
		return err
	}
	enc := json.NewEncoder(os.Stdout)
	enc.SetIndent("", "  ")
	return enc.Encode(report)
}
func main() {
	if err := run(); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
}

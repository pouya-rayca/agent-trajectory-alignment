package main

import (
	"encoding/json"
	"math"
	"testing"
)

func check(t *testing.T, a, b float64) {
	t.Helper()
	if math.IsNaN(a) || math.Abs(a-b) > 1e-8 {
		t.Fatal(a, b)
	}
}
func TestSinglePair(t *testing.T) {
	c := Call{"read", "{}", "1"}
	v := Trace{"v1", []Call{c}}
	r, err := posterior(Input{v, v}, 1)
	if err != nil {
		t.Fatal(err)
	}
	z := 1 + 2*math.Exp(-4)
	check(t, r.NoChange, 1/z)
	check(t, r.Missing[0], 1-1/z)
	check(t, r.ExpectedCost, 4*(1-1/z))
}
func TestProbabilityConservation(t *testing.T) {
	a := Call{"x", "{}", "0"}
	b := Call{"x", "{}", "1"}
	for _, x := range [][]Call{nil, {a}, {a, a}, {b, a, b}} {
		for _, y := range [][]Call{nil, {a}, {b, b}, {a, b, a}} {
			for _, temp := range []float64{0.01, 1, 100} {
				r, err := posterior(Input{Trace{"p", x}, Trace{"p", y}}, temp)
				if err != nil {
					t.Fatal(err)
				}
				total := r.NoChange
				for _, e := range r.FirstEvents {
					total += e.Probability
				}
				check(t, total, 1)
				diag := r.ExpectedCounts["match"] + r.ExpectedCounts["observation"]
				check(t, diag+r.ExpectedCounts["missing"], float64(len(x)))
				check(t, diag+r.ExpectedCounts["extra"], float64(len(y)))
			}
		}
	}
}
func TestRetryAmbiguity(t *testing.T) {
	c := Call{"r", "{}", "0"}
	r, _ := posterior(Input{Trace{"p", []Call{c}}, Trace{"p", []Call{c, c}}}, 0.01)
	check(t, r.Entropy, math.Log(2))
	check(t, r.Extra[1], .5)
}
func TestCanonicalJSON(t *testing.T) {
	var calls []Call
	if err := json.Unmarshal([]byte(`[["r",{"a":1,"b":2},1],["r",{"b":2,"a":1},1]]`), &calls); err != nil || calls[0] != calls[1] {
		t.Fatal(err, calls)
	}
}
func TestInvalid(t *testing.T) {
	for _, x := range []Input{{}, {Trace{"p", nil}, Trace{"q", nil}}} {
		if _, err := posterior(x, 1); err == nil {
			t.Fatal("expected invalid prompt")
		}
	}
}

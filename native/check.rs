//! Independent numerical check over the tabular projection exported by Python.
use std::io::{self, BufRead};

const WIDTH: usize = 3;
fn parse(line: &str) -> Result<Vec<f64>, String> {
    let values = line
        .split('\t')
        .map(|s| s.parse::<f64>().map_err(|_| format!("invalid number: {s}")))
        .collect::<Result<Vec<_>, _>>()?;
    if values.len() != WIDTH || !values.iter().all(|v| v.is_finite()) {
        return Err(format!("expected {WIDTH} finite numbers per row"));
    }
    Ok(values)
}

fn calculate(rows: &[Vec<f64>]) -> Result<Vec<(&'static str, f64)>, String> {
    let mut a = Vec::new();
    let mut b = Vec::new();
    for x in rows {
        if x[0] == 0. {
            a.push((x[1], x[2]))
        } else if x[0] == 1. {
            b.push((x[1], x[2]))
        } else {
            return Err("unknown side".into());
        }
    }
    let mut prev: Vec<usize> = (0..=b.len()).map(|i| 2 * i).collect();
    for (i, left) in a.iter().enumerate() {
        let mut next = vec![2 * (i + 1)];
        for (j, right) in b.iter().enumerate() {
            let substitution = if left.0 != right.0 {
                3
            } else if left.1 != right.1 {
                1
            } else {
                0
            };
            next.push(
                (prev[j] + substitution)
                    .min(prev[j + 1] + 2)
                    .min(next[j] + 2),
            );
        }
        prev = next;
    }
    Ok(vec![
        ("edit_cost", prev[b.len()] as f64),
        ("length_difference", a.len().abs_diff(b.len()) as f64),
    ])
}

fn main() -> Result<(), String> {
    let mut rows = Vec::new();
    for (i, line) in io::stdin().lock().lines().enumerate() {
        let line = line.map_err(|e| e.to_string())?;
        rows.push(parse(&line).map_err(|e| format!("line {}: {e}", i + 1))?);
    }
    let metrics = calculate(&rows)?;
    for (key, value) in metrics {
        if !value.is_finite() {
            return Err(format!("non-finite output for {key}"));
        }
        println!("{key}\t{value:.17e}");
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn invalid_width() {
        assert!(parse("").is_err());
        assert!(parse(&vec!["0"; WIDTH + 1].join("\t")).is_err())
    }
    #[test]
    fn rejects_nonfinite() {
        assert!(parse(&vec!["NaN"; WIDTH].join("\t")).is_err())
    }
    #[test]
    fn analytic_case() {
        assert_eq!(
            calculate(&[vec![0., 1., 0.], vec![1., 1., 1.]]).unwrap()[0].1,
            1.
        );
    }
}

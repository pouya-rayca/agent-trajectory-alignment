"""Combine JSON artifacts locally without launching either estimator."""

import argparse
import json
from pathlib import Path


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="trace pair JSON")
    parser.add_argument("report", help="Python alignment JSON")
    parser.add_argument("runs", nargs="+", help="temperature=Go-output.json")
    args = parser.parse_args()
    runs = []
    for arg in args.runs:
        value, sep, path = arg.partition("=")
        if not sep:
            parser.error("Use a temperature=path argument for each posterior")
        runs.append({"temperature": float(value), "posterior": load(path)})
    print(
        json.dumps(
            {"input": load(args.input), "report": load(args.report), "runs": runs},
            indent=2,
            allow_nan=False,
        )
    )


if __name__ == "__main__":
    main()

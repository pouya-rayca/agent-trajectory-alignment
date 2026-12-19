"""Compare aligned differences with the effect of repairing policy mechanisms."""

import argparse
import json

from .episode import FAULTS, Scenario
from .study import explain, factorial


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command")
    commands.add_parser("study", help="run the full factorial experiment (default)")
    probe = commands.add_parser("explain", help="trace and evaluate a single scenario")
    probe.add_argument("--demand", type=int, default=5)
    probe.add_argument("--bias", type=int, default=0)
    probe.add_argument("--budget", type=int, default=5)
    probe.add_argument("--case-size", type=int, default=4)
    probe.add_argument("--lost-ack", action="store_true")
    probe.add_argument(
        "--faults",
        nargs="*",
        choices=FAULTS,
        default=["prefetch", "rounding", "skip_audit"],
    )
    args = parser.parse_args()
    if args.command == "explain":
        try:
            scenario = Scenario(
                args.demand, args.bias, args.lost_ack, args.budget, args.case_size
            )
            report = explain(scenario, args.faults)
        except ValueError as exc:
            parser.error(str(exc))
    else:
        report = factorial()
    print(json.dumps(report, indent=2, allow_nan=False))


if __name__ == "__main__":
    main()

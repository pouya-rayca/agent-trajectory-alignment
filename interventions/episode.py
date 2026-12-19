"""Deterministic, local case reservation simulator with a bounded action ledger."""

from dataclasses import dataclass

FAULTS = ("prefetch", "stale", "rounding", "retry", "skip_audit")


@dataclass(frozen=True)
class Scenario:
    demand: int
    snapshot_bias: int
    lost_ack: bool
    budget: int
    case_size: int = 4

    def __post_init__(self):
        if any(
            type(x) is not int
            for x in (self.demand, self.snapshot_bias, self.budget, self.case_size)
        ):
            raise ValueError("Counts and offsets must be integers")
        if self.demand <= 0 or self.case_size <= 0 or self.budget < 4:
            raise ValueError(
                "Demand and case size must be positive with at least four calls"
            )
        if type(self.lost_ack) is not bool:
            raise ValueError("Acknowledgement status must be boolean")

    @property
    def target(self):
        return -(-self.demand // self.case_size)


@dataclass(frozen=True)
class Step:
    tool: str
    arguments: dict
    response: dict
    owner: str | None


@dataclass(frozen=True)
class Outcome:
    scenario: Scenario
    steps: tuple[Step, ...]
    reserved: int
    committed: bool

    @property
    def success(self):
        return self.committed and self.reserved == self.scenario.target

    def trace(self):
        return {
            "prompt": f"case-order-v1/{self.scenario.demand}/{self.scenario.case_size}",
            "steps": [(s.tool, s.arguments, s.response) for s in self.steps],
        }


class BudgetExceeded(Exception):
    """The next call would exceed the available action budget."""


class Ledger:
    """Budget checking precedes every state transition, including silent retries."""

    def __init__(self, scenario):
        self.scenario = scenario
        self.reserved = 0
        self.steps = []

    def call(self, owner, tool, **args):
        if len(self.steps) >= self.scenario.budget:
            raise BudgetExceeded
        scenario = self.scenario
        match tool:
            case "demand":
                offset = scenario.snapshot_bias if args["view"] == "snapshot" else 0
                result = {"units": max(0, scenario.demand + offset)}
            case "reserve":
                self.reserved += args["cases"]
                result = {"ack": not scenario.lost_ack or owner == "retry"}
            case "inspect":
                result = {"units": scenario.demand, "cases": self.reserved}
            case "adjust":
                self.reserved += args["delta"]
                result = {"cases": self.reserved}
            case "commit":
                result = {"accepted": True}
            case _:
                raise ValueError("Unknown tool")
        self.steps.append(Step(tool, args, result, owner))
        return result


def replay(scenario: Scenario, faults=()) -> Outcome:
    """Reset all mutable state and execute the policy with the specified faults."""
    faults = frozenset(faults)
    if faults.difference(FAULTS):
        raise ValueError("Unsupported policy switch")
    world = Ledger(scenario)
    committed = False
    try:
        if "prefetch" in faults:
            world.call("prefetch", "demand", view="live")
        source = "snapshot" if "stale" in faults else "live"
        units = world.call("stale", "demand", view=source)["units"]
        cases, remainder = divmod(units, scenario.case_size)
        if remainder and "rounding" not in faults:
            cases += 1
        receipt = world.call("rounding", "reserve", cases=cases)
        if not receipt["ack"] and "retry" in faults:
            world.call("retry", "reserve", cases=cases)
        if "skip_audit" not in faults:
            record = world.call("skip_audit", "inspect")
            needed = (record["units"] + scenario.case_size - 1) // scenario.case_size
            delta = needed - record["cases"]
            if delta:
                world.call("skip_audit", "adjust", delta=delta)
        committed = world.call(None, "commit")["accepted"]
    except BudgetExceeded:
        pass
    return Outcome(scenario, tuple(world.steps), world.reserved, committed)


def oracle(scenario: Scenario, faults):
    """Compute feasibility by static resource accounting, independent of the ledger."""
    requested = max(0, scenario.demand + scenario.snapshot_bias * ("stale" in faults))
    amount = requested // scenario.case_size
    if "rounding" not in faults and requested % scenario.case_size:
        amount += 1
    duplicate = scenario.lost_ack and "retry" in faults
    delivered = amount * (1 + duplicate) * scenario.case_size
    inaccurate = not scenario.demand <= delivered < scenario.demand + scenario.case_size
    calls = 3 + ("prefetch" in faults) + duplicate
    if "skip_audit" in faults:
        return not inaccurate and calls <= scenario.budget
    return calls + 1 + inaccurate <= scenario.budget

"""Offline OnePlaytest v1 plan compiler and trace oracle."""
import json
import math
import re
from pathlib import Path

STATES = set("""Opening Chapter1Beginning CheckSpiritConsole CheckSecurityTerminal
GoToBeach TravelToBeach EchoJoined BeachArrivalComplete ReturnHome CheckHomeTerminal
ReturnToHangar SacredActivated BoardSacred Chapter2Beginning""".split())
BUTTONS = "confirm interact forward back left right jump menu".split()
TARGETS = {"advance", "confirmUntil", "checkpoint"}
FLAGS = {"dialogue", "homePhoto", "mounted"}
OPTIONAL = {"doorOpen", "movementBlocked"}
NUMBERS = {"x", "y", "z", "peakY"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def unique(pairs):
    result = dict(pairs)
    require(len(result) == len(pairs), "duplicate JSON key")
    return result


def number(value):
    return type(value) in (int, float) and abs(value) <= 3.4e38


def valid(key, value):
    if key in FLAGS | OPTIONAL:
        return type(value) is bool
    if key in NUMBERS:
        return number(value)
    if key == "state":
        return isinstance(value, str) and value in STATES
    return key == "prompt" and isinstance(value, str)


def compile_step(step, platform):
    require(type(step) is dict, "expected step object")
    op = step.get("op")
    require(type(op) is str, "missing op")
    keys = {"op"}
    arg = step.get("arg")
    if op in TARGETS or op in ("press", "hold", "save", "load", "text"):
        keys.add("arg")
        require(type(arg) is str, "expected string arg")
        if op in TARGETS:
            require(arg in STATES, "unknown story state")
        elif op in ("press","hold"):
            if op == "hold":
                require(type(step.get("frames")) is int and 1 <= step["frames"] <= 250, "invalid hold")
            require(arg in BUTTONS, "unknown button")
        elif op == "text":
            require(platform == "pc" and re.fullmatch("[a-z0-9]{1,32}", arg), "invalid PC text")
        else:
            require(arg in ("0", "1", "2", "3", "4"), "invalid slot")
    elif op in ("warp", "gaze"):
        keys.update("xyz")
        require(all(number(step.get(k)) for k in "xyz"), "invalid vector")
        if op == "gaze":
            require(platform == "xr-sim" and any(step[k] for k in "xyz"), "invalid XR gaze")
    else:
        require(op in ("observe", "wait", "dismiss"), f"unknown op {op}")
    if "frames" in step:
        keys.add("frames")
        frames = step["frames"]
        require(op not in ("observe", "text") and type(frames) is int and
                1 <= frames <= 60000, "invalid frames")
    require(step.keys() <= keys | {"expect"}, "unexpected step field")
    checks = step.get("expect", {})
    require(type(checks) is dict, "expected assertion object")
    for key, value in checks.items():
        if key in NUMBERS and type(value) is list:
            require(len(value) == 2 and all(map(number, value)) and value[0] <= value[1],
                    f"invalid range {key}")
        elif key == "nearXZ":
            require(type(value) is list and len(value) == 3 and all(map(number, value))
                    and value[2] > 0, "invalid nearXZ")
        else:
            require(valid(key, value), f"invalid expectation {key}")
    return {k: v for k, v in step.items() if k in keys}, checks


def _compile(path, platform, run):
    require(platform in ("pc", "xr-sim"), "invalid platform")
    require(type(run) is str and run.strip(), "invalid run")
    case = json.loads(Path(path).read_text("utf8"), object_pairs_hook=unique)
    require(type(case) is dict and case.keys() <= {"steps", "platform", "version"}
            and type(case.get("version", 1)) is int and case.get("version", 1) == 1
            and case.get("platform", platform) == platform, "invalid case or platform")
    steps = case.get("steps")
    require(type(steps) is list and 0 < len(steps) <= 1024, "invalid steps")
    actions, checks = [], []
    for i, step in enumerate(steps):
        try:
            action, expect = compile_step(step, platform)
        except ValueError as exc:
            raise ValueError(f"step {i}: {exc}") from exc
        actions.append(action)
        checks.append(expect)
    require(any(checks), "no assertions")
    return dict(version=1, platform=platform, run=run, steps=actions), checks


def plan(case_path: Path, platform: str, run: str) -> dict:
    return _compile(case_path, platform, run)[0]


def matches(event, key, expected):
    if key == "nearXZ":
        x, z, radius = expected
        return math.hypot(event["x"] - x, event["z"] - z) <= radius
    if key not in event:
        return False
    if isinstance(expected, list):
        return expected[0] <= event[key] <= expected[1]
    return event[key] == expected


def evaluate(case_path, submitted_plan: dict, events: list[dict]) -> dict:
    failures = []
    try:
        require(type(submitted_plan) is dict, "invalid submitted plan")
        run = submitted_plan["run"]
        compiled, checks = _compile(case_path, submitted_plan["platform"], run)
        require(json.dumps(compiled, sort_keys=True) ==
                json.dumps(submitted_plan, sort_keys=True, allow_nan=False), "plan mismatch")
        steps = compiled["steps"]
        require(type(events) is list, "expected event list")
        if len(events) != len(steps) + 1:
            failures.append(f"expected {len(steps)+1} events, got {len(events)}")
        for i, event in enumerate(events):
            require(type(event) is dict, f"event {i}: invalid object")
            require(event.get("run") == run, f"event {i}: wrong run")
            require(event.get("error") == "", f"event {i}: error={event.get('error')!r}")
            op = steps[i]["op"] if i < len(steps) else "done"
            require(type(event.get("index")) is int and event["index"] == i
                    and event.get("op") == op, f"event {i}: expected {op} at index {i}")
            fields = OPTIONAL & event.keys()
            if op != "done":
                fields |= FLAGS | NUMBERS | {"state", "prompt"}
            else:
                fields |= (FLAGS | NUMBERS | {"state", "prompt"}) & event.keys()
            for key in sorted(fields):
                require(valid(key, event.get(key)), f"event {i}: missing or invalid {key}")
            if op == "done":
                continue
            for key, expected in checks[i].items():
                if not matches(event, key, expected):
                    got = (event["x"], event["z"]) if key == "nearXZ" else event.get(key)
                    failures.append(f"step {i} {op}: {key} expected {expected!r}, got {got!r}")
    except (KeyError, TypeError, ValueError, OSError, OverflowError, RecursionError) as exc:
        failures.append(f"invalid case, plan or trace: {exc}")
    return {"passed": not failures, "failures": failures}

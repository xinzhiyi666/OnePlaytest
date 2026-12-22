"""Offline OnePlaytest v1 plan compiler and trace oracle."""
import json
import math
import re
from pathlib import Path

STATES = set("""Opening Chapter1Beginning CheckSpiritConsole CheckSecurityTerminal
GoToBeach TravelToBeach EchoJoined BeachArrivalComplete ReturnHome CheckHomeTerminal
ReturnToHangar SacredActivated BoardSacred Chapter2Beginning""".split())
BUTTONS = "confirm interact forward back left right jump menu".split()
TARGETS = {"advance", "confirmUntil", "checkpoint", "legacySave"}
FLAGS = {"dialogue", "homePhoto", "mounted"}
OPTIONAL = {"doorOpen", "movementBlocked", "grounded", "riding", "echoDocked", "echoFollowing", "codePanel"}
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
    return key in ("prompt", "promptKind") and isinstance(value, str)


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
            require(arg in BUTTONS or arg in ("forward+left", "forward+right"), "unknown button")
        elif op == "text":
            require(platform == "pc" and re.fullmatch("[a-z0-9]{1,32}", arg), "invalid PC text")
        else:
            require(arg in ("0", "1", "2", "3", "4"), "invalid slot")
    elif op == "look":
        keys.update("xy")
        require(platform == "pc" and all(number(step.get(k)) and abs(step[k]) <= 4096 for k in "xy"),
                "invalid pointer delta")
    elif op == "frameTime":
        keys.add("x")
        require(number(step.get("x")) and .005 <= step["x"] <= .2, "invalid timestep")
    elif op == "realtime":
        keys.add("x")
        require(number(step.get("x")) and 0 < step["x"] <= 5, "invalid real time delay")
    elif op == "barrier":
        keys.add("z")
        require(number(step.get("z")) and abs(step["z"]) <= 100, "invalid wall distance")
    elif op == "corridor":
        keys.update("xz")
        require(platform == "pc" and number(step.get("x")) and 0 <= step["x"] <= 10
                and number(step.get("z")) and 0 < step["z"] <= 100, "invalid test corridor")
    elif op in ("warp", "rideWarp", "gaze"):
        keys.update("xyz")
        require(all(number(step.get(k)) for k in "xyz"), "invalid vector")
        if op == "gaze":
            require(platform == "xr-sim" and any(step[k] for k in "xyz"), "invalid XR gaze")
    else:
        require(op in ("observe", "wait", "sample", "dismiss", "autosave", "loadAuto"), f"unknown op {op}")
        if op == "sample":
            require(type(step.get("frames")) is int and 1 <= step["frames"] <= 1500, "invalid sample length")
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
        elif key == "travel":
            require(op == "press" and arg in ("forward", "back", "left", "right")
                    and type(value) is dict and set(value) == {"seconds", "stall", "speed"}
                    and all(number(n) and n > 0 for n in value.values())
                    and "nearXZ" in checks, "invalid travel budget")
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


def travel(step, event, checks):
    points = event.get("motion")
    require(isinstance(points, list) and len(points) == step.get("frames", 1) + 1,
            "incomplete motion trace")
    goal_x, goal_z, radius = checks["nearXZ"]
    budget = checks["travel"]
    faults = []
    arrival = None
    distance = stalled = fastest = 0.
    anchor = previous = points[0]
    for i, p in enumerate(points):
        require(isinstance(p, dict) and all(number(p.get(k)) for k in ("x", "z", "t"))
                and abs(p["t"] - i * .04) <= .001 + i * .00004, f"invalid motion sample {i}")
        for flag in ("riding", "echoDocked"):
            if flag in checks and p.get(flag) is not checks[flag]:
                raise ValueError(f"{flag} mismatch at frame {i}")
        if i:
            dt = p["t"] - previous["t"]
            require(dt > 0, f"non-increasing time at frame {i}")
            length = math.hypot(p["x"] - previous["x"], p["z"] - previous["z"])
            fastest = max(fastest, length / dt)
            if arrival is None:
                distance += length
                if math.hypot(p["x"] - anchor["x"], p["z"] - anchor["z"]) >= .1:
                    anchor = p
                else:
                    stalled = max(stalled, p["t"] - anchor["t"])
        if arrival is None and math.hypot(p["x"] - goal_x, p["z"] - goal_z) <= radius:
            require(i > 0, "already at destination")
            arrival = p["t"]
        previous = p
    if arrival is None or arrival > budget["seconds"]:
        faults.append(f"arrival {arrival} outside {budget['seconds']}s budget")
    if stalled > budget["stall"]:
        faults.append(f"stalled {stalled:.2f}s before arrival")
    if fastest > budget["speed"]:
        faults.append(f"unexpected speed {fastest:.2f} m/s")
    return dict(seconds=round(arrival, 3) if arrival else None, meters=round(distance, 2),
                stallSeconds=round(stalled, 3), peakMps=round(fastest, 2)), faults


def evaluate(case_path, submitted_plan: dict, events: list[dict]) -> dict:
    failures = []
    trips = []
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
                if key == "travel":
                    try:
                        metrics, faults = travel(steps[i], event, checks[i])
                        trips.append(dict(step=i, **metrics))
                        failures.extend(f"step {i}: {fault}" for fault in faults)
                    except ValueError as exc:
                        failures.append(f"step {i}: {exc}")
                    continue
                if not matches(event, key, expected):
                    got = (event["x"], event["z"]) if key == "nearXZ" else event.get(key)
                    failures.append(f"step {i} {op}: {key} expected {expected!r}, got {got!r}")
    except (KeyError, TypeError, ValueError, OSError, OverflowError, RecursionError) as exc:
        failures.append(f"invalid case, plan or trace: {exc}")
    return {"passed": not failures, "failures": failures, **({"trips": trips} if trips else {})}

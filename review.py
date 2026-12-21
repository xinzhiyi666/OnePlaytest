"""Generate an offline reviewer prompt from a verified OnePlaytest run."""
import json
from pathlib import Path
import sys

import gates
from play import chapter_faults


def decode(raw):
    return json.loads(raw, object_pairs_hook=gates.unique)


def prompt(directory):
    root = Path(directory)
    case = root / "case.json"
    manifest = decode((root / "manifest.json").read_text("utf8"))
    plan = decode((root / "plan.json").read_text("utf8"))
    result = decode((root / "result.json").read_text("utf8"))
    with (root / "events.jsonl").open(encoding="utf8") as stream:
        events = [decode(line) for line in stream]

    platform = manifest["platform"]
    chapter = manifest["chapter"]
    gates.require(manifest["mode"] == "editor-headless" and type(chapter) is bool
                  and manifest["run"] == plan["run"] and platform == plan["platform"],
                  "inconsistent manifest")
    gates.require(result["passed"] is True and result["failures"] == [],
                  "original run did not pass")
    # Recompile the archived case against the exact submitted plan and ordered trace.
    replay = gates.evaluate(case, plan, events)
    gates.require(replay["passed"], "replay failed")
    trips = {trip["step"]: trip for trip in replay.get("trips", [])}
    steps = plan["steps"]
    shortcuts = [i for i, step in enumerate(steps)
                 if step["op"] in ("checkpoint", "warp", "load")]
    gates.require(json.dumps(manifest["shortcuts"]) == json.dumps(shortcuts),
                  "inconsistent shortcuts")
    for event in events:
        states = event.get("transitions", [] if event["op"] == "done" else None)
        gates.require(type(states) is list and all(s in gates.STATES for s in states),
                      "invalid transitions")
    if chapter:
        gates.require(not chapter_faults(plan, events), "chapter check failed")

    owners = {}
    rows = []
    for i, (step, event) in enumerate(zip(steps, events)):
        action = step.copy()
        if action["op"] == "text":
            del action["arg"]
        observation = {k: event[k] for k in sorted(gates.FLAGS | gates.NUMBERS |
                       gates.OPTIONAL | {"state", "transitions"}) if k in event}
        owner = event["prompt"]
        observation["promptOwner"] = owners.setdefault(owner, len(owners) + 1) if owner else None
        if i in trips:
            observation["travel"] = trips[i]
        rows.append(dict(id=i, action=action, observed=observation))

    return json.dumps({
        "task": "Independently review player experience and test gaps. Automated checks passed; "
                "do not declare release readiness. Cite step ids for findings, separate unknowns, "
                "and propose one minimal counterexample test, not a claimed observation.",
        "platform": platform,
        "chapterChecked": chapter,
        "shortcuts": shortcuts,
        "limits": [
            "Headless editor only. No packaged build, visuals, audio or performance evidence.",
            "Synthetic XR only; no PICO hardware, tracking accuracy or comfort evidence."
            if platform == "xr-sim" else "PC only; no packaged input focus or XR evidence.",
            "Warp skips navigation; checkpoint and load bypass progression. Do not infer natural pacing.",
            "Post-action samples; mounted means cockpit photo. Prompt owners anonymized, null hidden. "
            "Text input omitted."
        ],
        "steps": rows,
        "replyJSONOnly": {
            "findings": [{"step_ids": ["integer"], "issue": "string", "evidence": "string"}],
            "unknowns": ["string"],
            "minimal_counterexample": {"from_step_id": "integer", "actions": ["string"],
                                       "expected": "string", "failure_signal": "string"}
        }
    }, separators=(",", ":"), allow_nan=False)


def main(args):
    if len(args) != 1:
        print("Usage: python review.py runs/<id>", file=sys.stderr)
        return 2
    try:
        print(prompt(args[0]))
    except (OSError, ValueError, TypeError, KeyError, AttributeError, OverflowError, RecursionError):
        # Decoder, filesystem and gate errors may contain private evidence.
        print("Cannot review: missing, invalid or failing evidence.", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

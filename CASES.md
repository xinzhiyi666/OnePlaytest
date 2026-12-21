# OnePlaytest v1 cases

## Travel checks

Run `python -B play.py cases/zephyr.json` for three PC commutes. Each starts
at a checkpoint with a warp beside the bike; arrival uses directional input
only. This tests riding, not the ability to find the vehicle. The game
receives no destination or time limits. `mounted` still refers to the photo;
`riding`, `grounded`, `echoDocked` and `echoFollowing` are separate observations.

For any directional `press` (frames at 25 Hz), combine `nearXZ` with
`"travel":{"seconds":22,"stall":1.5,"speed":32}` in `expect`. Limits are
simulated seconds to first entry, longest pre-arrival pause within 0.1 m
of a fixed point, and peak horizontal m/s (including after entry). Final
position still has to pass after button release. When asserted on this
step, rider and dock flags must match throughout. A missing frame fails.
`result.json` includes per-step trips and `review.py` sends recomputed
metrics rather than frame dumps. These are not FPS or wall-clock timings.

From OnePlaytest, run `python -B -m unittest -v test_gates` for offline checks.
No Unity, subprocess, model, or network access is needed by the gates.

- `cases/smoke.json`: PC or xr-sim; fresh opening menu, confirm twice, check chapter one.
- `cases/chapter1.json`: PC regression with checkpoint shortcuts. First home visit,
  hangar movement and automatic sequence, hold interact to return, floor-specific
  prompts, bed and photo, manual saves before/after pickup, chapter two restore.
  Slots 0/1/2 are disposable. Run only in the isolated sandbox.
- `routes/first_chapter.json`: supplied PC traversal; same schema. Route ownership
  and chapter-wide transition auditing are external to these gates.

## Producer API

```python
submitted = gates.plan(case_path, platform, run)
# Write only submitted to playtest-plan.json. Retain this exact plan.
# After driver completion, decode every JSONL line in order; parsing errors fail the run.
report = gates.evaluate(case_path, submitted, events)
```

Use a fresh nonblank run ID and an immutable case file per run. The compiler rejects
invalid cases; evaluation recompiles and compares the plan and returns
`{"passed": bool, "failures": list[str]}`. Expectations never enter the driver plan.
Keep the original case snapshot: expectation-only edits cannot be detected from
the stripped plan. The caller owns process completion, trace decoding and timeouts.

## Case schema

```json
{"version":1,"platform":"pc","steps":[
  {"op":"text","arg":"abc123"},
  {"op":"press","arg":"confirm"},
  {"op":"wait","frames":150,"expect":{"doorOpen":true,"movementBlocked":false}}
]}
```

Version defaults to 1. Omit platform for shared cases. Supply 1 to 1024 steps
and at least one nonempty `expect`. Unknown case fields are rejected. Frame
overrides are integers 1 to 60000; omit for driver defaults (0.04 s/frame).

| op | fields and default behavior |
| --- | --- |
| observe | immediate, no frames |
| wait | 1 frame |
| press | arg: confirm/interact/forward/back/left/right/jump/menu; hold 1 frame then release 3 |
| hold | same buttons; hold for at least frames x 0.04 seconds of unscaled time |
| text | PC only; arg must fully match ASCII `[a-z0-9]{1,32}`; no frames |
| warp | numeric x,y,z; preserve yaw, settle 10 frames |
| gaze | xr-sim only; nonzero numeric x,y,z direction, 1 frame |
| checkpoint | arg: PE StoryState name, settle 140 frames |
| save / load | arg: manual slot string "0" through "4"; immediate / settle 140 frames |
| advance / confirmUntil | arg: target StoryState; confirm during dialogue only / even outside dialogue; limit 1500 frames |
| dismiss | confirm until dialogue ends; limit 1500 frames |

## Observations

Each step requires one post-action object with matching run, zero-based index,
op, empty string error, known state, string prompt (empty when hidden), booleans
dialogue/homePhoto/mounted and finite numeric x/y/z/peakY. Finish with exactly
one matching run, index N, op done, error "". Optional doorOpen and movementBlocked
must be boolean when present. Unrecognized observational fields are ignored.

Expectations are ANDed. State, prompt and flags use exact equality. Optional flags
become mandatory when asserted. Numeric expectations accept a number or inclusive
[min,max]. nearXZ takes [centerX,centerZ,radius] in world units. peakY applies to
one step, including its initial pose. mounted measures the cockpit photo, not the
pilot. The chapter case checks player root proximity to the stationary Sacred
seat separately at checkpoint, after load, and one frame later; this does not
prove camera alignment or transform parenting.

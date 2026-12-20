# Chapter walkthrough

`first_chapter.json` is a clean-start PC route, not a checkpoint script.
Wrap its steps in the v1 run envelope and remove each step's `expect` before
sending it to Unity. Compare those exact fields against the same step's
post-action event. Stop on timeout, mismatch, or driver error.

Requires one extension: `text` sends its literal argument to the focused TMP
field without submitting it. Interact must be released before typing. Confirm
submits separately. Do not invoke CheckCode directly or set the unlock flag.

- Confirm starts a new game and accepts the default difficulty. The three
  hangar investigations are timed trigger entries.
- Approach the exit from inside at x=37. Spawn yaw is -90 degrees, so Back
  moves east. Never warp past the door: TravelToBeach itself opens the lock.
- Confirm the exit line separately. Beach dialogue and memory read Confirm
  outside DialogueManager. Wait for Echo near home before moving to the beach.
- Cross the home threshold on both visits and exits for Echo's lines and
  follow behavior. Confirm declines both fast-travel offers.
- Boarding starts on lift entry. At 25 fps allow for the lift, photo, hatch,
  four 5-second statuses, then two Echo lines, a 5-second pause, the pilot
  line and 6 seconds of roof travel. Hold Jump to ascend beyond the 145 m
  departure radius. The chapter cards precede Chapter2Beginning.

Coordinates are world-space player feet. PE2's Shared/route.json supplied
approach hints; PE's scene, prefabs and triggers govern progression.
Verify yaw, contact points and timings in the isolated player before treating
the route as a passing gate.

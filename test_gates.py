import copy
import json
from pathlib import Path
import unittest
from unittest.mock import patch

import gates

ROOT = Path(__file__).parent
SMOKE = ROOT / "cases/smoke.json"
ROUTE = ROOT / "routes/first_chapter.json"


def trace(plan):
    events = [dict(run=plan["run"], index=i, op=step["op"], state="Opening",
                   x=0, y=0, z=0, peakY=0, dialogue=False, homePhoto=True,
                   mounted=False, prompt="", error="", extra={"future": 1})
              for i, step in enumerate(plan["steps"])]
    events[-1]["state"] = "Chapter1Beginning"
    events.append(dict(run=plan["run"], index=len(events), op="done", error=""))
    return events


class Travel(unittest.TestCase):
    def setUp(self):
        self.checks = dict(nearXZ=[4, 0, .1], riding=True, echoDocked=True,
                           travel=dict(seconds=.6, stall=.16, speed=12))
        self.step = dict(op="press", arg="forward", frames=20)
        self.points = [dict(t=i*.04, x=min(i*.4, 4), z=0, riding=True, echoDocked=True)
                       for i in range(21)]

    def measure(self):
        return gates.travel(self.step, dict(motion=self.points), self.checks)

    def test_destination_wait_is_not_a_stall(self):
        metrics, errors = self.measure()
        self.assertEqual(errors, [])
        self.assertEqual(metrics["seconds"], .4)
        self.assertEqual(metrics["meters"], 4)
        self.assertEqual(metrics["stallSeconds"], 0)

    def test_stuck_then_recovers(self):
        for i, point in enumerate(self.points):
            point["x"] = min(4, max(0, i-7)*.4)
        _, failures = self.measure()
        self.assertEqual(len(failures), 2)

    def test_shortcut(self):
        self.points[1]["x"] = 4
        self.assertIn("unexpected speed", self.measure()[1][0])

    def test_rejects_editor_wall_clock(self):
        for p in self.points:
            p["t"] /= 10
        with self.assertRaisesRegex(ValueError, "invalid motion sample"):
            self.measure()

    def test_evidence(self):
        self.points[5]["echoDocked"] = False
        with self.assertRaisesRegex(ValueError, "echoDocked"):
            self.measure()
        self.points.pop()
        with self.assertRaisesRegex(ValueError, "incomplete"):
            self.measure()

    def test_private_expectations(self):
        case = ROOT / "cases/zephyr.json"
        plan = gates.plan(case, "pc", "test")
        self.assertFalse(any("expect" in step or "travel" in step for step in plan["steps"]))
        for change in (dict(op="warp"), dict(arg="jump"), dict(frames=0)):
            with self.assertRaises(ValueError):
                gates.compile_step({**self.step, **change, "expect": self.checks}, "pc")


class Gates(unittest.TestCase):
    def setUp(self):
        self.plan = gates.plan(SMOKE, "pc", "run1")
        self.events = trace(self.plan)

    def rejected(self, events):
        result = gates.evaluate(SMOKE, self.plan, events)
        self.assertFalse(result["passed"], result)
        self.assertTrue(result["failures"])

    def test_smoke(self):
        for platform in ("pc", "xr-sim"):
            plan = gates.plan(SMOKE, platform, "id")
            self.assertEqual(gates.evaluate(SMOKE, plan, trace(plan)),
                             dict(passed=True, failures=[]))

    def test_cases(self):
        for path in (ROOT / "cases/chapter1.json", ROUTE):
            plan = gates.plan(path, "pc", "id")
            self.assertFalse(any("expect" in step for step in plan["steps"]))
            self.assertFalse(gates.evaluate(path, plan, trace(plan))["passed"])
            with self.assertRaises(ValueError):
                gates.plan(path, "xr-sim", "id")
        self.assertTrue(any(s["op"] == "text" for s in plan["steps"]))

    def test_text(self):
        for arg in ("", "A", "1" * 33, "abc\n", "a b", "a;b", "a_", 1, None):
            with self.assertRaises(ValueError):
                gates.compile_step(dict(op="text", arg=arg), "pc")
        for arg in ("a", "a1" * 16):
            step = dict(op="text", arg=arg)
            self.assertEqual(gates.compile_step(step, "pc")[0], step)
            with self.assertRaises(ValueError):
                gates.compile_step(step, "xr-sim")

    def test_incomplete(self):
        e = self.events
        for events in (None, [], e[:-1], e[1:], e + e[-1:], e[::-1], [None] + e[1:]):
            self.rejected(events)
        for k in e[0].keys() - {"extra"}:
            broken = copy.deepcopy(e)
            del broken[0][k]
            self.rejected(broken)

    def test_corruption(self):
        for i, field, value in [(0, "run", "old"), (-1, "run", "old"), (0, "index", False),
                                (1, "index", 2), (1, "op", "done"), (-1, "op", "wait"),
                                (-1, "error", "driver failed"), (1, "error", "bad"),
                                (1, "x", float("nan")), (1, "peakY", float("inf")),
                                (1, "mounted", 0), (1, "state", "None"),
                                (0, "state", "BoardSacred"), (1, "doorOpen", 1)]:
            broken = copy.deepcopy(self.events)
            broken[i][field] = value
            self.rejected(broken)
        self.plan["steps"][1]["arg"] = "jump"
        self.rejected(self.events)

    def test_oracles(self):
        step = dict(op="observe", expect=dict(doorOpen=True, movementBlocked=False,
                                              nearXZ=[0, 0, 1], y=[-1, 1]))
        with patch.object(Path, "read_text", return_value=json.dumps(dict(steps=[step]))):
            plan = gates.plan(SMOKE, "pc", "id")
            events = trace(plan)
            self.assertFalse(gates.evaluate(SMOKE, plan, events)["passed"])
            events[0].update(doorOpen=True, movementBlocked=False, y=1)
            self.assertTrue(gates.evaluate(SMOKE, plan, events)["passed"])
            for change in (dict(x=2), dict(y=-2), dict(doorOpen=False), dict(movementBlocked=True)):
                self.assertFalse(gates.evaluate(SMOKE, plan, [events[0] | change, events[1]])["passed"])

    def test_bad_case(self):
        for step in (dict(op="observe"), dict(op="observe", expect={"unknown": True}),
                     dict(op="wait", frames=True, expect={"mounted": False}),
                     dict(op="press", arg="shell"), dict(op="warp", x=1, y=2),
                     dict(op="frameTime", x=.001), dict(op="frameTime", x=.3),
                     dict(op="load", arg="5"), dict(op="gaze", x=1, y=2, z=3)):
            with patch.object(Path, "read_text", return_value=json.dumps(dict(steps=[step]))):
                with self.assertRaises(ValueError):
                    gates.plan(SMOKE, "pc", "id")
                self.rejected(self.events)


if __name__ == "__main__":
    unittest.main()

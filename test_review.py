import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest

import gates
import review
from checks import FLOW


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.manifest = dict(run="privateid", platform="pc", chapter=False,
                             mode="editor-headless", shortcuts=[0], source=str(self.root))
        self.case = dict(steps=[dict(op="warp", x=1, y=0, z=0),
                                dict(op="text", arg="secret123", expect=dict(mounted=True))])
        self.result = dict(passed=True, failures=[])
        self.events = [dict(run="privateid", index=i, op=op, error="", state=FLOW[-1],
                            prompt="Bearer privatekey", dialogue=False, mounted=True,
                            homePhoto=False, x=1, y=0, z=0, peakY=0, doorOpen=True,
                            transitions=[], extra="/private/log")
                       for i, op in enumerate(("warp", "text", "done"))]
        self.events[0]["transitions"] = FLOW
        (self.root / "editor.log").write_text("rawlog", encoding="utf8")

    def write(self):
        for name in ("manifest", "result", "case"):
            (self.root / (name + ".json")).write_text(json.dumps(getattr(self, name)), "utf8")
        plan = gates.plan(self.root / "case.json", self.manifest["platform"], "privateid")
        (self.root / "plan.json").write_text(json.dumps(plan), "utf8")
        (self.root / "events.jsonl").write_text(
            "".join(json.dumps(event) + "\n" for event in self.events), "utf8")

    def run_cli(self, success):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = review.main([self.root])
        self.assertEqual(status, 0 if success else 1)
        for value in ("privateid", "secret123", "privatekey", "/private/log", "rawlog",
                      self.root.name):
            self.assertNotIn(value, out.getvalue() + err.getvalue())
        if success:
            return json.loads(out.getvalue())
        self.assertEqual(out.getvalue(), "")

    def test_private_structured_evidence(self):
        self.write()
        data = self.run_cli(True)
        self.assertEqual(data["shortcuts"], [0])
        first, second = data["steps"]
        self.assertEqual(second["id"], 1)
        self.assertEqual(second["action"], {"op": "text"})
        self.assertEqual(first["observed"]["transitions"], FLOW)
        self.assertTrue(first["observed"]["doorOpen"])
        self.assertEqual(first["observed"]["promptOwner"], second["observed"]["promptOwner"])
        self.assertEqual(set(data["replyJSONOnly"]), {"findings", "unknowns", "minimal_counterexample"})

    def test_chapter_and_xr_limits(self):
        self.manifest.update(chapter=True, platform="xr-sim")
        self.case["steps"][1] = dict(op="observe", expect=dict(mounted=True))
        self.events[1]["op"] = "observe"
        self.write()
        self.assertIn("PICO", " ".join(self.run_cli(True)["limits"]))
        self.events[0]["transitions"] = FLOW[1:]
        self.write()
        self.run_cli(False)

    def test_recheck_originals(self):
        for obj, key, bad in [(self.result, "passed", False), (self.manifest, "run", "old"),
                              (self.manifest, "shortcuts", []), (self.events[-1], "index", 4),
                              (self.events[1], "mounted", False), (self.events[0], "error", "privatekey"),
                              (self.events[0], "transitions", ["privatekey"])]:
            with self.subTest(key=key):
                original = obj[key]
                obj[key] = bad
                self.write()
                self.run_cli(False)
                obj[key] = original

    def test_mismatched_plan_and_bad_jsonl(self):
        self.write()
        plan = self.root / "plan.json"
        plan.write_text(plan.read_text("utf8").replace("secret123", "changed"), "utf8")
        self.run_cli(False)
        self.write()
        with (self.root / "events.jsonl").open("a", encoding="utf8") as stream:
            stream.write("privatekey\n")
        self.run_cli(False)
        plan.unlink()
        self.run_cli(False)


if __name__ == "__main__":
    unittest.main()

import unittest
from checks import FLOW
from play import chapter_faults


class ChapterGate(unittest.TestCase):
    def check(self, states, operation="warp", mounted=True):
        actions = {"steps": [{"op": operation}]}
        trace = [{"op": operation, "transitions": states},
                 {"op": "done", "state": "Chapter2Beginning", "mounted": mounted}]
        return chapter_faults(actions, trace)

    def test_story_only(self):
        self.assertEqual(self.check(FLOW), [])
        for op in ("checkpoint", "save", "load"):
            self.assertTrue(self.check(FLOW, op))

    def test_bad_route_even_when_end_state_is_correct(self):
        for sequence in (FLOW[:-1], FLOW[1:], FLOW + FLOW[-1:], list(reversed(FLOW))):
            self.assertTrue(self.check(sequence))
        self.assertTrue(self.check(FLOW, mounted=False))

import unittest

from gates import compile_step
from handling import case, evaluate
from play import missing_glyphs


class HandlingTests(unittest.TestCase):
    def test_controls_do_not_carry_expectations(self):
        plan, _ = case()
        for step in plan['steps']:
            action, _ = compile_step(step, 'pc')
            self.assertNotIn('expect', action)

    def test_fixture_is_bounded(self):
        for ratio in (-1, 100, float('nan')):
            with self.assertRaises(ValueError):
                compile_step(dict(op='corridor', x=ratio, z=2), 'pc')

    def test_no_trade_between_control_and_clearance(self):
        valid = dict(singlePress={'landing':True}, restYaw=0, lateral=2, recovery=-2,
                     bank=15, clearance=9, finish=402, depth=0, tireDepth=.01, tireGap=.01,
                     turnYaw=25, focusFrames=14, earlyMove=0, maxStep=.2, seatTravel=2,
                     overlapControl=.15, side=True, runup=True, nose=1.15, tail=1.15, escape=12)
        self.assertEqual([], evaluate(valid))
        for key, bad in dict(depth=.1, clearance=2, overlapControl=0, restYaw=10, nose=.3, tail=.45, escape=4,
                             lateral=.1, earlyMove=.4, maxStep=2, tireDepth=.1).items():
            self.assertTrue(evaluate(valid | {key: bad}), key)

    def test_missing_glyphs_are_deduplicated(self):
        msg = r'The character with Unicode value \u8F66 was not found in the font'
        self.assertEqual([r'\u8F66'], missing_glyphs(msg + '\n' + msg))

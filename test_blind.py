import json
import unittest

from blind import build_prompt, parse_action, validate_action


class BlindTest(unittest.TestCase):
    def test_turn(self):
        visible = {'screen_text': 'Start\n"Continue"', 'scene_description': 'A door'}
        past = [{'op': 'press', 'arg': 'left'}]
        prompt = build_prompt(visible, past)
        self.assertEqual(json.loads(prompt.split('\n', 1)[1]),
                         {'visible': visible, 'history': past})
        for step in [*past, {'op': 'hold', 'arg': 'interact', 'frames': 60},
                     {'op': 'wait', 'frames': 1}]:
            self.assertEqual(parse_action(json.dumps(step)), step)
            self.assertIsNot(validate_action(step), step)

    def test_no_observer_or_nested_data(self):
        for field in ('state', 'prompt', 'answer', 'expect', 'target', 'checkpoint', 'route'):
            with self.subTest(field=field), self.assertRaises(ValueError):
                build_prompt({'screen_text': 'Hello', field: 'secret'})
        for value in ({'answer': 'secret'}, ['secret'], True):
            with self.assertRaises(ValueError):
                build_prompt({'dialogue_text': value})

    def test_same_boundary_for_history_and_reply(self):
        press = {'op': 'press', 'arg': 'confirm'}
        invalid = [{'op': op, 'arg': 'confirm', 'frames': 1} for op in
                   ('checkpoint', 'warp', 'load', 'save', 'advance', 'confirmUntil',
                    'dismiss', 'text', 'observe')]
        invalid.extend([{**press, key: 'secret'} for key in
                        ('expect', 'state', 'targetState', 'warp', 'checkpoint', 'steps')])
        invalid.extend([{**press, 'frames': n} for n in (True, 0, -1, 61, 1.5, '2', None)])
        invalid.extend([{'op': 'hold', 'arg': 'forward'}, {'op': 'wait'},
                        {'op': 'press'}, {**press, 'arg': 'warp'},
                        {**press, 'op': 'wait', 'frames': 1}, [press], None])
        for step in invalid:
            with self.subTest(step=step):
                with self.assertRaises(ValueError):
                    parse_action(json.dumps(step))
                with self.assertRaises(ValueError):
                    build_prompt({}, [press, step])

    def test_no_ambiguous_replies(self):
        wait = '{"op":"wait","frames":2}'
        for reply in (wait + wait, 'do ' + wait, '[' + wait + ']',
                      '{"op":"warp","op":"wait","frames":2}'):
            with self.assertRaises(ValueError):
                parse_action(reply)


if __name__ == '__main__':
    unittest.main()

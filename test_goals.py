import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
import goals


class GoalTests(unittest.TestCase):
    def test_multiple_goals_require_full_coverage(self):
        self.cases[0]['goal'] = 'towing'
        self.assertEqual(goals.select(self.cases, goals=['towing', 'travel']), self.cases)
        self.assertFalse(goals.select(self.cases, goals=['towing', 'travel'], kind='car'))
        for goal in ('towing', 'enclosed_view'):
            observed = dict.fromkeys(goals.GOALS[goal], True)
            self.assertFalse(goals.judge(goal, observed))
            for key in observed:
                self.assertEqual(goals.judge(goal, {**observed, key: False}), [key])

    def test_stopping_at_boundary_is_not_parking(self):
        key = 'restricted_parking'
        observed = dict(approached=True, stayed_outside=True, parked=False,
                        exited=False, can_depart=True, bypass=True)
        self.assertEqual(goals.judge(key, observed), ['parked', 'exited'])
        observed.update(parked=True, exited=True)
        self.assertEqual(goals.judge(key, observed), [])
        for missing in tuple(observed):
            partial = observed.copy()
            del partial[missing]
            self.assertEqual(goals.judge(key, partial), [missing])

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.out = Path(folder.name)/'suite'
        self.adapter = Mock()
        self.cases = [dict(category='vehicle', kind=kind, scene='beach', subject=str(i),
                           goal='travel', observe=Mock(return_value=dict.fromkeys(goals.GOALS['travel'], True)))
                      for i, kind in enumerate(('motorcycle', 'car', 'motorcycle'))]

    def test_selection(self):
        self.assertEqual(len(goals.select(self.cases, category='vehicle')), 3)
        self.assertEqual(goals.select(self.cases, kind='motorcycle', scene='beach'), self.cases[::2])
        with self.assertRaises(ValueError):
            goals.run(self.adapter, 'pc', goals.select(self.cases, scene='ice'), self.out)
        self.adapter.launch.assert_not_called()

    def test_session(self):
        self.cases[0]['observe'].return_value.pop('moved')
        self.assertFalse(goals.run(self.adapter, 'pc', self.cases, self.out))
        self.adapter.launch.assert_called_once_with()
        self.adapter.close.assert_called_once_with()
        self.assertEqual([c['observe'].call_args.args[0] for c in self.cases],
                         [self.out/n for n in ('00','01','02')])

    def test_exception_closes_session(self):
        self.cases[0]['observe'].side_effect = RuntimeError('broken case')
        with self.assertRaisesRegex(RuntimeError, 'broken case'):
            goals.run(self.adapter, 'pc', self.cases, self.out)
        self.adapter.close.assert_called_once_with()

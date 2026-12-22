import unittest
from unittest.mock import Mock, patch

import phone_probe as phone


class PhoneProbeTests(unittest.TestCase):
    @patch.object(phone.time, 'sleep')
    @patch.object(phone, 'run', side_effect=['', '1,other,,,1,3,4', '0,test,,,1,12,34'])
    def test_retry_only_instance_zero(self, run, sleep):
        self.assertEqual('test', phone.instance()[1])
        self.assertEqual(3, run.call_count)

    def test_stick_bounds(self):
        self.assertEqual((82, 302, 2100), phone.stick_args("stick 82 302 2100"))
        for step in ("stick 640 0 100", "stick 0 360 100", "stick 0 0 5001", "stick 0 0 0"):
            with self.assertRaises(ValueError):
                phone.stick_args(step)

    def test_training_requires_damage_to_both(self):
        def check(*states):
            return phone.check_training("\n".join("OP pilot=... remaining=" + s for s in states))
        fresh = "2:100 1:100"
        self.assertTrue(check(fresh, "1:60 2:100", "2:20", ""))
        self.assertFalse(check(fresh, "1:60 2:100", ""))
        self.assertFalse(check("1:60 2:60", ""))
        self.assertFalse(check(fresh, "1:60 2:60", fresh, ""))

    @patch.object(phone, 'instance', return_value=['0', 'test', '', '', '1', '12', '34'])
    @patch.object(phone, 'run', return_value='TCP 127.0.0.1:5555 0.0.0.0:0 LISTENING 56')
    def test_reject_foreign_emulator(self, run, instance):
        with self.assertRaisesRegex(SystemExit, 'No verified'):
            phone.connect(False)
        run.assert_called_once_with('netstat', '-ano', '-p', 'TCP')

    def test_no_events_on_unsupported_display(self):
        shell = Mock(return_value='')
        with self.assertRaisesRegex(SystemExit, 'Unsupported'):
            with phone.dual_touch(shell):
                self.fail('Touch started')
        self.assertEqual(['getevent', 'dumpsys'], [c.args[0] for c in shell.call_args_list])

    @patch.object(phone.time, 'sleep')
    def test_release_on_capture_error(self, sleep):
        shell = Mock(side_effect=['ABS_MT_POSITION_X max 639, ABS_MT_POSITION_Y max 359, ABS_MT_SLOT',
                                 'SurfaceOrientation: 1 SurfaceWidth: 360px SurfaceHeight: 640px',
                                 '', '', '', ''])
        with self.assertRaises(TimeoutError):
            with phone.dual_touch(shell):
                raise TimeoutError()
        release = shell.call_args.args[0]
        self.assertEqual(2, release.count('3 57 -1'))
        self.assertIn('1 330 0', release)

import unittest
from unittest.mock import Mock, patch

import phone_probe as phone


class PhoneProbeTests(unittest.TestCase):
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

"""The Android rig's manifest change and its pinned inputs (host test, no emulator)."""
import struct
import sys
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).parent))
import android_rig as rig


def manifest(values, attribute=rig.SCREEN_ORIENTATION):
    chunks = struct.pack('<HHI2I', 0x0180, 8, 16, 0x01010003, attribute)
    for value in values:
        body = struct.pack('<IIIIHHHHHH', 1, 0, 0xffffffff, 0, 20, 20, 1, 0, 0, 0)
        body += struct.pack('<IIIHBBI', 0, 1, 0xffffffff, 8, 0, 0x10, value)
        chunks += struct.pack('<HHI', 0x0102, 16, 8 + len(body)) + body
    return struct.pack('<HHI', 3, 8, 8 + len(chunks)) + chunks


class Upright(unittest.TestCase):
    def test_landscape_becomes_portrait_and_nothing_else_moves(self):
        self.assertEqual(rig.upright(manifest([6, 1, 6])), (manifest([7, 1, 7]), 2))

    def test_another_attribute_with_the_same_value_is_left_alone(self):
        data = manifest([6], attribute=0x0101001d)
        self.assertEqual(rig.upright(data), (data, 0))


class Launch(unittest.TestCase):
    def fake(self, pids):
        calls, pids = [], iter(pids)

        def adb(*args, **_):
            calls.append(args)
            return next(pids, b'') if args[1] == 'pidof' else b'reply'
        return calls, adb

    def test_a_lost_start_is_sent_again_and_counted(self):
        calls, adb = self.fake([b''] * 1 + [b'123'])
        with mock.patch.object(rig, 'adb', adb), mock.patch.object(rig.time, 'sleep'), \
                mock.patch.object(rig.time, 'monotonic', side_effect=[0, 1, 99, 100, 101]):
            self.assertEqual(rig.launch(), (2, ['reply', 'reply']))
        self.assertEqual(sum('am start' in str(c) for c in calls), 2)

    def test_a_kodi_that_dies_is_a_failure_at_once(self):
        _, adb = self.fake([b'123', b''])
        with mock.patch.object(rig, 'adb', adb), mock.patch.object(rig, 'rpc', side_effect=AssertionError):
            with self.assertRaises(rig.Died):
                rig.start({}, 'first')


class Probe(unittest.TestCase):
    def run_probe(self, answers):
        answers, clock = iter(answers), iter(range(0, 10000, 5))
        result = {}
        adb = lambda *args, **_: next(answers, b'') if args[1] == 'cat' else b''
        with mock.patch.object(rig, 'adb', adb), mock.patch.object(rig, 'rpc') as rpc, mock.patch.object(rig.time, 'sleep'), \
                mock.patch.object(rig.time, 'monotonic', lambda: next(clock)):
            try:
                rig.probe(result)
            except RuntimeError as error:
                result['error'] = str(error)
        return result, rpc.call_count

    def test_finished(self):
        result, asked = self.run_probe([b'{"finished": false, "running": "https"}', b'{"finished": true}'])
        self.assertEqual((asked, result), (1, {'probe': {'finished': True}, 'probe_requests': 1}))

    def test_stuck_probe_names_the_step_and_is_not_asked_again(self):
        result, asked = self.run_probe([b'{"finished": false, "running": "https"}'] * 1000)
        self.assertEqual((asked, result['error']), (1, 'probe stopped at: https'))

    def test_dropped_request_is_asked_once_more_and_recorded(self):
        result, asked = self.run_probe([])
        self.assertEqual((asked, result['probe_requests'], result['error']), (2, 2, 'probe stopped at: never started'))


class Foundation(unittest.TestCase):
    def test_pins_are_complete(self):
        self.assertRegex(rig.SPEC['base']['commit'], r'^[0-9a-f]{40}$')
        for apk in rig.SPEC['kodi']['apks'].values():
            self.assertRegex(apk['sha256'], r'^[0-9a-f]{64}$')
            self.assertIn('kodi-21.3-', apk['path'])

    def test_root_copy_targets_the_same_kodi_home(self):
        self.assertEqual(rig.LOWER.split('/Android/')[1], rig.DATA.split('/Android/')[1])
        self.assertTrue(rig.LOWER.startswith('/data/media/0/'))

    def test_workflow_checks_out_the_pinned_base(self):
        text = (rig.ROOT / '.github/workflows/android-rig.yml').read_text()
        self.assertIn(rig.SPEC['base']['commit'], text)


if __name__ == '__main__':
    unittest.main()

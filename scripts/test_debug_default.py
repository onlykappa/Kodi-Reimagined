import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'migration/bundled-bootstrap/resources/lib'))
import debug_default as d


class Rpc:
    def __init__(self, on):
        self.on, self.calls = on, []

    def __call__(self, request):
        self.calls.append(request['method'])
        if request['method'] == 'Settings.GetSettingValue':
            return {'result': {'value': self.on}}
        self.on = request['params']['value']
        return {'result': True}


class DebugDefault(unittest.TestCase):
    def test_turns_it_off_once_and_never_again(self):
        with tempfile.TemporaryDirectory() as t:
            folder, rpc = Path(t) / 'a', Rpc(True)
            self.assertEqual(d.reset_once(rpc, folder), 'off')
            self.assertFalse(rpc.on)
            rpc.on = True                                    # the owner turns it back on by hand
            self.assertEqual(d.reset_once(rpc, folder), 'skipped')
            self.assertTrue(rpc.on)                          # and it stays on

    def test_already_off_is_left_alone(self):
        with tempfile.TemporaryDirectory() as t:
            rpc = Rpc(False)
            self.assertEqual(d.reset_once(rpc, Path(t)), 'already off')
            self.assertNotIn('Settings.SetSettingValue', rpc.calls)

    def test_a_failure_never_raises(self):
        def broken(request):
            raise OSError('no')
        with tempfile.TemporaryDirectory() as t:
            self.assertEqual(d.reset_once(broken, Path(t)), 'skipped')


if __name__ == '__main__':
    unittest.main()

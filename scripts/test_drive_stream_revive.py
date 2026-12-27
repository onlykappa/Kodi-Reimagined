"""The local Drive reader that preparation uses (drive_stream.DriveStream): iOS closes an app's sockets while it sleeps (build-854 log 57c23ca5: every video then failed to be inspected), so a job starts it again first."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import socket
import sys
import unittest
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.dont_write_bytecode = True
sys.path.insert(0, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))
import drive_stream as ds  # noqa: E402


class Fake:
    def __init__(self): self.calls = []
    def __call__(self, request, timeout):
        self.calls.append(request.full_url)
        class R:
            status = 206
            headers = {'Content-Range': 'bytes 0-9/10'}
            def read(self_, n=-1): return b'0123456789'
            def getcode(self_): return 206
            def close(self_): pass
        return R()


class Revive(unittest.TestCase):
    def make(self):
        stream = ds.DriveStream(lambda *a: 'token', open_url=Fake(), block_size=10)
        self.addCleanup(lambda: stream.server.shutdown() if stream.alive() else None)
        return stream

    def read(self, stream, item='abc'):
        with urllib.request.urlopen(stream.url(item), timeout=5) as reply:
            return reply.read()

    def test_a_working_reader_is_left_alone(self):
        stream = self.make(); port = stream.port
        self.assertTrue(stream.alive()); self.assertFalse(stream.ensure()); self.assertEqual(stream.port, port)
        self.assertEqual(self.read(stream), b'0123456789')

    def test_a_reader_whose_socket_iOS_closed_is_started_again_on_a_new_port_and_serves(self):
        stream = self.make(); old = stream.port
        stream.server.shutdown(); stream.server.server_close()    # the listening socket is gone, as iOS leaves it after the app slept
        self.assertFalse(stream.alive())
        self.assertTrue(stream.ensure())
        self.assertTrue(stream.alive())
        self.assertNotIn(':%d/' % old, stream.url('abc') + '/')   # the link a job asks for after ensure() uses the live port
        self.assertEqual(self.read(stream), b'0123456789')
        self.assertFalse(stream.ensure())

    def test_the_prepare_job_calls_it_before_asking_for_the_link_and_tolerates_a_double_without_it(self):
        text = (ROOT / 'migration/bundled-bootstrap/resources/lib/prepare_cloud.py').read_text()
        self.assertLess(text.index('_revive(q)'), text.index("source = q.stream.url(item['id'])"))
        import prepare_cloud as pc
        class Double: pass
        self.assertFalse(pc._revive(type('Q', (), {'stream': Double()})()))


if __name__ == '__main__':
    unittest.main()

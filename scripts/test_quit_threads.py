"""Kodi closes when asked (1.2 beta 1, also in 1.1 beta 14: after "Application stopped" kodi.exe stayed for minutes while the Windows service logged
"waiting on thread ..."). At stop Kodi raises SystemExit in each Python thread of the service and waits for all of them, daemon or not; a thread in a wait
with no time limit never runs Python again and is waited on for ever."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast
import queue
import sys
import threading
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BOOT = ROOT / 'migration/windows/service.kodi.windows.bootstrap'
sys.path.insert(0, str(BOOT))
sys.path.insert(1, str(ROOT / 'migration/bundled-bootstrap/resources/lib'))

import quit_guard

QUEUE_NAMES = ('job', 'queue', 'event', 'piece', 'todo', 'work', 'task')
ALLOWED = {
    ('playontv_ui.py', 'events.get()'): 'the Play on TV card waits on its own events inside a dialog script, not the service; a Cancel event always ends it',
}


def waits_without_limit(path):
    """Calls that block until something else happens and take no time limit: queue.get(), Event.wait(), Thread.join(), Lock.acquire()."""
    found = []
    for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)) or node.args or node.keywords:
            continue
        name, owner = node.func.attr, ast.unparse(node.func.value).lower()
        if name == 'get' and any(word in owner for word in QUEUE_NAMES) or name in ('wait', 'join', 'acquire'):
            found.append(ast.unparse(node))
    return found


class ServiceThreads(unittest.TestCase):

    def test_every_thread_service_py_starts_is_a_daemon(self):
        tree = ast.parse((BOOT / 'service.py').read_text(encoding='utf-8'))
        threads = [n for n in ast.walk(tree) if isinstance(n, ast.Call) and ast.unparse(n.func).endswith('Thread')]
        self.assertGreater(len(threads), 20)
        for call in threads:
            daemon = [k for k in call.keywords if k.arg == 'daemon']
            self.assertTrue(daemon and ast.unparse(daemon[0].value) == 'True', ast.unparse(call)[:120])

    def test_no_wait_without_a_time_limit(self):
        for path in sorted(BOOT.glob('*.py')):
            for call in waits_without_limit(path):
                self.assertIn((path.name, call), ALLOWED, '%s: %s waits with no time limit, so Kodi cannot close while it waits' % (path.name, call))

    def test_the_two_beta_1_waits_now_check_the_abort(self):
        for name in ('startup_loader.py', 'sports_measure.py'):
            self.assertIn('quit_guard.next_job(', (BOOT / name).read_text(encoding='utf-8'), name)

    def test_the_engine_watch_ends_when_kodi_closes(self):
        # 1.1 privacy pick d9684f3a: service.py starts engine_net.run (shared lib) on a thread; its loop must take the abort and never wait unbounded
        lib = ROOT / 'migration/bundled-bootstrap/resources/lib/engine_net.py'
        self.assertEqual(waits_without_limit(lib), [])
        self.assertIn('while not monitor.waitForAbort(EVERY):', lib.read_text(encoding='utf-8'))
        import engine_net

        class Gone:
            def waitForAbort(self, seconds):
                return True

        class Engine:
            def getSetting(self, key):
                return ''

            def setSetting(self, key, value):
                pass

        class Addon:
            def __init__(self, ident=None):
                pass
            getSetting, setSetting = Engine.getSetting, Engine.setSetting
        import types
        done = []
        worker = threading.Thread(target=lambda: done.append(engine_net.run(types.SimpleNamespace(LOGINFO=1, log=lambda *a: None, getCondVisibility=lambda c: False),
                                                                             types.SimpleNamespace(Addon=Addon), types.SimpleNamespace(Window=lambda ident: types.SimpleNamespace(getProperty=lambda key: '')), Gone(),
                                                                             lambda text: None)),
                                  daemon=True)
        worker.start()
        worker.join(5)
        self.assertFalse(worker.is_alive(), 'engine_net.run kept going after Kodi asked to close')
        self.assertEqual(done, [None], 'engine_net.run failed instead of returning')


class QuitGuard(unittest.TestCase):

    def test_next_job_returns_work_then_stops(self):
        jobs = queue.Queue()
        jobs.put('one')
        self.assertEqual(quit_guard.next_job(jobs, lambda: False, 0.01), 'one')
        flag = []
        threading.Timer(0.05, lambda: flag.append(1)).start()
        began = time.monotonic()
        self.assertIsNone(quit_guard.next_job(jobs, lambda: bool(flag), 0.01))
        self.assertLess(time.monotonic() - began, 1)

    def test_pause_ends_early_when_kodi_closes(self):
        began = time.monotonic()
        self.assertTrue(quit_guard.pause(30, lambda: time.monotonic() - began > 0.05, 0.01))
        self.assertLess(time.monotonic() - began, 1)
        self.assertFalse(quit_guard.pause(0.02, lambda: False, 0.01))

    def test_photo_pool_workers_end_when_kodi_closes(self):
        import startup_loader
        closing = []
        original = quit_guard.stopping
        quit_guard.stopping = lambda: bool(closing)
        try:
            # next_job's default is bound at definition, so the pool is driven through a patched next_job
            real_next = quit_guard.next_job
            quit_guard.next_job = lambda jobs: real_next(jobs, lambda: bool(closing), 0.01)
            before = set(threading.enumerate())
            pool = startup_loader.DaemonPool(3)
            done = []
            pool.submit(done.append, 'x')
            time.sleep(0.1)
            self.assertEqual(done, ['x'])
            workers = [t for t in threading.enumerate() if t not in before]
            self.assertEqual(len(workers), 3)
            closing.append(1)
            for worker in workers:
                worker.join(2)
                self.assertFalse(worker.is_alive())
        finally:
            quit_guard.stopping = original
            quit_guard.next_job = real_next


class WaitPlace(unittest.TestCase):
    """Beta 2: three threads called Thread-N held up the quit and the log said only selectors.py:314; it now also names the add-on file that started the wait."""

    def test_the_log_names_the_add_on_file_behind_a_standard_library_wait(self):
        import service
        code = compile('\n\n\ndef inner(f):\n    return f()\n\ndef outer(f):\n    return inner(f)\n', '/x/addons/service.kodi.windows.bootstrap/drive_proxy.py', 'exec')
        scope = {}
        exec(code, scope)
        found = []
        scope['outer'](lambda: found.append(service.wait_place(sys._getframe())))
        self.assertTrue(found[0].startswith('test_quit_threads.py:'))          # the innermost line comes first
        self.assertIn('drive_proxy.py:5', found[0])                              # inner() in the add-on's file
        self.assertIn('drive_proxy.py:8', found[0])                              # and outer()


if __name__ == '__main__':
    unittest.main()

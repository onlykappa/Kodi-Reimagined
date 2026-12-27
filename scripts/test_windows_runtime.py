"""Worker lifetime: independent failure recovery, no duplicate owner, clean abort."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util
from pathlib import Path
import threading
import time
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('windows_runtime',ROOT/'migration/windows/service.kodi.windows.bootstrap/runtime.py')
runtime=importlib.util.module_from_spec(spec);spec.loader.exec_module(runtime)


class Monitor:
    def __init__(self):self.stop=threading.Event()
    def abortRequested(self):return self.stop.is_set()
    def waitForAbort(self,seconds):return self.stop.wait(min(seconds,.02))


class Workers(unittest.TestCase):
    def test_failure_retries_without_stopping_healthy_worker_and_shutdown_joins(self):
        monitor=Monitor();healthy=threading.Event();recovered=threading.Event();calls=[];reports=[]
        supervisor=runtime.Supervisor(monitor,reports.append,lambda message:None)
        def bad():
            calls.append(1)
            if len(calls)==1:raise OSError('synthetic private value')
            recovered.set();monitor.stop.wait()
        def good():healthy.set();monitor.stop.wait()
        supervisor.start('bad',bad);supervisor.start('good',good)
        self.assertTrue(healthy.wait(2));self.assertTrue(recovered.wait(2))
        with self.assertRaises(ValueError):supervisor.start('good',good)
        monitor.stop.set();supervisor.run()
        self.assertTrue(all(not t.is_alive() for t in supervisor.threads))
        self.assertEqual(len(calls),2)
        self.assertEqual(set(reports[-1]),{'bad','good'})
        self.assertTrue(all(s['state']=='stopped' for s in reports[-1].values()))
        self.assertNotIn('private',str(reports))

    def test_partial_startup_failure_cancels_started_workers(self):
        monitor=runtime.WorkerMonitor(Monitor())
        started=threading.Event()
        supervisor=runtime.Supervisor(monitor,lambda state:None,lambda message:None)
        def running():
            started.set()
            while not monitor.waitForAbort(.05):pass
        supervisor.start('first',running);self.assertTrue(started.wait(2))
        with patch.object(runtime.threading.Thread,'start',side_effect=RuntimeError),self.assertRaises(RuntimeError):
            supervisor.start('second',running)
        supervisor.close()
        self.assertTrue(monitor.abortRequested())
        self.assertTrue(all(not thread.is_alive() for thread in supervisor.threads))

    def test_unexpected_return_is_retried(self):
        monitor=Monitor();calls=[]
        supervisor=runtime.Supervisor(monitor,lambda state:None,lambda message:None)
        def work():
            calls.append(1)
            if len(calls)>=2:monitor.stop.set()
        supervisor.start('short',work)
        self.assertTrue(monitor.stop.wait(2));supervisor.run()
        self.assertGreaterEqual(len(calls),2)


if __name__=='__main__':unittest.main()

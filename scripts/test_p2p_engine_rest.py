import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys,unittest
from pathlib import Path
import shared_files
sys.path.insert(0,str(shared_files.LIB))
import p2p_engine_rest as e


def setUpModule():      # the engine is the PC's; a phone is never let near one (test_phone_no_p2p.py)
    import p2p_switch
    from unittest import mock
    pc = mock.patch.object(p2p_switch, 'windows', lambda: True)
    pc.start()
    unittest.addModuleCleanup(pc.stop)


class Rest(unittest.TestCase):
    def opener(self,calls,fail=False):
        def open_url(url,timeout=0):
            calls.append(url)
            if fail:raise OSError('down')
            return type('R',(),{'close':lambda s:None})()
        return open_url

    def test_wake_and_rest_use_the_engines_session_routes(self):
        calls=[]
        self.assertTrue(e.wake(self.opener(calls),confirmed=lambda:True));self.assertTrue(e.rest(self.opener(calls)))
        self.assertEqual(calls,['http://127.0.0.1:18220/torrents/resume','http://127.0.0.1:18220/torrents/pause'])

    def test_an_engine_that_is_not_running_is_not_an_error(self):
        lines=[];self.assertFalse(e.rest(self.opener([],fail=True),lines.append));self.assertTrue(any('not sent' in l for l in lines))

    def test_it_rests_when_the_video_ends_not_before(self):
        calls=[];states=iter([False,True,True,False]);ticks=[]
        done=e.rest_when_done(lambda:next(states),lambda s:ticks.append(s) or False,self.opener(calls))
        self.assertTrue(done);self.assertEqual(calls,['http://127.0.0.1:18220/torrents/pause']);self.assertEqual(len(ticks),2)

    def test_a_video_that_never_starts_rests_the_engine_after_the_wait(self):
        calls=[];self.assertTrue(e.rest_when_done(lambda:False,lambda s:False,self.opener(calls),wait_start=3,tick=1))
        self.assertEqual(len(calls),1)

    def test_kodi_closing_ends_the_wait_without_a_call(self):
        calls=[];self.assertFalse(e.rest_when_done(lambda:True,lambda s:True,self.opener(calls)));self.assertEqual(calls,[])


class StopIsSeenAtOnce(unittest.TestCase):
    def test_a_closed_film_is_acted_on_within_a_fifth_of_a_second(self):
        """Sir 2026-12-26: "when someone ends a stream all p2p traffic is ended instantly". The film was looked at once a second."""
        playing = [True, True, True, False]
        waits, seen = [], []
        e.rest_when_done(lambda: playing.pop(0), None, sleep=lambda seconds: waits.append(seconds), position=lambda: (10.0, 100.0),
                            stopped=lambda: seen.append(sum(waits)))
        self.assertEqual(len(seen), 1)
        self.assertTrue(waits and max(waits) <= 0.2, waits)


if __name__=='__main__':unittest.main()

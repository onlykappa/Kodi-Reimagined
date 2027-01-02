"""The mark of a running check (check_mark.py): fresh while its thread lives, gone after it, worth nothing when nobody renews it."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys
import threading
import time
import unittest
import shared_files

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, str(shared_files.LIB))
import check_mark


class Home(object):
    def __init__(self):
        self.props = {}

    def getProperty(self, name):
        return self.props.get(name, '')

    def setProperty(self, name, value):
        self.props[name] = value


class Mark(unittest.TestCase):
    def test_it_holds_while_the_check_lives_and_goes_with_it(self):
        home, go = Home(), threading.Event()
        keeper = check_mark.hold(home, threading.Thread(target=lambda: go.wait(10)), beat=.02)
        self.assertTrue(check_mark.running(home))
        check_mark.halt(home)
        self.assertTrue(check_mark.halted(home))
        go.set()
        keeper.join(5)
        self.assertEqual((check_mark.running(home), check_mark.halted(home)), (False, False))

    def test_a_mark_nobody_renews_is_worth_nothing(self):
        home = Home()
        home.setProperty(check_mark.BUSY, str(time.time() - check_mark.STALE - 1))
        self.assertFalse(check_mark.running(home))
        home.setProperty(check_mark.BUSY, '1')
        self.assertFalse(check_mark.running(home))
        self.assertFalse(check_mark.running(None))

    def test_kodis_own_checks_ask_about_it(self):
        with open(os.path.join(shared_files.LIB, 'provider_autocheck.py'), encoding='utf-8') as handle:
            quiet = handle.read().split('def quiet(self):')[1].split('def vpn_on')[0]
        self.assertIn('if check_mark.running(self.home)', quiet)


if __name__ == '__main__':
    unittest.main()

"""Version 1.1 board download-4: the confirm and notice card replaces Kodi's yes/no and OK boxes on the download path (Windows)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util,re,sys,unittest
from pathlib import Path
from unittest import mock
import shared_files

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(shared_files.LIB))
import win_dialogs
spec=importlib.util.spec_from_file_location('confirmsheet',ROOT/'migration/windows/ui/confirmsheet.py')
sheet=importlib.util.module_from_spec(spec);spec.loader.exec_module(sheet)


class Real(object):
    def __init__(self):self.calls=[]
    def yesno(self,*a,**k):self.calls.append('yesno');return True
    def ok(self,*a,**k):self.calls.append('ok');return True
    def select(self,*a,**k):return 3


class ConfirmCard(unittest.TestCase):
    def test_xml_has_both_buttons_for_every_size_and_ids_match(self):
        xml=sheet.window()
        self.assertEqual(xml.count('<control type="button" id="9801"'),3*(1+1+1)+1+len(sheet.SHAPES))   # three sizes each of: one pill, two pills, board popups-06 "Stream failed" (three); and its "No sources found" (two, one size)
        self.assertEqual(xml.count('<control type="button" id="9802"'),3*(0+1+1)+1+len(sheet.SHAPES))
        self.assertEqual(xml.count('<control type="button" id="9803"'),3*(0+0+1))
        self.assertEqual((sheet.UPPER,sheet.LOWER),(win_dialogs.UPPER,win_dialogs.LOWER))
        self.assertEqual(win_dialogs.WINDOW,sheet.FILE)

    def test_card_size_grows_with_the_text(self):
        self.assertEqual([win_dialogs.size_of(t) for t in ('x'*40,'x'*150,'x'*300)],['s','m','l'])

    def test_a_card_that_cannot_open_falls_back_to_the_real_box(self):
        real=Real()
        with mock.patch.object(win_dialogs,'card',side_effect=RuntimeError('no xml')),mock.patch.object(win_dialogs,'_log'):
            d=win_dialogs.Dialog(real)
            d.yesno('a','b');d.ok('a','b')
        self.assertEqual(real.calls,['yesno','ok'])

    def test_answers(self):
        d=win_dialogs.Dialog(Real())
        with mock.patch.object(win_dialogs,'card',return_value=0):self.assertTrue(d.yesno('a','b'));self.assertTrue(d.retry('a','b'))
        with mock.patch.object(win_dialogs,'card',return_value=1):self.assertFalse(d.yesno('a','b'));self.assertFalse(d.retry('a','b'))

    def test_other_dialogs_pass_through_and_phone_is_untouched(self):
        real=Real()
        self.assertEqual(win_dialogs.Dialog(real).select('t',['a']),3)
        with mock.patch.object(win_dialogs.os,'name','posix'):self.assertIs(win_dialogs.wrap(real),real)

    def test_download_path_uses_it(self):
        for rel in ('migration/bundled-bootstrap/download.py','migration/bundled-bootstrap/resources/lib/provider_fallback_hooks.py'):
            self.assertIn('win_dialogs',(shared_files.path(rel)).read_text(encoding='utf-8'))


if __name__=='__main__':unittest.main()

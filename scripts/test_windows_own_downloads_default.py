"""Version 1.1 (beta 5 live test): the Download button ignored Where downloads go because "Download with the app itself" was off. On the PC it is on by default, once."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util,json,sys,tempfile,unittest
from pathlib import Path
from unittest import mock
import shared_files

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(shared_files.LIB))
spec=importlib.util.spec_from_file_location('win_service',ROOT/'migration/windows/service.kodi.windows.bootstrap/service.py')
service=importlib.util.module_from_spec(spec)
with mock.patch.dict(sys.modules,{'xbmc':mock.MagicMock(),'xbmcgui':mock.MagicMock(),'xbmcvfs':mock.MagicMock(),'xbmcaddon':mock.MagicMock()}):
    spec.loader.exec_module(service)


class FakeXbmc(object):
    def __init__(self,on=False):self.on,self.calls=on,[]
    def getCondVisibility(self,expr):return self.on
    def executebuiltin(self,command,wait=False):
        self.calls.append(command)
        if command=='Skin.SetBool(Stream.OwnDownloads)':self.on=True


class OwnDownloadsDefault(unittest.TestCase):
    def test_switch_is_turned_on_once_and_a_person_who_turns_it_off_keeps_that(self):
        with tempfile.TemporaryDirectory() as profile:
            xbmc=FakeXbmc();logs=[]
            self.assertTrue(service.default_own_downloads(xbmc,profile,logs.append))
            self.assertIn('Skin.SetBool(Stream.OwnDownloads)',xbmc.calls)
            xbmc.on=False;xbmc.calls.clear()        # the person switches it off later
            self.assertFalse(service.default_own_downloads(xbmc,profile,logs.append))
            self.assertEqual(xbmc.calls,[])

    def test_an_already_on_switch_is_not_toggled_off(self):
        with tempfile.TemporaryDirectory() as profile:
            xbmc=FakeXbmc(on=True)
            service.default_own_downloads(xbmc,profile,lambda text:None)
            self.assertEqual(xbmc.calls,[])

    def test_with_the_switch_on_the_route_file_decides_where_it_goes(self):
        import own_download,download_route
        self.assertTrue(own_download.enabled(lambda expr:True))
        with tempfile.TemporaryDirectory() as profile:
            (Path(profile)/download_route.NAME).write_text(json.dumps({'all':'pc'}),encoding='utf-8')
            with mock.patch.object(download_route,'pc_available',lambda:True),mock.patch.object(download_route,'drive_signed',lambda:True),mock.patch.object(download_route,'premiumize_signed',lambda p=None:True):
                self.assertEqual(own_download._destination(profile,None,None,'movie'),'pc')
            (Path(profile)/download_route.NAME).write_text(json.dumps({'all':'drive'}),encoding='utf-8')
            with mock.patch.object(download_route,'pc_available',lambda:True),mock.patch.object(download_route,'drive_signed',lambda:True),mock.patch.object(download_route,'premiumize_signed',lambda p=None:True):
                self.assertEqual(own_download._destination(profile,None,None,'movie'),'drive')

    def test_the_pc_settings_page_drops_testing_and_the_drive_promise(self):
        text=(ROOT/'scripts/windows_apply_ui.py').read_text(encoding='utf-8')
        for words in ('Downloads (testing)','Tap a quality, it goes to Drive'):self.assertIn(words,text)
        shared=(shared_files.LIB/'settings_page.py').read_text(encoding='utf-8')
        self.assertIn('Downloads (testing)',shared)       # the phone keeps its words

    def test_the_streaming_page_the_pc_draws_says_downloads_not_testing(self):
        sys.path.insert(0,str(ROOT/'migration/windows/service.kodi.windows.bootstrap'))
        with mock.patch.dict(sys.modules,{'xbmc':mock.MagicMock(),'xbmcgui':mock.MagicMock(),'xbmcvfs':mock.MagicMock(),'xbmcaddon':mock.MagicMock()}):
            import p2p_switch
            with mock.patch.object(p2p_switch,'windows',lambda:True):import settings_page,switch_pages      # the page the PC draws, also when this test runs on Linux
            lib=str(shared_files.LIB)
            captions=[c for c,_ in switch_pages.groups('streaming',lib)]
            lines=list(switch_pages.notes('streaming',lib).values());notes=' '.join(lines)      # read in here: after the `with` the page would be loaded anew, on Linux as the phone's
        self.assertIn('Downloads',captions);self.assertNotIn('Downloads (testing)',captions)
        self.assertIn('Where downloads go',notes);self.assertNotIn('as before. On: the app searches and shows',notes)
        self.assertTrue(all(len(n)<=130 for n in lines))      # a help line the page draws in two lines (the third was clipped)


if __name__=='__main__':unittest.main()

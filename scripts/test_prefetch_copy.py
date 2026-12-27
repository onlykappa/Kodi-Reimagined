"""A copy that may play next is prefetched by the proxy (next episode, the most likely movie, the first two Continue Watching items)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys,types,unittest,time
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib'))
sys.path.insert(0,str(ROOT/'migration/bundled-bootstrap/resources/lib'))
import ios_library as lib

class Win:
    def __init__(self,port):self.port=port
    def getProperty(self,key):return self.port if key=='KodiIOS.DriveProxy' else ''

class Prefetch(unittest.TestCase):
    def run_with(self,port,path,asked):
        gui=types.SimpleNamespace(Window=lambda ident:Win(port))
        saved=sys.modules.get('xbmcgui');sys.modules['xbmcgui']=gui
        try:
            ok=lib.prefetch_copy(path,ask=lambda p,f:asked.append((p,f)))
            time.sleep(0.1)
            return ok
        finally:
            if saved is None:sys.modules.pop('xbmcgui',None)
            else:sys.modules['xbmcgui']=saved
    def test_a_drive_copy_is_prefetched_through_the_proxy_on_a_thread(self):
        asked=[]
        path='plugin://plugin.googledrive/?action=play&content_type=video&driveid=D&item_id=FILE1'
        self.assertTrue(self.run_with('8123',path,asked));self.assertEqual(asked,[(8123,'FILE1')])
    def test_nothing_happens_without_a_proxy_or_for_a_phone_file(self):
        asked=[]
        self.assertFalse(self.run_with('','plugin://plugin.googledrive/?action=play&driveid=D&item_id=F',asked))
        self.assertFalse(self.run_with('8123','/var/mobile/Kodi Downloads/TV Shows/x.mp4',asked));self.assertEqual(asked,[])

class PcListing(unittest.TestCase):
    """PC 2026-12-18: a prefetch asked while a Library page is listed waits for the listing (Lanterns' season page took 3.39 s beside the reads)."""
    def ask(self,asked,listing):
        import threading
        gui=types.SimpleNamespace(Window=lambda ident:Win('8123'))
        saved=sys.modules.get('xbmcgui');sys.modules['xbmcgui']=gui
        old=(lib.LISTING[0],lib.PC_PREFETCH_AFTER,lib.os.name)
        lib.LISTING[0]=listing;lib.PC_PREFETCH_AFTER=0.0;lib.os.name='nt'
        try:return lib.prefetch_copy('plugin://plugin.googledrive/?action=play&item_id=F',ask=lambda p,f:asked.append(f))
        finally:
            lib.LISTING[0],lib.PC_PREFETCH_AFTER,lib.os.name=old
            if saved is None:sys.modules.pop('xbmcgui',None)
            else:sys.modules['xbmcgui']=saved
    def test_waits_for_the_listing_on_the_pc(self):
        import threading
        asked=[];listing=threading.Event()
        self.assertTrue(self.ask(asked,listing));time.sleep(0.2);self.assertEqual(asked,[])
        listing.set();time.sleep(0.2);self.assertEqual(asked,['F'])
    def test_outside_a_listing_it_starts_at_once(self):
        asked=[]
        self.assertTrue(self.ask(asked,None));time.sleep(0.2);self.assertEqual(asked,['F'])
    def test_the_listing_releases_its_prefetches_even_when_it_fails(self):
        text=(ROOT/'migration/import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_library.py').read_text(encoding='utf-8')
        start=text.index('def directory(handle,params):');body=text[start:text.index('def _directory',start)]
        self.assertIn('finally:',body);self.assertIn('listing.set();LISTING[0]=None',body)

if __name__=='__main__':unittest.main()

"""Live channel logos: saved as files, only drawable kinds, never raises; the checked Spokane logos win; a call sign finds its logo."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import io,os,sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'migration/bundled-bootstrap/resources/lib'))
import live_logos as ll,live_stations as ls,live_tv

PNG=b'\x89PNG\r\n\x1a\n'+b'0'*200
JPG=b'\xff\xd8\xff\xe0'+b'0'*200
ICO=b'\x00\x00\x01\x00'+b'0'*200

class Reply(io.BytesIO):
    def __enter__(self):return self
    def __exit__(self,*a):return False

def opener(body):
    def go(request,timeout):return Reply(body)
    return go

class Saved(unittest.TestCase):
    def setUp(self):
        self.dir=tempfile.TemporaryDirectory();self.addCleanup(self.dir.cleanup);ll.use(self.dir.name);ll._tried.clear()
    def test_a_logo_is_saved_and_then_served_as_a_file(self):
        url='https://x.example/a.png?size=2'
        self.assertEqual(ll.local(url),url)
        path=ll.fetch(url,opener(PNG));self.assertTrue(path.endswith('.png') and os.path.exists(path));self.assertEqual(ll.local(url),path)
        jpg=ll.fetch('https://x.example/b',opener(JPG));self.assertTrue(jpg.endswith('.jpg'))
    def test_what_kodi_cannot_draw_or_a_bad_answer_is_not_kept(self):
        self.assertEqual(ll.fetch('https://x.example/i.ico',opener(ICO)),'')
        self.assertEqual(ll.fetch('https://x.example/big.png',opener(PNG+b'0'*ll.MAX_BYTES)),'')
        def boom(request,timeout):raise OSError('down')
        self.assertEqual(ll.fetch('https://x.example/n.png',boom),'')
        self.assertEqual(ll.local('https://x.example/n.png'),'https://x.example/n.png')
        self.assertEqual(ll.local(''),'');self.assertEqual(ll.local('special://skin/a.png'),'special://skin/a.png')
    def test_warm_saves_each_address_once_and_redraws(self):
        calls=[];urls=['https://x.example/%d.png'%n for n in range(30)]+[None,'']
        thread=ll.warm(urls,lambda:calls.append(1),opener(PNG));thread.join(5)
        self.assertEqual(calls,[1]);self.assertEqual(len(os.listdir(self.dir.name+'/live_logos')),ll.PER_RUN)
        again=ll.warm(urls,lambda:calls.append(1),opener(PNG));again.join(5)      # the next draw takes the six that were left, not the saved ones again
        self.assertEqual(len(os.listdir(self.dir.name+'/live_logos')),30)
        self.assertIsNone(ll.warm(urls,lambda:calls.append(1),opener(PNG)))
    def test_no_folder_means_nothing_is_done(self):
        ll.use('');self.assertIsNone(ll.warm(['https://x.example/a.png'],lambda:None));self.assertEqual(ll.local('https://x.example/a.png'),'https://x.example/a.png')

class Names(unittest.TestCase):
    def test_the_checked_spokane_logos_and_call_sign_lookup(self):
        self.assertEqual(set(ls.LOGOS),{'krem','kxly','khq'})
        self.assertEqual(ls.logo_for('KXLY 4 News Now (ABC)'),ls.LOGOS['kxly']);self.assertEqual(ls.logo_for('KHQ NonStop Local (NBC)'),ls.LOGOS['khq'])
        self.assertEqual(ls.logo_for('KREM 2 Spokane (CBS)'),ls.LOGOS['krem']);self.assertEqual(ls.logo_for('Kremlin Today'),'');self.assertEqual(ls.logo_for(''),'')
    def test_a_card_without_a_logo_gets_the_checked_one_and_keeps_its_own(self):
        base={'name':'KHQ NonStop Local (NBC)','url':'http://x/a.m3u8'}
        self.assertEqual(live_tv.card(dict(base),None,0)['logo'],ls.LOGOS['khq'])
        self.assertEqual(live_tv.card(dict(base,logo='http://own/logo.png'),None,0)['logo'],'http://own/logo.png')
        self.assertEqual(live_tv.card({'name':'BBC News','url':'http://x/b'},None,0)['logo'],'')

if __name__=='__main__':unittest.main()

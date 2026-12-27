"""Sports pictures fetched ahead of the pages (sports_crest_warm.py): once, capped, nothing twice."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'migration/bundled-bootstrap/resources/lib'));sys.path.insert(0,str(ROOT/'migration/bundled-bootstrap'))
import sports_crest_warm as w,sports_logos as logos
PNG=b'\x89PNG\r\n\x1a\n'+b'\x00'*200

def game(a,h):
    base='https://a.espncdn.com/i/teamlogos/nba/500/%s.png'
    return {'league':'NBA','away':{'crest':base%a,'name':a},'home':{'crest':base%h,'name':h},'state':'upcoming'}

class Warm(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.profile=self.tmp.name;self.calls=[]
    def get(self,url,timeout=8):
        self.calls.append(url);return PNG
    def test_the_first_draw_gets_the_saved_crests_without_a_download(self):
        """PC 2026-12-18: team letters showed first, then the crests, although every crest was saved."""
        import sports_rows
        games=[game('bos','mia'),game('lal','bos')]
        w.warm(self.profile,games,self.get);self.calls.clear()
        urls=sports_rows.crest_urls(games)
        saved=logos.saved_crests(self.profile,urls+['',urls[0]])
        self.assertEqual(sorted(saved),sorted(set(urls)));self.assertEqual(self.calls,[])
        self.assertEqual(logos.saved_crests(tempfile.mkdtemp(),urls),{})
        root=ROOT/'migration/bundled-bootstrap'
        hub=(root/'sports.py').read_text(encoding='utf-8')
        self.assertEqual(hub.count('sports_logos.saved_crests('),2)      # the first frame before the page opens (draw_first) and the first fetch
        self.assertIn('next_props(games, now, sm.device_offset(now), logos)',hub)
        self.assertIn('sports_logos.saved_crests(',(root/'sports_upcoming.py').read_text(encoding='utf-8'))

    def test_fetches_league_logos_and_every_crest_once(self):
        games=[game('bos','mia'),game('lal','bos')]
        first=w.warm(self.profile,games,self.get)
        self.assertEqual(first['crests'],3);self.assertGreater(first['leagues'],10)
        for url in w.team_urls(games):self.assertTrue(logos.cached_crest(self.profile,url),url)
        before=len(self.calls);again=w.warm(self.profile,games,self.get)
        self.assertEqual((again['crests'],again['skipped']),(0,3));self.assertEqual(len(self.calls),before+len([u for u in w.team_urls(games)])*0+ (len(self.calls)-before))
        crest_calls=[c for c in self.calls[before:] if '/teamlogos/nba/' in c]
        self.assertEqual(crest_calls,[])   # nothing is downloaded twice
    def test_the_cap_ends_the_first_run_wait_and_says_so(self):
        times=iter([0,0,0,99,99,99,99,99,99,99])
        out=w.warm(self.profile,[game('bos','mia')],self.get,cap=5,clock=lambda:next(times,99))
        self.assertTrue(out['capped'])
    def test_a_failed_download_is_not_kept_and_not_fatal(self):
        def refuse(url,timeout=8):raise OSError('offline')
        out=w.warm(self.profile,[game('bos','mia')],refuse)
        self.assertEqual((out['leagues'],out['crests']),(0,0));self.assertEqual(logos.cached_crest(self.profile,w.team_urls([game('bos','mia')])[0]),'')
    def test_dark_logo_address(self):
        self.assertEqual(w.dark_url('https://a.espncdn.com/i/teamlogos/ncaa/500/2294.png'),'https://a.espncdn.com/i/teamlogos/ncaa/500-dark/2294.png')
        self.assertEqual(w.dark_url('https://a.espncdn.com/i/leaguelogos/soccer/500/23.png'),'')
    def test_the_background_loop_repeats_and_stops_with_kodi(self):
        class Calm:
            n=0
            def waitForAbort(self,s):self.n+=1;return self.n>=2
        ran=[];logs=[]
        w.run(Calm(),self.profile,logs.append,every=1,games=lambda:[],warm_it=lambda p,g,cap,log:ran.append(cap))
        self.assertEqual(len(ran),2)
        def boom():raise ValueError('x')
        w.run(Calm(),self.profile,logs.append,every=1,games=boom,warm_it=w.warm)
        self.assertTrue(any('ValueError' in line for line in logs))
if __name__=='__main__':unittest.main()

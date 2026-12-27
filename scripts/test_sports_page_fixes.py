import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json,sys,unittest
from pathlib import Path
import xml.etree.ElementTree as ET
LIB=Path(__file__).resolve().parents[1]/'migration/bundled-bootstrap/resources/lib'
sys.path.insert(0,str(LIB))
import portrait as p, sports_game_page as pg, sports_source_view as view, sports_source_check as check, sports_jet


class Rows(unittest.TestCase):
    def test_every_row_is_visible_only_while_it_has_a_pill(self):
        """ISSUE-631: a loop variable overwrote the row's own condition, so the 24 slots all took space (a long black gap, the tabs pushed off the screen)."""
        root=ET.fromstring(pg.page(p).encode())
        lst=[c for c in root.iter('control') if c.get('id')==str(pg.LIST)][0]
        rows=[c for c in lst.findall('control') if c.findtext('height')==str(pg.ROW_H) and 'pill' in (c.findtext('visible') or '')]
        self.assertEqual(len(rows),pg.SLOTS)
        for n,row in enumerate(rows):
            self.assertEqual(row.findtext('visible'),'!String.IsEmpty(Window().Property(source.%d.pill)) + String.IsEmpty(Window().Property(sources.scroll))'%n)


class Speed(unittest.TestCase):
    def test_speed_is_shown_only_for_a_stream_that_was_downloaded_to_measure(self):
        ok={'state':check.WORKING,'mbps':6.14}
        self.assertEqual(view.speed_text(ok),'6.1 Mb/s');self.assertEqual(view.speed_text({'state':check.WORKING,'mbps':42.0}),'42 Mb/s')
        self.assertEqual(view.speed_text(dict(ok,played=True)),'');self.assertEqual(view.speed_text({'state':check.DEAD,'mbps':5}),'');self.assertEqual(view.speed_text(None),'')
        self.assertEqual(view._meta(214,ok),'6.1 Mb/s · 214 watching');self.assertEqual(view._meta(0,ok),'6.1 Mb/s');self.assertEqual(view._meta(0,None),'')

    def test_probe_of_a_plain_stream_reports_its_real_speed(self):
        body=b'x'*400000
        result=check.probe(lambda url,h,t,m=None:(200,body,0.5),'https://x.invalid/live.ts')
        self.assertAlmostEqual(result['mbps'],6.4,places=1)


class Payload(unittest.TestCase):
    def test_the_play_payload_carries_the_game_for_the_opening_card(self):
        class Home:
            def __init__(self):self.props={}
            def setProperty(self,k,v):self.props[k]=v
            def getProperty(self,k):return self.props.get(k,'')
        home=Home();launched=[]
        import types,sys as _s
        _s.modules.setdefault('sports_crew_context',types.SimpleNamespace(cancel_current=lambda h:None))
        sports_jet.play_request({'id':'own-1','play':'{}','game':{'away':{'code':'STET'},'home':{'code':'MIA'}}},lambda t:None,window=home,launch=lambda *a:launched.append(a))
        payload=json.loads(next(v for k,v in home.props.items() if k.startswith(sports_jet.PLAY)))
        self.assertEqual(payload['game']['away']['code'],'STET')

if __name__=='__main__':unittest.main()

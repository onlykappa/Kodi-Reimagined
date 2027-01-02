"""Version 1.1 boards download-1 (season picker), download-3 (select episodes), download-5 (season versions): the Windows pick card and what feeds it."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import datetime,importlib.util,sys,unittest
from pathlib import Path
import xml.dom.minidom as xml_dom
import shared_files

ROOT=Path(__file__).resolve().parents[1]
LIB=shared_files.LIB
sys.path.insert(0,str(LIB))
import win_pick,win_download_flow as flow
spec=importlib.util.spec_from_file_location('pickcard',ROOT/'migration/windows/ui/pickcard.py')
card=importlib.util.module_from_spec(spec);spec.loader.exec_module(card)
import season_sources as ss


class PickCard(unittest.TestCase):
    def test_window_parses_and_ids_match_the_python_side(self):
        xml=card.window()
        xml_dom.parseString(xml.encode())
        for name in ('HEADER','PRIMARY','CLOSE_BESIDE','CLOSE_ALONE','LIST_WITH','LIST_WITHOUT'):
            self.assertEqual(getattr(card,name),getattr(win_pick,name))
            self.assertIn('id="%d"'%getattr(card,name),xml)
        self.assertEqual(card.FILE,win_pick.WINDOW)

    def test_a_name_has_the_room_that_the_words_at_the_right_leave(self):
        """PC, 2026-12-31: episode names were cut with half the row empty."""
        rows=[c for c in xml_dom.parseString(card._list(1,0,7,False)).getElementsByTagName('control') if '$INFO[ListItem.Label]' in c.toxml() and c.getAttribute('type')=='label']
        width=lambda *need:{int(c.getElementsByTagName('width')[0].firstChild.data) for c in rows if all(x in c.getElementsByTagName('visible')[0].firstChild.data for x in need)}
        self.assertEqual(width(' + !String.IsEmpty(ListItem.Property(lead)) + String.IsEmpty(ListItem.Label2)'),{card.RW-232-24})
        sys.path.insert(0,str(ROOT/'migration/windows/ui'))
        import reimagined_wordsui
        self.assertGreaterEqual(card.DONE_W,reimagined_wordsui.widest('Downloaded',26,False)+24)
        self.assertEqual(width('!String.IsEmpty(ListItem.Label2) + !String.IsEqual(ListItem.Property(ticks),1)'),{card.RW-232-440,card.RW-70-440})      # a season's row as before

    def test_seasons_listing(self):
        files=[{'season':0,'episode':3},{'season':1,'episode':8,'premiered':'2020-01-01'},{'season':3,'episode':10,'premiered':'2999-01-01'},{'season':2,'episode':10}]
        self.assertEqual(flow.seasons_from(files,datetime.date(2026,12,23)),[(1,8,True),(2,10,True),(3,10,False)])

    def test_a_poster_is_borrowed_from_the_page_only_when_the_page_is_this_show(self):
        class Fake:
            def __init__(self,labels):self.labels=labels
            def getInfoLabel(self,k):return self.labels.get(k,'')
        home=Fake({'ListItem.Title':'Avengers: Doomsday','ListItem.Art(poster)':'avengers.jpg'})
        self.assertEqual(flow._page_is(home,'1396','Breaking Bad'),False)
        show=Fake({'ListItem.TVShowTitle':'Breaking Bad','ListItem.Art(tvshow.poster)':'bb.jpg'})
        self.assertEqual(flow.poster_for(show,'1396','Breaking Bad'),'bb.jpg')
        byid=Fake({'ListItem.UniqueID(tmdb)':'1396','ListItem.Art(poster)':'bb2.jpg'})
        self.assertEqual(flow.poster_for(byid,'1396','Other'),'bb2.jpg')

    def test_season_rows_say_what_you_have(self):
        rows=win_pick.season_rows([(1,8,8,True),(2,10,3,True),(3,10,0,True),(4,0,0,False)])
        self.assertEqual([r['detail'] for r in rows],['All downloaded','Have 3 of 10','10 episodes','Not aired yet'])
        self.assertFalse(rows[3]['ok'])
        self.assertEqual(win_pick.first_open(rows),1)      # starts on the first season you do not fully have

    def test_episodes_select_all_skips_owned(self):
        rows=flow.episode_rows([(i,'%d. Ep %d'%(i,i)) for i in range(1,6)],[True,True,True,False,False])
        self.assertEqual(rows[0]['label'],'Ep 1');self.assertEqual(rows[0]['detail'],'Downloaded');self.assertEqual(win_pick.first_open(rows),3)
        self.assertFalse(win_pick.select_all_state(rows,set()))
        self.assertTrue(win_pick.select_all_state(rows,{3,4}))
        self.assertFalse(win_pick.select_all_state(rows,{3}))
        self.assertEqual(win_pick.primary_text(0),'Download');self.assertEqual(win_pick.primary_text(2),'Download 2')

    def test_version_rows_follow_the_board(self):
        src={n:(['4k','1080p','720p'] if n<=4 else ['1080p','720p'] if n<=8 else ['1080p']) for n in range(1,11)}
        rows=ss.window_rows([('4k',4),('1080p',10),('720p',8)],src,list(range(1,11)))
        self.assertEqual([(r['label'],r['lead'],r['kind']) for r in rows],[('4K','4 OF 10','warn'),('1080p','ALL 10','ok'),('720p','8 OF 10','warn'),('SD','','dim')])
        self.assertEqual(rows[0]['detail'],'Episodes 1\u20134 now \u00b7 6 wait');self.assertFalse(rows[3]['ok'])

    def test_the_flow_is_wired_and_never_falls_to_kodis_list_on_windows(self):
        dl=(shared_files.BOOT/'download.py').read_text(encoding='utf-8')
        for word in ('pick_season','pick_episodes'):self.assertIn(word,dl)
        for word in ('The seasons could not be loaded','The episodes could not be loaded','This could not be shown'):self.assertIn(word,dl)      # the notice card, never the stock input or list, on Windows
        text=(LIB/'season_sources.py').read_text(encoding='utf-8')
        self.assertIn('if windows():',text);self.assertIn('pick_versions',text);self.assertIn('win_dialogs.paused',text)

    def test_nine_season_rows_seven_episode_rows_and_the_loading_message(self):
        xml=card.window()
        self.assertEqual(xml.count('<height>%d</height>'%(9*card.ROW_H)),1)
        self.assertEqual(xml.count('<height>%d</height>'%(7*card.ROW_H)),1)
        self.assertIn('Pick.message',xml)
        self.assertTrue(204+9*card.ROW_H<=card.BUTTON_Y and 284+7*card.ROW_H<=card.BUTTON_Y)
        self.assertTrue(card.BUTTON_Y+card.BUTTON_H<=card.CARD_H)

    def test_no_rounded_picture_is_taller_than_its_place(self):
        """The highlighted episode had a line across it (a real Kodi, 2026-12-31): ends of 28 and 28 in a row 48 high lay over each other."""
        import xml.etree.ElementTree as ET
        seen=0
        for control in ET.fromstring(card.window()).iter('control'):
            for texture in control:
                if texture.tag.startswith('texture') and (texture.get('border') or '').isdigit():
                    seen+=1;self.assertLessEqual(2*int(texture.get('border')),min(int(control.findtext('height')),int(control.findtext('width'))),ET.tostring(control)[:200])
        self.assertGreater(seen,8)

    def test_the_loading_callers_hand_the_work_to_the_card_and_map_the_answer(self):
        import os
        real,real_season=os.name,win_pick.season_loading
        class X(object):
            def log(self,*a):pass
            def executeJSONRPC(self,q):
                return '{"result":{"files":[{"season":1,"episode":8,"premiered":"2001-01-01"},{"season":2,"episode":9,"premiered":"2002-01-01"}]}}'
        try:
            os.name='nt'
            seen={}
            def fake(title,loader,poster=''):
                seen['rows']=loader();return 1,seen['rows']
            win_pick.season_loading=fake
            self.assertEqual(flow.pick_season(X(),'t','1','',lambda n,t:0),'2')
            self.assertEqual(len(seen['rows']),2)
            win_pick.season_loading=lambda title,loader,poster='':(-1,[])
            self.assertEqual(flow.pick_season(X(),'t','1','',lambda n,t:0),flow.CANCEL)
        finally:
            os.name=real;win_pick.season_loading=real_season

    def test_sign_out_sheet_names_the_pc_on_windows_and_the_phone_elsewhere(self):
        import os
        import debrid_signin_ui as ui
        real=os.name
        try:
            os.name='nt'
            spec=ui.signed_in_spec()
            self.assertEqual((spec['chip'],spec['rows'][0]['detail']),('Signed in on this PC','Removes the key from this PC.'))
            os.name='posix'
            spec=ui.signed_in_spec()
            self.assertEqual((spec['chip'],spec['rows'][0]['detail']),('Signed in on this phone','Removes the key from this phone.'))
        finally:os.name=real

    def test_phone_is_untouched(self):
        import os
        real=os.name
        try:
            os.name='posix'
            class X(object):
                def log(self,*a):pass
            self.assertIsNone(flow.pick_season(X(),'t','1','',lambda n,t:0))
            self.assertIsNone(flow.pick_episodes(X(),'t','1',[],[],''))
            self.assertIsNone(flow.pick_versions(X(),'t','1',[],''))
        finally:os.name=real


if __name__=='__main__':unittest.main()

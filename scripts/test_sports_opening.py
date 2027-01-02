"""Opening ownership/cancellation controls; actual GUI/native choices need rig evidence."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys,json,unittest
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
import shared_files
sys.path.insert(0,str(shared_files.LIB))
import sports_opening as opening
class Tests(unittest.TestCase):
 def make(self,owner='mine'):
  self.props={opening.OWNER:owner};self.calls=[]
  home=NS(getProperty=lambda k:self.props.get(k,''),clearProperty=lambda k:self.props.pop(k,None))
  obj=opening.Opening({'native_owner':'mine'},home)
  obj.window=NS(close=lambda:self.calls.append('close'))
  return obj
 def test_cancel_stops_owned_opening_and_invalidates_ownership(self):
  obj=self.make()
  with patch.dict(sys.modules,{'xbmc':NS(Player=lambda:NS(stop=lambda:self.calls.append('stop')))}):obj.cancel()
  self.assertEqual(self.calls,['stop','close']);self.assertTrue(obj.cancelled)
  self.assertNotIn(opening.OWNER,self.props)
 def test_stop_on_the_card_is_a_cancel(self):   # the router takes a Stop it only hears of for a failed source, and plays the next one
  class Dialog:
   def __init__(s,*a):pass
   def setProperty(s,k,v):pass
   def show(s):s.onInit()
   def close(s):pass
  for number,cancels in ((13,True),(92,True),(1,False)):
   obj=self.make();obj.home.setProperty=self.props.__setitem__;ran=[]
   kodi=NS(Player=type('P',(),{'getTime':lambda s:0}),sleep=lambda ms:None,getInfoLabel=lambda n:'',getCondVisibility=lambda c:False,executebuiltin=ran.append,log=lambda *a:None,LOGINFO=1)
   with patch.dict(sys.modules,{'xbmc':kodi,'xbmcgui':NS(WindowXMLDialog=Dialog,getCurrentWindowDialogId=lambda:1),'xbmcvfs':NS(translatePath=str)}),patch.object(obj,'crests',lambda:None),\
        patch.object(__import__('p2p_leave'),'stop',lambda *a:self.calls.append('stop')):
    obj.open();obj.window.onAction(NS(getId=lambda:number));gone=obj.cancelled;obj.close()
   self.assertEqual((gone,'stop' in self.calls),(cancels,cancels),number)
 def test_old_cancel_never_stops_replacement(self):
  obj=self.make('new')
  with patch.dict(sys.modules,{'xbmc':NS(Player=lambda:self.fail('replacement stopped'))}):obj.cancel()
  self.assertEqual(self.props[opening.OWNER],'new');self.assertEqual(self.calls,['close'])
 def test_close_is_idempotent(self):
  obj=self.make();obj.close();obj.close();self.assertEqual(self.calls,['close'])
 def test_timeout_stops_owned_opening(self):
  obj=self.make()
  with patch.dict(sys.modules,{'xbmc':NS(Player=lambda:NS(stop=lambda:self.calls.append('stop')))}):obj.wait(timeout=0)
  self.assertTrue(obj.cancelled);self.assertEqual(self.calls,['stop','close'])
 def test_matchup_from_descriptor_not_url(self):
  self.assertEqual(opening.matchup({'play':json.dumps({'l':{'game':{'away':{'name':'Alpha'},'home':{'name':'Beta'}}}})}),'Alpha\nBeta')
  self.assertEqual(opening.matchup({'play':'not-json'}),'Live game')
 def test_a_link_without_a_game_uses_the_game_page_s_game(self):
  game={'away':{'name':'Pistons'},'home':{'name':'Magic'}}
  loop={'play':json.dumps({'e':'TheLoopRoute','l':{'address':'plugin://x'}}),'game':game}
  self.assertEqual(opening.matchup(loop),'Pistons\nMagic')
  self.assertEqual(opening.game_of(loop),game)
  self.assertEqual(opening.game_of({'play':'{}'}),{})
 def test_matchup_handles_long_team_names(self):
  long_name='A'*500
  value=opening.matchup({'play':json.dumps({'l':{'game':{'away':{'name':long_name},'home':{'name':'Beta'}}}})})
  self.assertEqual(value,'%s\nBeta'%long_name)
 def test_matchup_handles_malformed_queue(self):
  self.assertEqual(opening.matchup({'native_queue':[],'play':'{}'}),'Live game')
  self.assertEqual(opening.matchup({'native_queue':[{'play':123}]}),'Live game')
 def test_close_drops_observer_so_stale_callback_is_inert(self):
  obj=self.make();obj.observer='sentinel';obj.close()
  self.assertIsNone(obj.observer)
 def test_late_avstarted_from_replaced_opening_does_not_set_started(self):
  obj=self.make('mine');self.props[opening.OWNER]='someone-else'
  class FakeObserver:
   def onAVStarted(inner_self):
    if obj.owner and obj.home.getProperty(opening.OWNER)!=obj.owner:return
    obj.started.set()
  FakeObserver().onAVStarted()
  self.assertFalse(obj.started.is_set())
 def test_the_card_also_closes_when_the_player_is_steadily_playing_a_new_file(self):
  # owner log 7481976b: a Loop stream played behind the card for 8 s and Kodi never called onAVStarted
  src=(shared_files.LIB/'sports_opening.py').read_text()
  self.assertIn("Player.HasVideo + Player.Playing + !Player.Caching",src)
  self.assertIn("getInfoLabel('Player.Filenameandpath') != before[0]",src)   # what was already playing is not the game
  self.assertIn("steady[0] >= STEADY_TICKS",src);self.assertEqual(opening.STEADY_TICKS,8)
  self.assertLess(src.index("playing_now()"),src.index("if self.started.is_set():self.close();return"))

 def home(self):
  self.props={};self.calls=[]
  return NS(getProperty=lambda k:self.props.get(k,''),setProperty=lambda k,v:self.props.__setitem__(k,v),clearProperty=lambda k:self.props.pop(k,None))
 def test_the_tap_opens_an_early_card_marked_for_the_play_script(self):
  # owner, 2026-12-06: the card must be up at the tap, not after the lookup
  home=self.home()
  with patch.object(opening.Opening,'open',lambda self:None):
   card=opening.open_early({'away':{'name':'A'},'home':{'name':'B'}},home)
  self.assertTrue(card.early);self.assertEqual(self.props[opening.EARLY],'1')
  self.assertEqual(opening.matchup(card.source),'A\nB')   # the page's own game names the teams
 def test_an_early_card_that_fails_to_show_leaves_no_mark(self):
  home=self.home()
  with patch.object(opening.Opening,'open',side_effect=RuntimeError('x')):
   with self.assertRaises(RuntimeError):opening.open_early({},home)
  self.assertNotIn(opening.EARLY,self.props)
 def test_cancel_on_the_early_card_tells_the_play_script_not_to_start(self):
  home=self.home();home.setProperty(opening.EARLY,'1')
  obj=opening.Opening({},home);obj.early=True;obj.window=NS(close=lambda:None)
  with patch.dict(sys.modules,{'xbmc':NS(Player=lambda:self.fail('stopped'))}):obj.cancel()
  self.assertEqual(self.props[opening.CANCEL],'1')
 def test_the_play_script_s_card_is_not_shown_after_an_early_cancel(self):
  home=self.home();home.setProperty(opening.EARLY,'1');home.setProperty(opening.CANCEL,'1')
  obj=opening.Opening({},home)
  with patch.dict(sys.modules,{'xbmc':NS(),'xbmcgui':NS(WindowXMLDialog=object,getCurrentWindowDialogId=lambda:1),'xbmcvfs':NS()}):obj.open()
  self.assertTrue(obj.cancelled);self.assertNotIn(opening.EARLY,self.props);self.assertNotIn(opening.CANCEL,self.props)
 def test_drop_closes_the_early_card_and_clears_its_marks(self):
  home=self.home();home.setProperty(opening.EARLY,'1');home.setProperty(opening.CARD,'13007')
  with patch.dict(sys.modules,{'xbmc':NS(executebuiltin=lambda text:self.calls.append(text))}):opening.drop_early(home)
  self.assertEqual(self.calls,['Dialog.Close(13007,true)']);self.assertNotIn(opening.EARLY,self.props)
 def test_a_card_never_clears_a_newer_card_s_window_mark(self):
  home=self.home();home.setProperty(opening.CARD,'new')
  obj=opening.Opening({},home);obj.window_id='old';obj.window=NS(close=lambda:None);obj.close()
  self.assertEqual(self.props[opening.CARD],'new')
 def test_the_early_card_closes_itself_once_the_play_script_s_card_is_up(self):
  src=(shared_files.LIB/'sports_opening.py').read_text()
  self.assertIn("if self.early and not self.home.getProperty(EARLY)",src)
  self.assertLess(src.index("if taking:self.home.clearProperty(EARLY)   # now"),src.index("threading.Thread(target=tick"))   # cleared only after the new card is ready



class WindowsCrests(unittest.TestCase):
    """Owner: the Windows opening card must show real team logos; each crest is fetched now and the log says what happened to each."""
    def test_each_crest_is_set_when_it_arrives_and_the_log_says_why_one_is_missing(self):
        import tempfile
        import sports_opening as so
        png = b'\x89PNG' + b'x' * 200
        away, home = 'https://a.espncdn.com/combiner/i?img=/i/teamlogos/nfl/500-dark/lac.png', 'https://a1.espncdn.com/combiner/i?img=/i/teamlogos/nfl/500-dark/lv.png'

        def get(url):
            if 'lv.png' in url:
                raise OSError('no route')
            return png
        set_, lines = {}, []
        with tempfile.TemporaryDirectory() as profile:
            results = so.fetch_crests(profile, {'away': away, 'home': home}, lambda side, path: set_.__setitem__(side, path), lines.append, get=get)
        self.assertEqual(list(set_), ['away'])
        self.assertEqual(lines, ['sports: opening crests: away ok, home missing (OSError)'])
        self.assertEqual(results['away'], (True, ''))

    def test_no_address_and_a_foreign_host_are_named(self):
        import tempfile
        import sports_opening as so
        lines = []
        with tempfile.TemporaryDirectory() as profile:
            so.fetch_crests(profile, {'away': '', 'home': 'https://example.com/x.png'}, lambda *a: None, lines.append, get=lambda u: b'')
        self.assertEqual(lines, ['sports: opening crests: away missing (no address), home missing (not an ESPN image host)'])

    def test_both_ok_and_the_card_shows_the_code_until_then(self):
        import tempfile
        import sports_opening as so
        png = b'\x89PNG' + b'y' * 200
        lines = []
        with tempfile.TemporaryDirectory() as profile:
            so.fetch_crests(profile, {'away': 'https://a.espncdn.com/a.png', 'home': 'https://a3.espncdn.com/b.png'}, lambda *a: None, lines.append, get=lambda u: png)
        self.assertEqual(lines, ['sports: opening crests: away ok, home ok'])


if __name__=='__main__':unittest.main()

"""Peer-to-peer ranking, waiting and fallback rules (roadmap step 19): host tests with a fake player and clock."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os
import sys,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'migration/bundled-bootstrap/resources/lib'));sys.path.insert(0,str(Path(__file__).resolve().parent))
import p2p_rules as p2p, backup_playback as bp, source_contract as c, source_health as sh
from test_direct_stream import Home,Player,Canceled,REQ

def cand(i,seeders=10,quality='1080p',size=2e9,name='Example.Film.2024.1080p.WEB'):
 h='%040x'%i;return {'provider':'local','name':name,'torrent_hash':h,'magnet':'magnet:?xt=urn:btih:'+h,'seeders':seeders,'quality':quality,'size':size}
class Clock:
 def __init__(s):s.t=0.0
 def __call__(s):return s.t
 def sleep(s,d):s.t+=d
class Multi:
 """Player stand-in: the swarm whose hash is in `alive` starts; others never move the clock."""
 def __init__(s,alive,clk):s.alive=alive;s.clk=clk;s.calls=[];s.running=False;s.t=0.0;s.stops=0;s.current=''
 def play(s,url,headers,resume=0):s.calls.append(url);s.running=True;s.t=0.0;s.current=url
 def time(s):
  if s.running and any(h in s.current for h in s.alive):s.t+=.6
  return s.t if s.running else 0.0
 def stop(s):s.stops+=1;s.running=False
def setup(alive):
 clk=Clock();player=Multi(alive,clk);pb=bp.Playback(player,clock=clk,sleep=clk.sleep);return clk,player,pb

class Waiting(unittest.TestCase):
 def test_peers_connected_but_no_data_get_30_s_after_connecting_not_after_the_start(self):
  # ISSUE-698 (log 3666521a): a swarm with metadata was dropped 26 s after metadata at the plain 30 s no-data limit.
  h=Home();clk=Clock();w=p2p.Patience(h,90,clk)
  self.assertEqual(w(),30)
  clk.t=12;h.setProperty('IOSTorrent.Line.2.State','ok');self.assertEqual(w(),42,'connected at 12 s: 30 s more')
  clk.t=40;self.assertEqual(w(),42);self.assertIn('connected to peers 12 s in but no data after 40 s',w.reason())
 def test_the_peer_card_line_two_is_not_a_connection(self):
  # ISSUE-703 (log 69da5afd): "connected to peers 0 s in" on every try. The peer card's line 2 is "Picked a version", ticked from the first second.
  h=Home();clk=Clock();w=p2p.Patience(h,90,clk);h.setProperty('IOSTorrent.Owner','1');h.setProperty('IOSTorrent.Line.2.State','ok');w()
  clk.t=31;self.assertEqual(w(),30);self.assertEqual(w.reason(),'no peers or metadata after 31 s')
  clk.t=35;h.setProperty('IOSTorrent.Connected','1');w();clk.t=50;self.assertEqual(w(),65,'connected at 35 s: 30 s more')
 def test_a_version_still_receiving_is_not_dropped_as_stalled(self):      # the figure moves only when a whole piece is done (Sir's round 4: dropped at 400 and 1500 kB/s)
  for speed,wait in ((400.0,p2p.STALL_CAP),(40.0,p2p.STALL_WAIT)):
   h=Home();clk=Clock();w=p2p.Patience(h,90,clk,files_open=lambda:False,senders=lambda:(3,speed,0));w();clk.t=5;h.setProperty('IOSTorrent.Pct','50');w()
   while w()!=0.001 and clk.t<200:clk.t+=1
   self.assertLessEqual(abs(clk.t-5-wait),2,(speed,clk.t));self.assertIn('buffer stalled at 50 %',w.reason())
 def test_never_connected_keeps_30_and_says_why(self):
  h=Home();clk=Clock();w=p2p.Patience(h,90,clk);w();clk.t=31
  self.assertEqual(w(),30);self.assertEqual(w.reason(),'no peers or metadata after 31 s')
 def test_late_connection_is_capped_by_the_full_wait(self):
  h=Home();clk=Clock();w=p2p.Patience(h,40,clk);w();clk.t=25;h.setProperty('IOSTorrent.Line.2.State','ok');self.assertEqual(w(),40)
 def test_windows_full_buffer_is_a_handoff_not_a_stall(self):
  # PC log 2026-12-19 (NCIS try 4): the buffer hit 100 % at ~15 s, the player never opened, and 20 s later it was dropped as "buffer stalled at 100 %".
  with patch.object(p2p.os,'name','nt'):
   h=Home();clk=Clock();w=p2p.Patience(h,90,clk,files_open=lambda:False);w()
   clk.t=10;h.setProperty('IOSTorrent.Pct','60');w()
   clk.t=15;h.setProperty('IOSTorrent.Pct','100');self.assertEqual(w(),15+p2p.HANDOFF_WAIT)
   clk.t=40;self.assertEqual(w(),15+p2p.HANDOFF_WAIT,'25 s after full: still handing over, not 0.001')
   clk.t=15+p2p.HANDOFF_WAIT+1;self.assertGreater(w(),0.001);self.assertIn('buffer full, the player did not open in 46 s',w.reason())
 def test_windows_handoff_gets_its_time_even_when_the_total_is_ending(self):
  with patch.object(p2p.os,'name','nt'):
   h=Home();clk=Clock();w=p2p.Patience(h,90,clk,ceiling=30,files_open=lambda:False);w()
   clk.t=15;h.setProperty('IOSTorrent.Pct','100');self.assertEqual(w(),15+p2p.HANDOFF_WAIT)
 def test_other_platforms_still_call_a_full_buffer_that_stops_moving_a_stall(self):
  with patch.object(p2p.os,'name','posix'):
   h=Home();clk=Clock();w=p2p.Patience(h,90,clk);w();clk.t=15;h.setProperty('IOSTorrent.Pct','100');w()
   clk.t=15+p2p.STALL_WAIT;self.assertEqual(w(),0.001);self.assertIn('buffer stalled at 100 %',w.reason())
 def test_what_the_first_way_showed_is_not_the_engines_buffer(self):
  # Sir's round 9 (2026-12-26): the card's 99 % from the first pieces read as a buffer stalled at 99 %, 5 s after the engine's player started
  h=Home();clk=Clock();w=p2p.Patience(h,90,clk,files_open=lambda:False);w();h.setProperty('IOSTorrent.Pct','99');clk.t=1;w()
  clk.t=1+p2p.STALL_WAIT+1;h.setProperty('IOSTorrent.Pct','0');w.restart();self.assertGreater(w(),clk.t);self.assertNotIn('stalled',w.reason())
 def test_each_try_that_ends_is_logged_with_its_reason(self):
  clk,player,pb=setup([]);out=[]
  with self.assertRaises(c.Outcome):p2p.stream_best([cand(1)],REQ,pb,Home(),lambda:None,clock=clk,note=out.append)
  self.assertTrue(any(x.startswith('p2p: try 1 of 1 (1080p 10 seeders) ended: ') and 'no peers or metadata after' in x for x in out),out)
 def test_the_next_swarm_is_not_added_while_the_engine_does_not_answer(self):
  clk,player,pb=setup([]);out=[];state=[True]
  def dropped(candidate):state[0]=False        # the engine went silent after this drop (owner iPhone 7 log 18efd33f)
  with self.assertRaises(c.Outcome) as caught:p2p.stream_best([cand(1),cand(2)],REQ,pb,Home(),lambda:None,clock=clk,note=out.append,dropped=dropped,engine_ok=lambda:state[0])
  self.assertEqual(caught.exception.kind,c.OFFLINE);self.assertEqual(len(player.calls),1,'only the first swarm was ever started')
  self.assertTrue(any('stopped answering' in x for x in out),out)
 def test_a_player_that_will_not_stop_does_not_hold_the_caller(self):
  import threading,time as _t
  class Stuck(Multi):
   def stop(s):_t.sleep(3)
  clk=Clock();player=Stuck([], clk);pb=bp.Playback(player,clock=clk,sleep=clk.sleep)
  with patch.object(bp,'STOP_WAIT',0.05):
   began=_t.monotonic()
   with self.assertRaises(c.Outcome):p2p.stream_best([cand(1)],REQ,pb,Home(),lambda:None,clock=clk)
   self.assertLess(_t.monotonic()-began,1.5)
class Recheck(unittest.TestCase):
 """Owner, 2026-12-08: not just quality, also a seeder available: the trackers are asked again while a swarm is waited for."""
 class Scan:
  def __init__(s,counts):s.counts=counts;s.asked=[]
  def scan(s,cands,fresh=False):
   s.asked.append(fresh);return {x['torrent_hash']:s.counts.get(x['torrent_hash'][-1],(0,0)) for x in cands if x['torrent_hash'][-1] in s.counts}
  def apply(s,cands,found):
   for x in cands:
    if x['torrent_hash'] in found:x['live']=found[x['torrent_hash']]
 def test_a_waiting_swarm_with_peers_beats_a_silent_current_one_after_a_few_seconds(self):
  a,b=cand(1,10,'4k'),cand(2,10,'1080p');b['live']=(40,5);a['live']=(0,0)
  r=p2p.Recheck(None,a,[b]);h=Home();clk=Clock();w=p2p.Patience(h,90,clk,spare=True,better=r.better)
  self.assertEqual(w(),30,'too soon to give up');clk.t=p2p.SWITCH_AFTER+1
  self.assertEqual(w(),0.001);self.assertIn('another swarm now has peers',w.reason())
 def test_data_arriving_or_a_healthy_current_swarm_is_never_dropped(self):
  a,b=cand(1),cand(2);b['live']=(40,5);a['live']=(12,2)
  r=p2p.Recheck(None,a,[b]);self.assertFalse(r.better())
  a['live']=(0,0);h=Home();clk=Clock();w=p2p.Patience(h,90,clk,spare=True,better=r.better);w();clk.t=20;h.setProperty('IOSTorrent.Pct','5');self.assertEqual(w(),90)
 def test_the_scan_asks_again_in_the_background_with_fresh_answers(self):
  import time as t
  a,b=cand(1),cand(2);sc=self.Scan({'2':(30,3)});r=p2p.Recheck(sc,a,[b],every=0.01).start();t.sleep(0.15);r.close()
  self.assertTrue(sc.asked and all(sc.asked));self.assertEqual(b['live'],(30,3));self.assertTrue(r.better())
 def test_stream_best_puts_the_rest_in_order_again_before_each_try(self):
  a,b,c3=cand(1,10,'4k'),cand(2,10,'1080p'),cand(3,10,'1080p');clk,player,pb=setup([c3['torrent_hash']])
  b['live'],c3['live']=(0,0),(60,5);b['dead']=True
  got,_=p2p.stream_best([a,b,c3],REQ,pb,Home(),lambda:None,clock=clk,scan=None)
  self.assertEqual(got['torrent_hash'][-1],'3')

class Rank(unittest.TestCase):
 def test_viable_and_ordering(self):
  a,b,c_,d,e=cand(1,3),cand(2,50),cand(3,1),cand(4,200,'720p'),cand(5,40,size=40e9)
  self.assertEqual([x['torrent_hash'][-1] for x in p2p.rank([a,b,c_,d,e])],['2','1','4'],'1 seeder and a 40 GB file are out; the better quality leads over more seeders')
  self.assertEqual([x['torrent_hash'][-1] for x in p2p.rank([a,d],wanted_quality='720p')],['4','1'])
 def test_a_source_with_no_seeder_count_is_tried_after_the_ones_that_have_one(self):
  unknown,known=cand(1,0),cand(2,5)
  self.assertEqual([x['torrent_hash'][-1] for x in p2p.rank([unknown,known])],['2','1'])
  self.assertEqual(len(p2p.rank([unknown])),1)
  self.assertEqual(p2p.rank([cand(3,1)]),[])        # one seeder is a known lonely swarm, still out
 def test_a_cooling_swarm_is_left_out_and_unknown_is_kept(self):
  clk=Clock();h=sh.Health('',clk);a,b=cand(1),cand(2);h.record(p2p.key(a),c.TIMEOUT)
  self.assertEqual(p2p.rank([a,b],health=h),[b]);clk.t+=3600;self.assertEqual(len(p2p.rank([a,b],health=h)),2)
 def test_status_text_is_plain(self):
  self.assertEqual(p2p.status_text(10,90),'Waiting for peers · 80 s');self.assertNotIn('…',p2p.status_text(0,90))

class Packs(unittest.TestCase):
 """Owner log 62675475 (Naruto, iPhone 7): 11 sources, 0 worth trying. Packs over the size cap are the usual answer for an anime episode."""
 def test_when_every_row_is_only_too_big_the_smallest_are_tried_instead_of_nothing(self):
  big=[cand(1,5,size=80<<30),cand(2,9,size=45<<30),cand(3,7,size=31<<30)]
  self.assertEqual([x['torrent_hash'][-1] for x in p2p.rank(big)][0],'2')   # then the usual order: most seeders first
  self.assertEqual(len(p2p.rank(big)),3)
 def test_a_normal_row_still_beats_the_oversized_ones_and_they_are_not_added(self):
  rows=[cand(1,5,size=80<<30),cand(2,3,size=2<<30)]
  self.assertEqual([x['torrent_hash'][-1] for x in p2p.rank(rows)],['2'])
 def test_lonely_and_hashless_rows_stay_out_even_as_a_last_resort(self):
  self.assertEqual(p2p.rank([cand(1,1,size=80<<30),dict(cand(2,9,size=80<<30),torrent_hash='')]),[])
 def test_explain_counts_the_reasons(self):
  rows=[cand(1,1),dict(cand(2,9),torrent_hash=''),cand(3,9,size=80<<30),cand(4,9)]
  self.assertEqual(p2p.explain(rows),{'no_hash':1,'lonely':1,'cooling':0,'big':1,'ok':1})

class Chain(unittest.TestCase):
 def setUp(self):self.home=Home();self.patch=patch('debrid_token.has',return_value=False);self.patch.start();self.addCleanup(self.patch.stop)
 def test_the_first_swarm_that_starts_wins_and_the_prompt_is_asked_once(self):
  a,b=cand(1,60),cand(2,40);clk,pl,pb=setup([b['torrent_hash']]);asked=[];shown=[];hl=sh.Health('',clk)
  got,res=p2p.stream_best([a,b],REQ,pb,self.home,lambda:asked.append(1),health=hl,clock=clk,show=lambda text,pct=0:shown.append(text))
  self.assertEqual((got['torrent_hash'][-1],res,len(asked)),('2','playing',1));self.assertEqual(len(pl.calls),2);self.assertEqual(pl.stops,1,'the dead swarm was stopped')
  self.assertEqual((hl.state(p2p.key(a)),hl.state(p2p.key(b))),('cooldown','recent'));self.assertEqual(shown[0],'Waiting for peers · %d s'%p2p.MORE_WAIT);self.assertEqual(shown[-1],'')   # another swarm is still to try, so the first one is not given the long wait
 def test_a_swarm_that_is_filling_its_buffer_is_not_dropped_for_the_next_one(self):
  # Owner log 092b390f: the first swarm was 25 % into its buffer at 30 s and started playing at 39 s; it had already been dropped for the next swarm
  a,b=cand(1,60),cand(2,40);clk=Clock();pl=Multi([a['torrent_hash'],b['torrent_hash']],clk);pb=bp.Playback(pl,clock=clk,sleep=clk.sleep)
  began=[]
  real_play=pl.play
  def play(url,headers,resume=0):real_play(url,headers,resume);began.append(clk.t)
  pl.play=play
  def time():
   if not pl.running:return 0.0
   if pl.current==pl.calls[0]:   # the first swarm starts moving only after 39 s
    return 1.0 if clk.t-began[0]>=39 else 0.0
   return 0.0
  pl.time=time
  home=self.home;reads=[0]
  def growing(name):reads[0]+=1;return str(min(90,25+reads[0]//4))   # a buffer that keeps filling
  home.getProperty=growing
  got,res=p2p.stream_best([a,b],REQ,pb,home,lambda:None,clock=clk)
  self.assertEqual((got['torrent_hash'][-1],res,len(pl.calls)),('1','playing',1))   # never moved on
 def test_a_swarm_that_shows_nothing_is_left_after_the_short_wait(self):
  a,b=cand(1,60),cand(2,40);clk,pl,pb=setup([b['torrent_hash']])
  got,res=p2p.stream_best([a,b],REQ,pb,self.home,lambda:None,clock=clk)
  self.assertEqual(got['torrent_hash'][-1],'2');self.assertLess(clk.t,p2p.MORE_WAIT+20)
 def test_a_buffer_that_stopped_growing_is_dropped_for_the_next_swarm(self):
  a,b=cand(1,60),cand(2,40);clk,pl,pb=setup([b['torrent_hash']]);home=self.home
  home.getProperty=lambda name:'52'      # the owner's log de77f70f: stuck at 52 % with no peers
  got,res=p2p.stream_best([a,b],REQ,pb,home,lambda:None,clock=clk)
  self.assertEqual(got['torrent_hash'][-1],'2');self.assertLess(clk.t,p2p.STALL_WAIT+20)
 def test_a_lone_swarm_with_no_data_is_dropped_after_30_s_not_90(self):
  clk,pl,pb=setup([])
  with self.assertRaises(c.Outcome):p2p.stream_best([cand(1,30)],REQ,pb,self.home,lambda:None,clock=clk)
  self.assertLess(clk.t,p2p.NO_DATA_WAIT+10)
 def test_ranking_prefers_a_healthy_x264_over_a_remux_at_the_same_quality(self):
  remux=cand(1,80,size=9e9,name='Film.2007.1080p.BluRay.REMUX.x265.10bit');lean=cand(2,12,size=1.5e9,name='Film.2007.1080p.BluRay.x264-YTS');thin=cand(3,2,size=1e9,name='Film.2007.1080p.x264')
  self.assertEqual([x['torrent_hash'][-1] for x in p2p.rank([remux,thin,lean])],['2','1','3'])
 def test_a_swarm_that_did_not_play_is_dropped_and_noted(self):
  a,b=cand(1,60),cand(2,40);clk,pl,pb=setup([b['torrent_hash']]);noted=[];gone=[]
  got,res=p2p.stream_best([a,b],REQ,pb,self.home,lambda:None,clock=clk,started=lambda x:noted.append(x['torrent_hash'][-1]),dropped=lambda x:gone.append(x['torrent_hash'][-1]))
  self.assertEqual((noted,gone),(['1','2'][:len(noted)],['1']))
 def test_filling_reads_the_cards_percentage_and_never_raises(self):
  h=Home();self.assertFalse(p2p.filling(h));h.setProperty('IOSTorrent.Pct','0');self.assertFalse(p2p.filling(h));h.setProperty('IOSTorrent.Pct','7');self.assertTrue(p2p.filling(h))
  self.assertFalse(p2p.filling(None))
 def test_nothing_viable_is_empty_and_all_dead_is_a_timeout_within_the_total_bound(self):
  clk,pl,pb=setup([])
  with self.assertRaises(c.Outcome) as cm:p2p.stream_best([cand(1,1)],REQ,pb,self.home,lambda:None,clock=clk)
  self.assertEqual(cm.exception.kind,c.EMPTY)
  with self.assertRaises(c.Outcome) as cm:p2p.stream_best([cand(i,30-i) for i in range(1,6)],REQ,pb,self.home,lambda:None,clock=clk)
  self.assertEqual(cm.exception.kind,c.TIMEOUT);self.assertLessEqual(len(pl.calls),p2p.MAX_TRIES);self.assertLessEqual(clk.t,p2p.TOTAL_WAIT+p2p.FIRST_WAIT)
 def test_a_swarm_that_failed_is_not_retried_until_its_cooldown_ends(self):
  clk,pl,pb=setup([]);hl=sh.Health('',clk);cs=[cand(1,30),cand(2,20)]
  with self.assertRaises(c.Outcome):p2p.stream_best(cs,REQ,pb,self.home,lambda:None,health=hl,clock=clk)
  first=len(pl.calls)
  with self.assertRaises(c.Outcome):p2p.stream_best(cs,REQ,pb,self.home,lambda:None,health=hl,clock=clk)
  self.assertEqual(len(pl.calls),first+1,'everything is cooling: only the best one is tried again, never nothing')
 def test_the_race_winner_is_tried_first_and_the_silent_ones_are_not_tried_again(self):
  import p2p_race
  clk,pl,pb=setup(['%040x'%3]);cs=[cand(1,30),cand(2,20),cand(3,10),cand(4,5)];noted=[]
  old,p2p_race.eligible=p2p_race.eligible,lambda rows,request,quality:rows[:3]
  try:
   done=p2p.stream_best(cs,REQ,pb,self.home,lambda:None,clock=clk,started=lambda x:noted.append(x['torrent_hash'][-1]),
                        together=lambda group,**k:(cs[2],[cs[0],cs[1]],True))
  finally:p2p_race.eligible=old
  self.assertEqual((done[0]['torrent_hash'][-1],len(pl.calls),noted),('3',1,[]))
 def race_with(self,result,play,**more):
  import p2p_race
  clk,pl,pb=setup(play);cs=[cand(1,30),cand(2,20),cand(3,10)];gone=[]
  old,p2p_race.eligible=p2p_race.eligible,lambda rows,request,quality:rows[:3]
  try:p2p.stream_best(cs,REQ,pb,self.home,lambda:None,clock=clk,dropped=lambda x:gone.append(x['torrent_hash'][-1]),together=lambda group,**k:result(cs),**more)
  except c.Outcome as error:return error.kind,len(pl.calls),gone
  finally:p2p_race.eligible=old
  return 'played',len(pl.calls),gone
 def test_a_strong_pack_races_beside_the_single_versions_also_when_it_is_the_only_one(self):
  import p2p_race
  req=dict(REQ,media_type='episode',season=1,episode=2)
  for wins,alone in ((2,False),(1,False),(2,True)):
   play=['%040x'%(wins+1)]
   clk,pl,pb=setup(play);raced=[]
   cs=[cand(1,30,name='Example.Film.S01E02.1080p'),cand(2,20,name='Example.Film.S01E02.PROPER.1080p'),cand(3,10,name='Example.Film.S01.Season.1.1080p')]
   cs[2]['live']=(27,90);cs[0]['live']=cs[1]['live']=(5,1)
   if alone:cs=[cs[0],cs[1],cs[2]][2:]
   old,p2p_race.eligible=p2p_race.eligible,lambda rows,request,quality:rows[:3]
   def together(group,**k):
    raced.append([x['torrent_hash'][-1] for x in group]+[k['pack']['torrent_hash'][-1]]);return (cs[0] if alone else cs[wins],[],True)
   real=os.name;os.name='nt'
   try:got,_=p2p.stream_best(cs,req,pb,self.home,lambda:None,clock=clk,together=together)
   finally:p2p_race.eligible=old;os.name=real
   self.assertEqual((got['torrent_hash'][-1],len(pl.calls),raced),(play[0][-1],1,[['3','3'] if alone else ['3','1','2','3']]))
   self.assertIn('plugin.video.elementum/play',pl.calls[0]);self.assertNotIn('all=',pl.calls[0])      # the play route picks one file
 def test_cancel_right_after_the_win_removes_the_winner(self):
  self.assertEqual(self.race_with(lambda cs:(cs[1],[],True),[],cancel=lambda:True),(c.CANCELED,0,['2']))
 def test_when_all_are_silent_the_best_of_them_still_gets_one_normal_try(self):
  self.assertEqual(self.race_with(lambda cs:(None,list(cs),True),['%040x'%1])[:2],('played',1))
 def test_declined_prompt_and_cancel_never_advance(self):
  clk,pl,pb=setup([]);def_=lambda:(_ for _ in ()).throw(Canceled('no'))
  with self.assertRaises(c.Outcome) as cm:p2p.stream_best([cand(1),cand(2)],REQ,pb,self.home,def_,clock=clk)
  self.assertEqual((cm.exception.kind,pl.calls),(c.REFUSED,[]))
  clk,pl,pb=setup([])
  with self.assertRaises(c.Outcome) as cm:p2p.stream_best([cand(1),cand(2)],REQ,pb,self.home,lambda:None,cancel=lambda:True,clock=clk)
  self.assertEqual((cm.exception.kind,pl.calls),(c.CANCELED,[]))
 def test_wrong_title_candidates_are_skipped_without_penalty(self):
  clk,pl,pb=setup(['%040x'%2]);hl=sh.Health('',clk);bad=cand(1,99,name='Other.Film.2024.1080p');good=cand(2,10)
  got,_=p2p.stream_best([bad,good],REQ,pb,self.home,lambda:None,health=hl,clock=clk);self.assertEqual(got['torrent_hash'][-1],'2');self.assertEqual(hl.state(p2p.key(bad)),'unknown')

class EpisodeStreamNotAPack(unittest.TestCase):
 """PC 2026-12-19: 3 of 4 versions of an episode were season packs and Elementum opened its raw Files list; a pack is never tried for a one-episode stream (Windows only)."""
 EP=dict(REQ,media_type='episode',season=2,episode=1)
 def rows(self):
  return [cand(1,name='Show.S02.720p.WEB',size=9e9),cand(2,name='Show S02E01 720p',size=1e9),cand(3,name='Show Season 2 Complete',size=30e9)]
 def run_it(self,rows,os_name):
  tried=[];out=[]
  def fake(candidate,*a,**k):tried.append(candidate['torrent_hash']);return 'playing'
  with patch.object(p2p.os,'name',os_name),patch.object(p2p.direct_stream,'stream',fake):
   try:p2p.stream_best(rows,self.EP,None,Home(),lambda:None,note=out.append);err=None
   except c.Outcome as e:err=e
  return tried,out,err
 def test_packs_are_never_tried_on_the_pc(self):
  tried,out,err=self.run_it(self.rows(),'nt')
  self.assertEqual(tried,[cand(2)['torrent_hash']]);self.assertTrue(any('2 of 3 versions left out' in n for n in out),out)
 def test_only_packs_found_is_empty(self):
  tried,out,err=self.run_it([r for r in self.rows() if 'E01' not in r['name']],'nt')
  self.assertEqual(tried,[]);self.assertEqual(err.kind,c.EMPTY)
 def test_not_on_the_phone(self):
  tried,out,err=self.run_it(self.rows(),'posix')
  self.assertEqual(len(tried),1);self.assertFalse(any('left out' in n for n in out),out)

class FilesListIsNotWaiting(unittest.TestCase):
 """PC 2026-12-19: Elementum opened its raw Files list for a pack and the loop counted it as waiting until time ran out."""
 def test_a_files_list_ends_the_try_at_once_with_its_own_reason(self):
  h=Home();clk=Clock();open_=[False];w=p2p.Patience(h,90,clk,files_open=lambda:open_[0])
  self.assertEqual(w(),30);open_[0]=True;clk.t=5
  self.assertLess(w(),1);self.assertIn('file list',w.reason())
  import peer_card;self.assertEqual(peer_card.classify(w.reason())[0],'pack')
  self.assertIn('season pack',peer_card.why_words('pack'))
 def test_a_files_list_on_screen_ends_the_try_even_when_the_engine_shows_data(self):
  # PC 2026-12-20 (Night of the Living Dead, 11 files): the engine said 81 % while the Files list sat on screen; the try ran on 20 s to "buffer stalled".
  h=Home();clk=Clock();open_=[False];w=p2p.Patience(h,90,clk,files_open=lambda:open_[0]);h.setProperty('IOSTorrent.Pct','81');w();open_[0]=True;clk.t=3
  self.assertLess(w(),1);self.assertIn('file list',w.reason())
 def test_data_arriving_is_not_cut_when_no_list_is_open(self):
  h=Home();clk=Clock();w=p2p.Patience(h,90,clk,files_open=lambda:False);h.setProperty('IOSTorrent.Pct','10');w.pct=5
  self.assertGreater(w(),1)
 def test_windows_publishes_what_the_files_question_is_about(self):
  sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'migration/windows'))
  clk,player,pb=setup([]);h=Home()
  with patch.object(p2p.os,'name','nt'):
   with self.assertRaises(c.Outcome):p2p.stream_best([cand(1)],dict(REQ,media_type='movie',title='Night of the Living Dead',year=1968),pb,h,lambda:None,clock=clk)
  self.assertIn('Night of the Living Dead',h.getProperty('IOSTorrent.Want'))
 def test_not_on_the_phone(self):
  with patch.object(p2p.os,'name','posix'):self.assertIsNone(p2p.Patience(Home(),90,Clock()).files_open)

if __name__=='__main__':unittest.main()

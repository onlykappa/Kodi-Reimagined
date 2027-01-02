"""A send that fails because of the stream (its version or quality) offers another version, not the same stream again (owner via the advisor, 2026-12-20; build 1371: -19601, a TV that took
a segment and never played). The connection-looking failures keep Try again. Which quality failed is remembered for the session and marked in the chooser."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys,unittest
from pathlib import Path
import shared_files
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
LIB=shared_files.LIB
sys.path.insert(0,str(LIB))
import airplay_flow as flow,airplay_failed as failed,stream_quality,own_pipeline

class Window:
 def __init__(self):self.p={}
 def setProperty(self,k,v):self.p[k]=v
 def getProperty(self,k):return self.p.get(k,'')

EP={'type':'episode','tmdb':'1399','season':'2','episode':'5','title':'Show'}
MOVIE={'type':'movie','tmdb':'603','title':'Film'}

class Kind(unittest.TestCase):
 def test_minus_19601_and_a_failed_prepare_are_the_stream(self):
  self.assertEqual(flow.failure_kind(['player: stopped: CoreMediaErrorDomain error -19601'])[0],'stream')
  self.assertEqual(flow.failure_kind(['player: could not open the stream: x'])[0],'stream')
 def test_a_tv_that_took_segments_and_never_played_is_the_stream(self):
  self.assertEqual(flow.failure_kind([],{'tv_video':3},'failed')[0],'stream')
  self.assertEqual(flow.failure_kind([],{'tv_video':0},'failed')[0],'unknown')
 def test_a_lost_connection_is_the_connection(self):
  for line in ('Code=-1004 Could not connect to the server','Code=-1009 offline','Code=-1001 timed out','The network connection was lost'):
   self.assertEqual(flow.failure_kind([line])[0],'connection',line)
 def test_no_wifi_on_the_phone_is_the_connection_not_the_version(self):
  # Build 1373 log, 2026-12-24: "network: no usable Wi-Fi en0 IPv4 (looked for 5 s)" then "AirPlay needs Wi-Fi": a different version cannot help.
  self.assertEqual(flow.failure_kind(['network: no usable Wi-Fi en0 IPv4 (looked for 5 s)','start result -1: AirPlay needs Wi-Fi: the TV fetches the video'])[0],'connection')
 def test_the_streams_signs_win_over_the_connections(self):
  self.assertEqual(flow.failure_kind(['timed out','error -19601'])[0],'stream')

class Buttons(unittest.TestCase):
 def labels(self,**kw):
  p=flow.problem_view('failed','T','text',**kw);return [p['b1.label'],p['b2.label'],p['link.label']]
 def test_a_stream_failure_leads_with_another_version_and_has_no_try_again(self):
  self.assertEqual(self.labels(failure='stream',other=True),['Find another version','','Keep watching here'])
  self.assertEqual(flow.problem_view('failed','T','x',failure='stream',other=True)['b1.action'],'other_version')
 def test_an_unknown_failure_offers_both_with_the_other_version_first(self):
  self.assertEqual(self.labels(failure='unknown',other=True),['Find another version','Try again','Keep watching here'])
 def test_a_connection_failure_keeps_try_again(self):
  self.assertEqual(self.labels(failure='connection',other=True),['Try again','','Keep watching here'])
 def test_when_the_title_is_not_known_the_old_card_stays(self):
  self.assertEqual(self.labels(failure='stream',other=False),['Try again','','Keep watching here'])
 def test_the_card_layout_fits_the_three_button_set(self):
  self.assertTrue(flow.problem_view('failed','T','x',failure='unknown',other=True)['layout'].startswith('stack'))

class Memory(unittest.TestCase):
 def test_the_played_quality_is_noted_and_old_notes_are_ignored(self):
  w=Window();self.assertTrue(failed.note_played(w,EP,'4K',now=1000))
  self.assertEqual(failed.last_played(w,now=1100),(dict(type='episode',tmdb='1399',season='2',episode='5',title='Show'),'4K'))
  self.assertIsNone(failed.last_played(w,now=1000+failed.LAST_FOR+1))
 def test_a_title_without_a_tmdb_id_is_not_noted(self):
  self.assertFalse(failed.note_played(Window(),{'type':'movie','tmdb':'','title':'x'},'4K'))
 def test_a_failed_quality_is_remembered_for_that_title_and_tv_only(self):
  w=Window();failed.remember_failed(w,EP,'4K','lounge')
  self.assertEqual(failed.failed_for(w,EP,'lounge'),{'4K'})
  self.assertEqual(failed.failed_for(w,EP,'bedroom'),set());self.assertEqual(failed.failed_for(w,dict(EP,episode='6'),'lounge'),set())
  failed.remember_failed(w,EP,'1080p','lounge');self.assertEqual(failed.failed_for(w,EP,'lounge'),{'4K','1080p'})
 def test_the_choose_source_action_names_the_title_by_its_ids(self):
  self.assertEqual(failed.choose_source_action(MOVIE),'RunPlugin(plugin://plugin.video.kodi.ios.watch/?action=choose_source&tmdb_type=movie&tmdb_id=603)')
  self.assertIn('tmdb_type=tv&tmdb_id=1399&season=2&episode=5',failed.choose_source_action(EP))
  self.assertEqual(failed.choose_source_action({'type':'movie','tmdb':''}),'')

def item(quality,size=10):return {'quality':quality,'size':size*1024**3,'seeders':50,'name':quality}

class Chooser(unittest.TestCase):
 def test_a_failed_quality_never_leads_and_is_marked(self):
  ranked=[item('4K'),item('1080p'),item('720p')]
  cards={c['key']:c for c in stream_quality.model(ranked,None,failed={'4k'})}
  self.assertFalse(cards['4k']['top']);self.assertEqual(cards['4k']['kind'],'warn');self.assertEqual(cards['4k']['tag'],"DIDN'T PLAY")
  self.assertTrue(cards['1080p']['top']);self.assertEqual(cards['1080p']['tag'],'BEST FIT')
 def test_nothing_failed_is_the_old_model(self):
  ranked=[item('4K'),item('1080p')]
  self.assertEqual(stream_quality.model(ranked),stream_quality.model(ranked,None,failed=()))
 def test_demote_moves_the_failed_behind_the_others_but_keeps_a_lone_one(self):
  ranked=[item('4K'),item('1080p'),item('720p')]
  self.assertEqual([r['quality'] for r in failed.demote(ranked,{'4k'},own_pipeline.bucket_of)],['1080p','720p','4K'])
  self.assertEqual([r['quality'] for r in failed.demote([item('4K')],{'4k'},own_pipeline.bucket_of)],['4K'])

class FailedQualityAndSeasonPack(unittest.TestCase):
 def test_both_rules_hold_on_one_card(self):
  ranked=[{'quality':'1080p','name':'Show.S02.Complete.1080p','size':'40 GB'},{'quality':'1080p','name':'Show.S02E05.1080p','size':'2 GB'},{'quality':'720p','name':'Show.S02E05.720p','size':'1 GB'}]
  cards={c['key']:c for c in stream_quality.model(ranked,None,episode=True,film=EP,failed={'1080p'})}
  self.assertEqual(cards['1080p']['tag'],"DIDN'T PLAY")
  self.assertNotIn('Season pack',cards['1080p']['size'])          # the single episode beats the pack
  self.assertEqual(cards['720p']['tag'],'BEST FIT')

class Pipeline(unittest.TestCase):
 def test_a_failed_quality_is_offered_after_the_others_even_when_no_sheet_opens(self):
  ranked=[item('1080p'),item('1080p',9),item('720p')]
  out=own_pipeline.avoid_first(ranked,{'1080p'})
  self.assertEqual([r['quality'] for r in out],['720p','1080p','1080p'])
  lines=[];own_pipeline.avoid_first(ranked,{'1080p'},lines.append)
  self.assertTrue(any('did not play on the TV' in str(l) for l in lines))
 def test_nothing_changes_without_a_failure_or_when_everything_failed(self):
  ranked=[item('1080p'),item('720p')]
  self.assertEqual(own_pipeline.avoid_first(ranked,()),ranked)
  self.assertEqual(own_pipeline.avoid_first(ranked,{'1080p','720p'}),ranked)
 def test_the_pipeline_is_given_the_failures(self):
  self.assertIn('avoid=tv_failed(values)',(LIB/'own_play.py').read_text(encoding='utf-8'))
  self.assertIn("PlayerControl(Stop)",(shared_files.BOOT/'cast.py').read_text(encoding='utf-8'))

class Wiring(unittest.TestCase):
 def test_cast_builds_the_card_logs_the_choice_and_handles_the_button(self):
  cast=(shared_files.BOOT/'cast.py').read_text(encoding='utf-8')
  self.assertEqual(cast.count('props=failure_card(xbmc,home,airplay_flow,'),2)
  self.assertIn("card: buttons %s / %s because the failure looks like %s (%s)%s",cast)
  self.assertIn("elif action=='other_version':",cast);self.assertIn('airplay_failed.remember_failed(home,last[0],last[1])',cast)
 def test_the_own_player_notes_what_played_and_the_chooser_uses_the_failures(self):
  play=(LIB/'own_play.py').read_text(encoding='utf-8')
  self.assertIn('airplay_failed.note_played(xbmcgui.Window(10000), values, own_pipeline.bucket_of(result.quality))',play)
  calls=[l for l in play.splitlines() if 'stream_quality.model(' in l]      # one place draws the boxes (cards_of), the first time and on every redraw
  self.assertEqual(len(calls),1)
  self.assertIn('film=values, failed=failed',calls[0])
  self.assertGreaterEqual(play.count('cards_of(ranked)'),2)      # the first draw and the redraw with seeder counts
  self.assertIn('sheet.refresh(cards_of(rows))',play)      # and the live peer counts

if __name__=='__main__':unittest.main()

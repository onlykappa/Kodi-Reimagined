"""ISSUE-335 (owner logs 87d9a389 and 65cca4ce, build 502): AirPlay of a Drive copy froze 30 s on one Drive read that
sent nothing, read a 1080p episode at ~0.5 MB/s over one connection, and rescanned keyframes (5.6 s) on every cast.
The C host tests test_quiet_connection and test_long_fragments play these; this checks the wiring."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
SRC=(ROOT/'migration/airplay-ios/remux/src/kr_source.c').read_text()
REMUX=(ROOT/'migration/airplay-ios/remux/src/kr_remux.c').read_text()
TEST=(ROOT/'migration/airplay-ios/remux/tests/test_remux.c').read_text()
SERVER=(ROOT/'migration/airplay-ios/remux/tests/range_server.py').read_text()

class QuietConnection(unittest.TestCase):
 def test_compat_replacement_also_waits_before_playing(self):
  objc=(ROOT/'migration/airplay-ios/build-airplay.sh').read_text()
  section=objc[objc.index('watchPlayback(player,next,generation);'):objc.index('externalTicks = 0; video0')]
  self.assertNotIn('[player play];',section)
  self.assertIn('initialSeekAllowed = NO; recoveryDeadline = ticks + 30;',section)
 def test_a_quiet_read_is_cut_and_retried(self):
  self.assertLessEqual(int(re.search(r'#define STALL_SECONDS (\d+)',SRC).group(1)),5)
  self.assertIn('else if(now-s->progress_ns>(int64_t)s->stall_s*1000000000LL){s->stalled=1;return 1;}',SRC)
  self.assertIn('if (s->io) avio_closep(&s->io);   // never read again from a connection that went quiet',SRC)
  # Elementum's server waits for torrent pieces: no watchdog there.
  self.assertIn('!strstr(url,":65220/")',SRC)
 def test_helpers_only_for_slow_sequential_reads(self):
  self.assertIn('#define AHEAD_HELPERS 2',SRC)
  self.assertIn('if(!sequential || !slow || AHEAD_HELPERS<1)return;',SRC)
  self.assertIn('pthread_join(c->ahead_thread[h],NULL);',SRC)   # helpers stop with the last reader
 def test_keyframe_scan_is_saved(self):
  # ISSUE-346: the cache moved to kr_mp4.c, which the preparation shares.
  MP4=(ROOT/'migration/airplay-ios/remux/src/kr_mp4.c').read_text()
  self.assertIn('kr_mp4_cache_load(key,&raw,&origin)==0',REMUX)
  self.assertIn('if(!ok && !degraded)kr_mp4_cache_save(key,&raw,0);',REMUX)
  self.assertIn('Library/Caches/KodiAirPlay',MP4)
 def test_a_tv_stuck_after_a_stall_is_played_again_then_reloaded(self):
  # ISSUE-336 (owner log 53a92f39): the TV paused at 7.4 s after a source stall and never resumed.
  objc=(ROOT/'migration/airplay-ios/build-airplay.sh').read_text()
  self.assertIn('if (errors.count > errorsSeen) lastErrorTick = ticks;',objc)
  self.assertIn('lastErrorTick >= stuckSince - 15',objc)
  self.assertIn('kr_remux_video_waiting() == 0',objc[objc.index('ISSUE-336 (owner log 53a92f39'):])
  self.assertIn('recoveries < 3',objc)
  self.assertIn('[player replaceCurrentItemWithPlayerItem:next];',objc[objc.index('ISSUE-336 (owner log 53a92f39'):])
 def test_stall_reload_waits_for_owned_successful_seek_and_has_deadline(self):
  objc=(ROOT/'migration/airplay-ios/build-airplay.sh').read_text()
  timer=objc[objc.index('stallWatch = [NSTimer scheduledTimerWithTimeInterval:1.0'):]
  reload=timer[timer.index('still stuck at %.1f s after a source stall'):timer.index('waiting = player.timeControlStatus')]
  self.assertLess(reload.index('[player pause];'),reload.index('[player replaceCurrentItemWithPlayerItem:next];'))
  self.assertNotIn('[player play];',reload)
  self.assertIn('initialSeekAllowed = NO;recoveryDeadline = ticks + 30;',reload)
  seek=timer[timer.index('if (resumeAt >= 0 && item.status'):timer.index('// r6: Apple')]
  self.assertIn('generation!=atomic_load(&playGeneration)',seek)
  self.assertIn('player.currentItem!=seekItem',seek)
  self.assertIn('if (!done)',seek)
  self.assertLess(seek.index('if (!done)'),seek.index('[player play]'))
  self.assertIn('if (recoveryDeadline) return;',seek)
  self.assertIn('ticks >= recoveryDeadline',timer)
  self.assertIn('playbackStateFor(generation,-1,0)',timer[:timer.index('// r6: Apple')])
 def test_a_reload_skips_an_almost_finished_piece_and_keeps_the_subtitle_choice(self):
  # B4: under 1 s before a piece ends the reload begins with the next one; the new player item does not switch subtitles back on.
  objc=(ROOT/'migration/airplay-ios/build-airplay.sh').read_text()
  timer=objc[objc.index('stallWatch = [NSTimer scheduledTimerWithTimeInterval:1.0'):]
  reload=timer[timer.index('still stuck at %.1f s after a source stall'):timer.index('waiting = player.timeControlStatus')]
  self.assertIn('double target = kr_remux_resume_point(jump >= 0 ? jump : here);',timer)
  self.assertLess(timer.index('selectedMediaOptionInMediaSelectionGroup:had'),timer.index('[player replaceCurrentItemWithPlayerItem:next];',timer.index('still stuck at %.1f s')))
  seek=timer[timer.index('if (resumeAt >= 0 && item.status'):timer.index('// r6: Apple')]
  self.assertIn('if (!wanted || again) [seekItem selectMediaOption:again inMediaSelectionGroup:legible];',seek)
  point=REMUX[REMUX.index('double kr_remux_resume_point(double seconds) {'):REMUX.index('void kr_remux_set_resume(double seconds) {')]
  self.assertIn('next-seconds<1.0',point)
  self.assertIn('pthread_mutex_trylock(&S.lock)',point)   # the main thread never waits
 def test_prepared_index_is_repaired_or_segmented(self):
  # ISSUE-337 (owner log d8524f8d): "no usable fragment index; Apple's player gets the MP4 itself", then -11819.
  self.assertIn('qsort(fr,(size_t)n,sizeof *fr,frag_by_offset);',REMUX)
  self.assertIn('serving six-second segments instead of the MP4 itself',REMUX)
  self.assertIn('!indexed && S.prepared_size>0 && prepared_fragmented()',REMUX)
  self.assertNotIn('if(n && (o<=fr[n-1].offset || t<fr[n-1].time))goto end;',REMUX)
  objc=(ROOT/'migration/airplay-ios/build-airplay.sh').read_text()
  self.assertIn('__block AVPlayer *player = [AVPlayer playerWithURL:address];',objc)
  self.assertIn('if (player.status == AVPlayerStatusFailed) {',objc)
  self.assertIn('airplayController.player = fresh;',objc)
  self.assertIn('test_prepared_index_repairs();',TEST)
 def test_host_tests_run(self):
  self.assertIn('static void test_quiet_connection(const char *base)',TEST)
  self.assertIn('test_quiet_connection(argv[2]);',TEST)
  self.assertIn("second cast uses the saved keyframe scan",TEST)
  self.assertIn("'quiet'",SERVER)

class NativeStallRepairs(unittest.TestCase):
 """AirPlay faults B1, B2 and B6 (2026-12-28). Wiring only: this code is compiled and played on a Mac build and a phone, not here."""
 OBJC=(ROOT/'migration/airplay-ios/build-airplay.sh').read_text()
 def test_no_reload_while_bytes_reach_the_tv(self):
  self.assertIn('static atomic_llong tv_bytes;',REMUX)
  self.assertIn('long long kr_remux_tv_bytes(void)',REMUX)
  self.assertEqual(REMUX.count('if(t_tv)atomic_fetch_add(&tv_bytes,'),2)   # the pieces and the prepared file
  self.assertIn('quietTicks = tvBytes > lastBytes ? 0 : quietTicks + 1;',self.OBJC)
  self.assertIn('external && stuckTicks >= 6 && quietTicks >= 6 && recoveries < 3',self.OBJC)
 def test_the_reload_limit_moves_while_film_arrives_but_ends_at_120_s(self):
  timer=self.OBJC[self.OBJC.index('stallWatch = [NSTimer scheduledTimerWithTimeInterval:1.0'):]
  move=timer[timer.index('if (!recoveryDeadline) recoveryLimit = 0;'):timer.index('if (restarting) return;')]
  self.assertIn('else if (!quietTicks && recoveryDeadline - ticks < 30) {',move)
  self.assertIn('if (!recoveryLimit) recoveryLimit = recoveryDeadline + 90;',move)   # 30 s + 90 s
  self.assertIn('recoveryDeadline = MIN(ticks + 30, recoveryLimit);',move)
 def test_the_tv_is_let_go_before_the_message_shows(self):
  body=self.OBJC[self.OBJC.index('static void showProblem('):self.OBJC.index('static void showNoPicture(')]
  before=body[body.index('problem left to Kodi'):body.index('UIAlertController *alert')]
  self.assertIn('[airplayController.player pause];',before)
  self.assertIn('[stallWatch invalidate]; stallWatch = nil;',before)
  self.assertIn('stopRemuxFor(atomic_load(&remuxTicket));',before)
 def test_a_close_from_the_app_takes_the_player_with_the_message(self):
  body=self.OBJC[self.OBJC.index('void kodi_airplay_close(void) {'):]
  body=body[:body.index('airplayController = nil;')]
  self.assertIn('airplayHolder.presentedViewController ? airplayHolder.presentingViewController : airplayHolder',body)
  self.assertNotIn('[airplayHolder dismissViewControllerAnimated',body)


class SubtitleCueFile(unittest.TestCase):
 """Owner log 74b16a87: a subtitle worker that needed 26 s answered 503 every 5 s and froze the Apple TV's player at 3.2 s."""
 def test_cue_files_far_ahead_of_the_tv_are_never_queued(self):
  """ISSUE-771 (owner log 3d284197): 596 cue-file requests for segments 156-938 sent the worker reading Drive at far places for up to 45 s each."""
  self.assertIn('#define SUB_AHEAD 8',REMUX)
  self.assertIn('seg>now_seg+SUB_AHEAD && idx!=EXT_SUB_IDX && subtitle_track(idx)',REMUX)
  self.assertLess(REMUX.index('seg>now_seg+SUB_AHEAD'),REMUX.index('r=subtitle_part(idx,seg,gave_up'))

 def test_a_slow_cue_file_gives_up_after_three_not_ready_answers(self):
  self.assertIn('#define SUB_GIVE_UP 3',REMUX)
  self.assertIn('gave_up=slot>=0&&atomic_load(&sub_strikes[slot])>=SUB_GIVE_UP',REMUX)
  self.assertIn('subtitle_part(idx,seg,gave_up?0:SUB_WAIT_SECONDS,&buf)',REMUX)
  self.assertIn('not ready; empty cue file (the worker keeps going)',REMUX)
  self.assertLess(REMUX.index('for(int i=0;i<SUB_STRIKE_SLOTS;i++)atomic_store(&sub_strikes[i],0);'),REMUX.index('void kr_remux_cancel'))
 def test_subtitles_off_lists_no_subtitle_rendition(self):
  self.assertIn('for(int i=0;i<tracks && nsub<16 && ord!=-1;i++) {',REMUX)


class KeyframeScanBudget(unittest.TestCase):
 """ISSUE-615 cause 2: one unread fragment header must not void the keyframe scan (and with it six-second segments)."""
 def test_scan_tolerates_unread_headers(self):
  c=(ROOT/'migration/airplay-ios/remux/src/kr_mp4.c').read_text()
  for need in ('#define READ_TRIES 3','#define SCAN_BUDGET_S 20.0','atomic_fetch_add(&s->degraded,1)','s->fragments[i].time'):
   self.assertIn(need,c)
  r=REMUX
  self.assertIn('if(!ok && !degraded)kr_mp4_cache_save(key,&raw,0);',r)
  self.assertIn('keyframe scan failed at fragment %d of %d',r)


class ExternalSubtitle(unittest.TestCase):
 """Owner (2026-12-05): "when I press download and apply it should work for AirPlay": an applied .srt/.vtt is served to the TV as WebVTT."""
 def test_wired_end_to_end(self):
  ext=(ROOT/'migration/airplay-ios/remux/src/kr_extsub.c').read_text()
  hls=(ROOT/'migration/airplay-ios/remux/src/kr_hls.c').read_text()
  self.assertIn('int kr_extsub_segment(double start, double end, char **out, int *len)',ext)
  self.assertIn('kr_hls_set_external_subtitle(on, lang);',REMUX)
  self.assertIn('idx==EXT_SUB_IDX && atomic_load(&ext_sub_on)',REMUX)
  self.assertIn('/subs/900/index.m3u8',hls)
  self.assertIn('nsub < 64 && !external_sub',hls)
  self.assertIn('test_extsub();',(ROOT/'migration/airplay-ios/remux/tests/test_remux.c').read_text())

if __name__=='__main__':
 unittest.main()

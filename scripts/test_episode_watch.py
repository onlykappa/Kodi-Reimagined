"""Advance a fake calendar through an anticipated release and exercise persistent opening-only checks."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import copy,datetime,importlib.util,json,sys,tempfile,types,unittest
from pathlib import Path
from unittest.mock import Mock,patch
import shared_files
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(shared_files.LIB),str(ROOT/'scripts')]
import episode_watch as watch,episode_watch_runtime as runtime,debrid_drive,elementum_cloud,elementum_download
from test_elementum_cloud import url,magnet

def timestamp(date):return datetime.datetime.fromisoformat(date).replace(tzinfo=datetime.timezone.utc).timestamp()
def ep(n,aired,season=1):return {'season_number':season,'episode_number':n,'name':'Episode '+str(n),'air_date':aired}

class Fixture:
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.profile=self.tmp.name
  self.now=timestamp('2026-11-10T12:00:00');self.downloaded=[];self.logs=[]
  watch.register(self.profile,'123','Show',1,1,{'quality':'4k','hdr':'HDR10','codec':'HEVC'},self.now)
  self.details={'id':123,'seasons':[{'season_number':1,'air_date':'2026-10-01'}]}
  self.rows=[ep(1,'2026-11-10'),ep(2,'2026-11-11'),ep(3,None)]
  self.owned=lambda show,row:row['season_number']==1 and row['episode_number']==1
  self.fetch=lambda show,row:self.downloaded.append((show['tmdb'],row['season_number'],row['episode_number'],show['preference'])) or True
 def sweep(self,**kwargs):
  args=dict(get_show=lambda ident:copy.deepcopy(self.details),get_season=lambda *a:{'episodes':copy.deepcopy(self.rows)},
            existing=self.owned,download=self.fetch,clock=lambda:self.now,log=lambda *a,**k:self.logs.append((a,k)))
  args.update(kwargs);return watch.sweep(self.profile,**args)

class Calendar(Fixture,unittest.TestCase):
 def test_future_and_unknown_dates_wait_then_release_is_queued_once_across_restarts(self):
  self.assertEqual(self.sweep(),0);self.assertEqual(self.downloaded,[])
  self.now=timestamp('2026-11-11T12:00:00');self.assertEqual(self.sweep(),1)
  self.assertEqual(self.downloaded[0][:3],('123',1,2));self.assertEqual(self.downloaded[0][3]['quality'],'4k')
  self.now+=3600;self.assertEqual(self.sweep(),0);self.assertEqual(len(self.downloaded),1)
  self.assertEqual(watch.load(self.profile)['shows']['123']['episodes']['1:2']['status'],'queued')
 def test_missing_source_is_retried_on_a_later_opening(self):
  self.now=timestamp('2026-11-11T12:00:00')
  self.assertEqual(self.sweep(download=lambda *a:False),0)
  self.now+=watch.COOLDOWN+1;self.assertEqual(self.sweep(),1)
 def test_a_failed_queued_download_retries_but_a_canceled_or_active_one_does_not(self):
  self.now=timestamp('2026-11-11T12:00:00');self.assertEqual(self.sweep(),1)
  self.now+=watch.COOLDOWN+1
  self.assertEqual(self.sweep(existing=lambda show,row:True),0)
  self.now+=watch.COOLDOWN+1
  self.assertEqual(self.sweep(existing=lambda show,row:'failed' if row['episode_number']==2 else True),1)
  self.assertEqual(len(self.downloaded),2)
 def test_imdb_metadata_resolution_retains_the_canonical_show_id_for_following(self):
  import source_match
  def metadata(path,*args):
   return {'tv_results':[{'id':123}]} if path.startswith('/find/') else {'id':123,'name':'Show','first_air_date':'2026-01-01'}
  with patch.object(source_match,'tmdb_get',side_effect=metadata):
   result=source_match.enrich(source_match.expected('episode',['Show'],imdb='tt123',season=1,episode=2),key='synthetic')
  self.assertEqual(result['tmdb'],'123')
 def test_ownership_failure_defers_instead_of_assuming_missing(self):
  self.now=timestamp('2026-11-11T12:00:00')
  self.sweep(existing=lambda *a:(_ for _ in ()).throw(OSError('offline')))
  self.assertFalse(self.downloaded);self.assertEqual(self.logs[-1][0],('check_deferred',))
 def test_metadata_failure_is_not_cached_as_an_empty_finished_season(self):
  self.now=timestamp('2026-11-11T12:00:00');self.sweep(get_season=lambda *a:None)
  self.now+=watch.COOLDOWN+1;self.assertEqual(self.sweep(),1)
 def test_registration_does_not_backfill_old_seasons_or_specials(self):
  self.rows=[ep(1,'2026-10-10'),ep(1,'2026-11-10',0),ep(2,'not-a-date')]
  self.assertEqual(self.sweep(),0);self.assertFalse(self.downloaded)
 def test_later_announced_season_is_discovered_from_fresh_metadata(self):
  self.now=timestamp('2027-01-01T12:00:00')
  self.details['seasons'].append({'season_number':2,'air_date':'2027-01-01'})
  self.rows=[ep(1,'2027-01-01',2)]
  self.assertEqual(self.sweep(),1);self.assertEqual(self.downloaded[0][1:3],(2,1))
 def test_opening_cooldown_and_attempt_cap_bound_work(self):
  self.rows=[ep(i,'2026-11-10') for i in range(1,30)]
  self.assertEqual(self.sweep(),watch.MAX_EPISODES)
  self.assertEqual(self.sweep(),0);self.assertEqual(len(self.downloaded),watch.MAX_EPISODES)
 def test_new_registration_during_sweep_is_not_overwritten(self):
  def fetch(*args):watch.register(self.profile,'456','Other show',1,1,{'quality':'1080p'},self.now);return True
  self.now=timestamp('2026-11-11T12:00:00');self.sweep(download=fetch)
  self.assertEqual(set(watch.load(self.profile)['shows']),{'123','456'})
 def test_registration_preserves_start_date_and_prior_episode_ledger(self):
  self.now=timestamp('2026-11-11T12:00:00');self.sweep()
  watch.register(self.profile,'123','Show',1,2,{'quality':'1080p'},self.now)
  show=watch.load(self.profile)['shows']['123']
  self.assertEqual(show['since'],timestamp('2026-11-10T12:00:00'));self.assertEqual(show['episodes']['1:2']['status'],'queued')
 def test_cancellation_never_launches_a_search(self):
  self.sweep(keep_going=lambda:False);self.assertFalse(self.downloaded)
 def test_actual_dates_and_season_numbers_beat_episode_names(self):
  self.rows=[dict(ep(2,'2026-11-12'),name='Available now!')]
  self.assertEqual(self.sweep(),0)
 def test_picker_selection_requires_fresh_matching_name_and_show_id(self):
  pick={'show_tmdb':'456','season':1,'episode':2,'selection_name':'Other.S01E02.mkv','time':self.now,'quality':'4k'}
  window=types.SimpleNamespace(getProperty=lambda key:json.dumps(pick))
  self.assertFalse(watch.remember_selection(self.profile,window,{'name':'wrong'},'Other',self.now))
  self.assertTrue(watch.remember_selection(self.profile,window,{'name':pick['selection_name'],'season':'1','episode':'2'},'Other',self.now))
  self.assertIn('456',watch.load(self.profile)['shows'])
  pick['time']=self.now-301;self.assertFalse(watch.remember_selection(self.profile,window,{'name':pick['selection_name']},'Other',self.now))
 def test_existing_library_preference_uses_the_downloaded_shows_resolution(self):
  import prepare_downloads
  prepare_downloads.save(self.profile,{'library':{'items':[{'name':'Show.S01E01.2160p.HEVC.mkv','folder':'Show'},
                                                           {'name':'Other.S01E01.720p.mkv','folder':'Other'}]}})
  self.assertEqual(watch.library_preference(self.profile,'Show')['quality'],'4k')
 def test_same_episode_number_from_two_seasons_of_one_pack_stays_separate(self):
  torrent={'id':'a1'*20,'name':'Show.Complete.S01-S02'}
  debrid_drive.queue(self.profile,torrent,'episode','Show',1,2,now=1,show_tmdb='123')
  debrid_drive.queue(self.profile,torrent,'episode','Show',2,2,now=1,show_tmdb='123')
  self.assertEqual([(j['season'],j['episode']) for j in debrid_drive.load(self.profile)['jobs']],[('1','2'),('2','2')])
 def test_old_inflight_job_can_gain_show_identity_without_being_queued_again(self):
  torrent={'id':'a1'*20,'name':'Show.S01E02'}
  debrid_drive.queue(self.profile,torrent,'episode','Show',1,2,now=1)
  debrid_drive.queue(self.profile,torrent,'episode','Show',1,2,now=2,show_tmdb='123')
  jobs=debrid_drive.load(self.profile)['jobs'];self.assertEqual(len(jobs),1);self.assertEqual(jobs[0]['show_tmdb'],'123')
 def test_foreground_and_watcher_cannot_enqueue_the_same_source_twice(self):
  import concurrent.futures
  torrent={'id':'a1'*20,'name':'Show.S01E02'}
  with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
   list(pool.map(lambda n:debrid_drive.queue(self.profile,torrent,'episode','Show',1,2,show_tmdb='123'),range(8)))
  self.assertEqual(len(debrid_drive.load(self.profile)['jobs']),1)
 def test_worker_saving_old_state_preserves_new_show_identity(self):
  torrent={'id':'a1'*20,'name':'Show.S01E02'}
  debrid_drive.queue(self.profile,torrent,'episode','Show',1,2,now=1)
  held=debrid_drive.load(self.profile)
  debrid_drive.queue(self.profile,torrent,'episode','Show',1,2,show_tmdb='123')
  held['jobs'][0]['status']='fetching';debrid_drive.save(self.profile,held)
  self.assertEqual(debrid_drive.load(self.profile)['jobs'][0]['show_tmdb'],'123')

class Openings(unittest.TestCase):
 def test_only_launch_and_foreground_transitions_check_once_and_busy_defers(self):
  frames=[(True,True),(True,False),(True,False),(False,False),(False,False),(True,False),(True,False)]
  state={'i':-1};calls=[]
  def wait(seconds):state['i']+=1;return state['i']>=len(frames)
  watch.run_open_checks(types.SimpleNamespace(waitForAbort=wait),lambda:True,lambda:frames[state['i']][0],
   lambda:frames[state['i']][1],lambda:True,lambda:calls.append(state['i']))
  self.assertEqual(calls,[1,5])
 def test_disabled_setting_does_not_check(self):
  turns=iter([False,False,True]);check=Mock()
  watch.run_open_checks(types.SimpleNamespace(waitForAbort=lambda delay:next(turns)),lambda:True,lambda:True,lambda:False,lambda:False,check)
  check.assert_not_called()

class Retries(Fixture,unittest.TestCase):
 """Owner 2026-11-25 (an episode of Phony came out and was never fetched): build 698's log shows the launch's single pass ending in Stop / Canceled."""
 def test_an_interrupted_pass_does_not_start_the_cooldown_and_says_it_was_deferred(self):
  self.now=timestamp('2026-11-11T12:00:00')
  stopped=lambda *a:(_ for _ in ()).throw(type('Stop',(Exception,),{})())
  self.sweep(existing=stopped)
  self.assertTrue(watch.sweep.last['deferred']);self.assertEqual(watch.load(self.profile)['shows']['123']['last_check'],0)
  self.now+=60;self.assertEqual(self.sweep(),1)          # a minute later the show is checked again, not after 30 minutes
 def test_a_download_that_found_nothing_is_this_episodes_result_and_the_next_episode_is_still_tried(self):
  self.now=timestamp('2026-11-12T12:00:00');self.rows=[ep(1,'2026-11-10'),ep(2,'2026-11-11'),ep(3,'2026-11-12')]
  def fetch(show,row):
   if row['episode_number']==2:raise type('Canceled',(RuntimeError,),{})()   # AllDebrid had not taken the new episode yet
   self.downloaded.append(row['episode_number']);return True
  self.assertEqual(self.sweep(download=fetch),1);self.assertEqual(self.downloaded,[3])
  state=watch.load(self.profile)['shows']['123']['episodes']
  self.assertEqual((state['1:2']['status'],state['1:3']['status']),('not_found','queued'))
  self.assertEqual(watch.sweep.last['unresolved'],1);self.assertFalse(watch.sweep.last['deferred'])
  self.now+=watch.COOLDOWN+1;self.assertEqual(self.sweep(download=lambda *a:True),1)   # found on a later pass
 def test_a_stop_while_the_app_is_leaving_still_ends_the_pass(self):
  self.now=timestamp('2026-11-11T12:00:00')
  def fetch(show,row):raise type('Stop',(Exception,),{})()
  self.sweep(download=fetch,keep_going=lambda:False);self.assertTrue(watch.sweep.last['deferred'])

def monitor_for(turns):
 state={'i':0}
 def wait(seconds):state['i']+=1;return state['i']>turns
 return types.SimpleNamespace(waitForAbort=wait,state=state)

class Scheduling(unittest.TestCase):
 def run_checks(self,results,turns=400,day=None,clock_step=15.0):
  now={'t':0.0};monitor=monitor_for(turns);calls=[];it=iter(results)
  def wait(seconds):now['t']+=clock_step;monitor.state['i']+=1;return monitor.state['i']>turns
  monitor.waitForAbort=wait
  days=iter(day) if day else None
  watch.run_open_checks(monitor,lambda:True,lambda:True,lambda:False,lambda:True,lambda:calls.append(now['t']) or next(it,None),
                        clock=lambda:now['t'],today=(lambda:next(days,'2026-11-11')) if days else (lambda:'2026-11-11'))
  return calls
 def test_nothing_to_retry_means_one_pass_per_launch(self):
  self.assertEqual(len(self.run_checks([None])),1)
 def test_an_interrupted_pass_is_tried_again_two_minutes_later(self):
  calls=self.run_checks([watch.RETRY_DEFERRED,None])
  self.assertEqual(len(calls),2);self.assertGreaterEqual(calls[1]-calls[0],watch.RETRY_DEFERRED);self.assertLess(calls[1]-calls[0],watch.RETRY_DEFERRED+60)
 def test_an_unfound_episode_is_looked_for_every_half_hour_but_only_twelve_times(self):
  calls=self.run_checks([watch.RETRY_UNRESOLVED]*40,turns=3000)
  self.assertEqual(len(calls),watch.MAX_RETRIES+1)
  self.assertTrue(all(b-a>=watch.RETRY_UNRESOLVED for a,b in zip(calls,calls[1:])))
 def test_a_new_day_while_the_app_stays_open_starts_a_pass(self):
  days=['2026-11-11']*40+['2026-11-12']*400
  self.assertEqual(len(self.run_checks([None,None],turns=200,day=days)),2)

class Runtime(unittest.TestCase):
 def test_season_sheet_offers_two_choices_and_following_moved_to_the_bell(self):
  """Owner 2026-11-14 (mockup board G): Full season and Choose episodes only. Following new episodes is the bell on the
  show page (anticipated.py), so the season menu never enrolls a show."""
  # The app's own sheet first; the phone keeps Kodi's list for when the sheet cannot be shown (Windows says so instead).
  import choice_sheet
  fixture,home,props=self.setup_runtime();fixture.dialog.select.return_value=-1
  spec=importlib.util.spec_from_file_location('follow_download_entry',shared_files.BOOT/'download.py')
  entry=importlib.util.module_from_spec(spec);spec.loader.exec_module(entry)
  with patch.dict(sys.modules,{'elementum_engine':types.SimpleNamespace(running=lambda:False,ensure_here=lambda:False)}),\
       patch.object(sys,'argv',['download.py','kind=season','title=Show','season=1','path=plugin://plugin.video.themoviedb.helper/?tmdb_id=123&tmdb_type=tv&season=1']),\
       patch.object(elementum_download,'follow') as follow:
   with patch.object(choice_sheet,'choose',return_value=-1) as choose:entry.run()
   sheet=choose.call_args[0][0];fixture.dialog.select.assert_not_called()
   phone=types.SimpleNamespace(**{k:getattr(entry.os,k) for k in dir(entry.os) if not k.startswith('__')});phone.name='posix'
   with patch.object(choice_sheet,'choose',side_effect=RuntimeError),patch.object(entry,'os',phone):entry.run()
  self.assertEqual((sheet['heading'],[row['label'] for row in sheet['rows']]),('Show',['Full season','Choose episodes\u2026']))
  labels=[item.getLabel() if hasattr(item,'getLabel') else str(item) for item in fixture.dialog.select.call_args[0][1]]
  self.assertEqual([label.split('\x1f')[0] for label in labels],['[B]Full season[/B]','[B]Choose episodes\u2026[/B]'])
  self.assertEqual(watch.load(fixture.tmp.name)['shows'],{});follow.assert_not_called()
 def test_every_ticked_episode_and_the_whole_season_go_to_the_season_download(self):
  """PC, 2026-12-31: five episodes were ticked and "Download 5" pressed; only the first was queued, with no word about the others."""
  import choice_sheet,own_download,peer_download,season_sources,win_download_flow
  files=[{'episode':n,'title':'%d. Part %d'%(n,n),'label':'x','filetype':'file','firstaired':'2020-01-0%d'%n} for n in range(1,7)]
  def press(pick,ticked,signed_out=True,handled=True):
   fixture,home,props=self.setup_runtime();seen=[]
   fixture.mods['xbmc'].executeJSONRPC=lambda text:json.dumps({'result':{'files':files}})
   spec=importlib.util.spec_from_file_location('ticked_download_entry',shared_files.BOOT/'download.py')
   entry=importlib.util.module_from_spec(spec);spec.loader.exec_module(entry)
   with patch.object(sys,'argv',['download.py','kind=season','title=Show','season=1','path=plugin://plugin.video.themoviedb.helper/?tmdb_id=123&tmdb_type=tv&season=1']),\
        patch.object(choice_sheet,'choose',return_value=pick),patch.object(win_download_flow,'pick_episodes_loading',return_value=(ticked,[False]*6)),\
        patch.object(win_download_flow,'poster_for',return_value=''),patch.object(entry,'owned_copy',return_value=None),\
        patch.object(own_download,'enabled',return_value=False),patch.object(peer_download,'wanted',return_value=signed_out),\
        patch.object(peer_download,'start_one',side_effect=lambda values:seen.append(('one',values['episode'])) or True),\
        patch.object(own_download,'start_season',side_effect=lambda values,numbers,owned:seen.append(('season',values['title'],list(numbers))) or handled),\
        patch.object(season_sources,'build',side_effect=lambda *a,**k:seen.append(('old',list(a[8]),a[10]))):
    entry.run()
   return seen
  self.assertEqual(press(1,[0,1,2,3,5]),[('season','Show',[1,2,3,4,6])])
  self.assertEqual(press(1,[2]),[('one','3')])                      # one episode: as before
  self.assertEqual(press(0,None),[('season','Show',[1,2,3,4,5,6])])
  self.assertEqual(press(1,[0,2],handled=False),[('season','Show',[1,3]),('old',[1,3],{1:'Part 1',3:'Part 3'})])      # never fewer than were ticked
 def setup_runtime(self):
  from test_elementum_cloud import Route
  fixture=Route();fixture.setUp();self.addCleanup(fixture.doCleanups)
  props={}
  home=types.SimpleNamespace(getProperty=lambda k:props.get(k,''),setProperty=lambda k,v:props.update({k:v}),clearProperty=lambda k:props.pop(k,None))
  fixture.mods['xbmcgui'].Window=lambda ident:home;fixture.mods['xbmcgui'].ListItem=lambda label='',label2='':label+'\x1f'+label2
  return fixture,home,props
 def test_startup_wiring_never_runs_an_episode_check_on_the_main_thread(self):
  source=(shared_files.BOOT/'service.py').read_text(encoding='utf-8')
  self.assertIn('target=defer(30,episode_watch_runtime.run)',source);self.assertIn('setup_done.is_set',source)
 def test_queue_requires_request_result_not_just_a_source_pick(self):
  from test_elementum_cloud import Route
  fixture=Route();fixture.setUp();self.addCleanup(fixture.doCleanups)
  properties={'KodiIOS.AutoPick':json.dumps({'target':{'tmdb':'123','season':1,'episode':2},'request_id':'request','mode':0,'until':time.time()+600})}
  home=types.SimpleNamespace(getProperty=lambda k:properties.get(k,''),setProperty=lambda k,v:properties.update({k:v}),clearProperty=lambda k:properties.pop(k,None))
  fixture.mods['xbmcgui'].Window=lambda ident:home
  self.assertTrue(elementum_cloud.route(url(uri=magnet(),season='1',episode='2'),quiet=True,request_id='request'))
  self.assertEqual(fixture.jobs(),[]);fixture.dialog.select.assert_not_called()
  properties['KodiIOS.AutoPick.Result']=json.dumps({'request_id':'request','found':True,'name':'Show.S01E02.2160p.HDR'})
  self.assertTrue(elementum_cloud.route(url(uri=magnet(),season='1',episode='2'),quiet=True,request_id='request'))
  self.assertEqual(len(fixture.jobs()),1, repr(fixture.dialog.mock_calls));self.assertEqual(fixture.jobs()[0]['show_tmdb'],'123')
  self.assertTrue(json.loads(properties['KodiIOS.AutoPick.Queued'])['queued']);fixture.dialog.select.assert_not_called()
 def test_actual_download_selection_enrolls_the_show_and_tags_the_inflight_job(self):
  fixture,home,props=self.setup_runtime()
  props['KodiIOS.SeasonPick']=json.dumps({'show_tmdb':'123','season':1,'episode':2,'selection_name':'Show.S01E02.2160p.HDR',
                                       'time':time.time(),'quality':'4k'})
  elementum_cloud.route(url(uri=magnet(),season='1',episode='2'))
  self.assertIn('123',watch.load(fixture.tmp.name)['shows'], repr(fixture.dialog.mock_calls));self.assertEqual(fixture.jobs()[0]['show_tmdb'],'123')
 def test_runtime_catalog_picker_and_queue_work_together_without_dialogs(self):
  # The engine's way (Windows). A phone has no engine: the next test.
  import drivelibrary,library_scan,source_match
  spec=importlib.util.spec_from_file_location('episode_picker',ROOT/'migration/deck-picker/deck_picker.py')
  picker=importlib.util.module_from_spec(spec);spec.loader.exec_module(picker)
  fixture,home,props=self.setup_runtime();now=time.time();today=datetime.datetime.fromtimestamp(now,datetime.timezone.utc).date().isoformat()
  watch.register(fixture.tmp.name,'123','Show',1,1,{'quality':'4k','codec':'HEVC'},now-86400)
  details={'id':123,'name':'Show','first_air_date':'2026-10-01','seasons':[{'season_number':1,'air_date':'2026-10-01'}]}
  def api(request,timeout):
   import io
   return io.BytesIO(json.dumps({'episodes':[ep(2,today)]} if '/season/' in request.full_url else details).encode())
  def follow(request,**kwargs):
   self.assertIn('/show/123/season/1/episode/2/download',request)
   result=picker.run('Show S01E02',['4K (15 / 1) [2.00 GB] WEB H.265 - Source\nShow.S01E02.2160p.HDR\nicon.png'],
                    expect=source_match.expected('episode',['Show'],tmdb='123',season=1,episode=2))
   self.assertEqual(result,0)
   kwargs['route'](url(uri=magnet(),season='1',episode='2'))
  import p2p_switch
  with patch.object(p2p_switch,'windows',return_value=True),patch.object(runtime.urllib.request,'urlopen',side_effect=api),patch.object(source_match,'tmdb_key',return_value='synthetic'),\
       patch.object(drivelibrary,'client',return_value=(object(),'drive')),patch.object(library_scan,'remote_files',return_value=[]),\
       patch.dict(sys.modules,{'elementum_engine':types.SimpleNamespace(running=lambda:True,ensure_here=lambda:True),'ios_downloaded':types.SimpleNamespace(completed_copy=lambda *a,**k:None)}),\
       patch.object(elementum_download,'follow',side_effect=follow),patch.object(picker,'_home',return_value=home):
   count=runtime.pass_once(fixture.tmp.name,home,lambda:True,lambda *a,**k:None)
   self.assertEqual(count,1);self.assertEqual(len(fixture.jobs()),1)
   self.assertEqual(runtime.pass_once(fixture.tmp.name,home,lambda:True,lambda *a,**k:None),0)
  self.assertFalse(home.getProperty(watch.AUTO));fixture.dialog.select.assert_not_called();fixture.dialog.ok.assert_not_called()
 def test_a_phone_queues_the_new_episode_with_its_own_search_and_no_dialog(self):
  import debrid_pick,drivelibrary,library_scan,own_download,own_play,own_pipeline,p2p_switch,source_match
  fixture,home,props=self.setup_runtime();now=time.time();today=datetime.datetime.fromtimestamp(now,datetime.timezone.utc).date().isoformat()
  watch.register(fixture.tmp.name,'123','Show',1,1,{'quality':'4k','codec':'HEVC'},now-86400)
  details={'id':123,'name':'Show','first_air_date':'2026-10-01','seasons':[{'season_number':1,'air_date':'2026-10-01'}]}
  def api(request,timeout):
   import io
   return io.BytesIO(json.dumps({'episodes':[ep(2,today)]} if '/season/' in request.full_url else details).encode())
  asked=[];rows=[{'name':'Show.S01E02.2160p.WEB','torrent_hash':'a'*40,'quality':'4K'}]
  def survey(request,search,pool,**kwargs):
   asked.append((request.get('tmdb'),str(request.get('season')),str(request.get('episode'))));return rows,''
  engine=types.SimpleNamespace(running=lambda:self.fail('a phone has no engine'),ensure_here=lambda:self.fail('a phone has no engine'))
  with patch.object(p2p_switch,'windows',return_value=False),patch.object(runtime.urllib.request,'urlopen',side_effect=api),patch.object(source_match,'tmdb_key',return_value='synthetic'),\
       patch.object(drivelibrary,'client',return_value=(object(),'drive')),patch.object(library_scan,'remote_files',return_value=[]),\
       patch.dict(sys.modules,{'elementum_engine':engine,'ios_downloaded':types.SimpleNamespace(completed_copy=lambda *a,**k:None)}),\
       patch.object(elementum_download,'follow',side_effect=lambda *a,**k:self.fail('the engine was asked')),\
       patch.object(own_download,'_services',return_value=[types.SimpleNamespace(name='alldebrid')]),patch.object(own_download,'_destination',return_value='drive'),\
       patch.object(own_download,'survey',side_effect=survey),patch.object(own_download,'_notice',return_value=lambda *a:None),\
       patch.object(own_play,'tv_details',lambda *a,**k:{}),patch.object(own_play,'season_offset',lambda *a,**k:0):
   self.assertEqual(runtime.pass_once(fixture.tmp.name,home,lambda:True,lambda *a,**k:None),1)
   self.assertEqual(asked,[('123','1','2')]);jobs=fixture.jobs();self.assertEqual(len(jobs),1);self.assertEqual(jobs[0]['show_tmdb'],'123')
   self.assertEqual(runtime.pass_once(fixture.tmp.name,home,lambda:True,lambda *a,**k:None),0);self.assertEqual(len(fixture.jobs()),1)      # once, not again at the next look
  fixture.dialog.select.assert_not_called();fixture.dialog.ok.assert_not_called()
 def test_only_a_download_to_the_phone_itself_waits_for_wifi(self):
  import cache_tune,own_download
  for kind,where,waits in ((True,'pc',True),(False,'pc',False),(True,'drive',False),(True,'premiumize',False)):
   with patch.object(cache_tune,'on_mobile',return_value=kind),patch.object(own_download,'_destination',return_value=where):
    self.assertEqual(runtime.waits_for_wifi('p'),waits,(kind,where))
  with patch.object(cache_tune,'on_mobile',side_effect=OSError):self.assertFalse(runtime.waits_for_wifi('p'))
 def test_mobile_data_is_known_behind_a_vpn_and_on_an_ipv6_only_network(self):
  import cache_tune
  wifi,cell,v6,vpn=('en0','192.168.1.5'),('pdp_ip0','10.1.2.3'),('v4-rmnet_data1','192.0.0.4'),('utun4','10.8.0.2')
  near=[('en0','fe80::1'),('en0','169.254.9.9'),('awdl0','fe80::2'),('lo0','127.0.0.1')]
  for address,table,mobile in (('10.1.2.3',[cell],True),('192.0.0.4',[v6],True),('192.168.1.5',[wifi,cell],False),
    ('10.8.0.2',[vpn,cell]+near,True),('10.8.0.2',[('tun0','10.8.0.2'),v6,('wlan0','fe80::3')],True),('10.8.0.2',[vpn,cell,wifi],False),
    ('10.8.0.2',[('tun0','10.8.0.2'),v6,('wlan1','192.168.43.1')],True),('10.8.0.2',[('tun0','10.8.0.2'),v6,('wlan0','192.168.1.5'),('wlan1','192.168.43.1')],False),
    ('10.8.0.2',[('tun0','10.8.0.2'),('sipa_eth0','10.4.0.9')],True),('10.4.0.9',[('seth_lte0','10.4.0.9')],True),('10.8.0.2',[vpn],False),('10.0.0.1',[('eth0','10.0.0.1')],False),('',[],False)):
   self.assertEqual(cache_tune.on_mobile(address,table),mobile,(address,table))
  self.assertEqual((cache_tune.kind_of('v4-rmnet0'),cache_tune.kind_of('v4-wlan0')),('cellular','wifi'))
 def test_on_mobile_data_the_alert_comes_and_the_download_follows_on_wifi(self):
  import debrid_pick,drivelibrary,library_scan,own_download,p2p_switch,source_match
  fixture,home,props=self.setup_runtime();now=time.time();today=datetime.datetime.fromtimestamp(now,datetime.timezone.utc).date().isoformat()
  watch.register(fixture.tmp.name,'123','Show',1,1,{'quality':'4k','codec':'HEVC'},now-86400)
  def alert_on(state):state['shows']['123']['alert']=True
  watch.update(fixture.tmp.name,alert_on)
  details={'id':123,'name':'Show','first_air_date':'2026-10-01','seasons':[{'season_number':1,'air_date':'2026-10-01'}]}
  def api(request,timeout):
   import io
   return io.BytesIO(json.dumps({'episodes':[ep(2,today)]} if '/season/' in request.full_url else details).encode())
  asked=[];told=[]
  with patch.object(p2p_switch,'windows',return_value=False),patch.object(runtime.urllib.request,'urlopen',side_effect=api),patch.object(source_match,'tmdb_key',return_value='synthetic'),\
       patch.object(drivelibrary,'client',return_value=(object(),'drive')),patch.object(library_scan,'remote_files',return_value=[]),\
       patch.dict(sys.modules,{'ios_downloaded':types.SimpleNamespace(completed_copy=lambda *a,**k:None)}),patch.object(debrid_pick,'signed_in',return_value=True),\
       patch.object(runtime,'alert',lambda *a,**k:told.append(1)),patch.object(own_download,'quiet_one',side_effect=lambda *a,**k:asked.append(1) or True):
   with patch.object(runtime,'waits_for_wifi',return_value=True):self.assertEqual(runtime.pass_once(fixture.tmp.name,home,lambda:True,lambda *a,**k:None),0)
   self.assertEqual((len(asked),len(told)),(0,1));self.assertEqual(watch.sweep.last['unresolved'],1)
   def rested(state):state['shows']['123']['last_check']=0
   watch.update(fixture.tmp.name,rested)
   with patch.object(runtime,'waits_for_wifi',return_value=False):self.assertEqual(runtime.pass_once(fixture.tmp.name,home,lambda:True,lambda *a,**k:None),1)
   self.assertEqual((len(asked),len(told)),(1,1))
 def test_quiet_account_failure_does_not_interrupt_the_user(self):
  fixture,home,props=self.setup_runtime();fixture.addon.getSetting.return_value=''
  elementum_cloud.route(url(uri=magnet(),season='1',episode='2'),quiet=True,request_id='missing')
  self.assertEqual(fixture.jobs(),[]);fixture.dialog.ok.assert_not_called();fixture.dialog.select.assert_not_called()
 def test_expired_automatic_request_does_not_block_future_opening_checks(self):
  fixture,home,props=self.setup_runtime()
  props[watch.AUTO]=json.dumps({'until':100,'target':{'tmdb':'123','season':1,'episode':2}})
  self.assertIsNone(watch.active_request(home,now=101));self.assertNotIn(watch.AUTO,props)
 def test_late_results_are_suppressed_and_an_explicit_retry_can_clear_the_marker(self):
  fixture,home,props=self.setup_runtime();target={'tmdb':'123','season':1,'episode':2}
  watch.cancel_request(home,{'target':target},now=100)
  self.assertTrue(watch.canceled(home,target,now=101))
  self.assertFalse(watch.canceled(home,dict(target,episode=3),now=101))
  watch.canceled(home,target,now=102,clear=True)
  self.assertFalse(watch.canceled(home,target,now=103))
 def test_no_source_rows_in_an_automatic_search_never_open_the_manual_picker(self):
  spec=importlib.util.spec_from_file_location('empty_episode_picker',ROOT/'migration/deck-picker/deck_picker.py')
  picker=importlib.util.module_from_spec(spec);spec.loader.exec_module(picker)
  fixture,home,props=self.setup_runtime();target={'tmdb':'123','season':1,'episode':2}
  props[watch.AUTO]=json.dumps({'target':target,'request_id':'request','until':time.time()+600})
  with patch.object(picker,'_home',return_value=home):
   self.assertEqual(picker.run('Show S01E02',[],expect=dict(target,kind='episode')),-1)

import time
if __name__=='__main__':unittest.main()

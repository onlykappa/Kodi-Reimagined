"""Automatic retry on the other debrid service (stream resolve and Drive downloads) and TorBox downloads to Google Drive: debrid_pick.py.
Against controlled fakes; neither AllDebrid nor TorBox is contacted. What these tests cannot show (a real TorBox account, the phone) is listed in
the module's docstring."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re,sys,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'migration/bundled-bootstrap/resources/lib'));sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.dont_write_bytecode=True
import alldebrid as ad,debrid_account as da,debrid_drive,debrid_pick as dp,integrated_stream,source_contract as c,source_health as sh,torbox as tb,torbox_account as ta
from test_torbox import Service as FakeTorBox

class FakeAllDebrid:
 """The four calls debrid_drive and integrated_stream use. `fail` is raised by add."""
 def __init__(s,fail=None):s.fail=fail;s.calls=[]
 def add(s,h):
  s.calls.append(('add',h))
  if s.fail:raise s.fail
  return '900',True
 def status(s,i):s.calls.append(('status',i));return ad.READY,1.0,'ready'
 def files(s,i):s.calls.append(('files',i));return [('Movie.mkv',5,'https://alldebrid.example/link')]
 def unlock(s,l):s.calls.append(('unlock',l));return 'https://ad.cdn/f.mkv','Movie.mkv',5

def busy(kind='offline'):
 error=ad.Busy('x');error.kind=kind;return error
def tbusy(kind='offline'):
 error=tb.Busy('x');error.kind=kind;return error

def alldebrid_service(api,down=False):
 return dp.Service('debrid','AllDebrid',lambda:api,(ad.Problem,ad.Busy),da.outcome_for,lambda:down,da.unavailable)
def torbox_service(api,down=False):
 return dp.Service('torbox','TorBox',lambda:api,(tb.Problem,tb.Busy),ta.outcome_for,lambda:down,ta.unavailable)

class Attempt(unittest.TestCase):
 def test_a_service_that_is_down_hands_the_same_item_to_the_other_one(self):
  said=[];first=FakeAllDebrid(busy());second=FakeAllDebrid()
  service,result=dp.attempt([alldebrid_service(first),torbox_service(second)],lambda s:s.make().add('h'),said.append)
  self.assertEqual((service.name,result),('torbox',('900',True)));self.assertEqual(first.calls,[('add','h')]);self.assertEqual(second.calls,[('add','h')])
  self.assertIn('AllDebrid could not do this (offline)',said[0])
 def test_timeout_refused_and_a_refused_account_all_move_on(self):
  for error in (busy('timeout'),busy('refused'),ad.Problem('x','AUTH_BAD_APIKEY'),ad.Problem('x','MUST_BE_PREMIUM')):
   with self.subTest(error=error):
    service,_=dp.attempt([alldebrid_service(FakeAllDebrid(error)),torbox_service(FakeAllDebrid())],lambda s:s.make().add('h'));self.assertEqual(service.name,'torbox')
 def test_a_no_about_the_item_is_not_retried_elsewhere(self):
  second=FakeAllDebrid()
  for error in (ad.Problem('gone','MAGNET_INVALID_ID'),ad.Problem('bad','MAGNET_INVALID_URI'),ValueError('x')):
   with self.subTest(error=error),self.assertRaises(type(error)):dp.attempt([alldebrid_service(FakeAllDebrid(error)),torbox_service(second)],lambda s:s.make().add('h'))
  self.assertEqual(second.calls,[])
 def test_torbox_first_is_retried_on_alldebrid_the_same_way(self):
  service,_=dp.attempt([torbox_service(FakeAllDebrid(tbusy('refused'))),alldebrid_service(FakeAllDebrid())],lambda s:s.make().add('h'));self.assertEqual(service.name,'debrid')
 def test_when_every_service_fails_the_last_error_is_raised_and_nobody_signed_in_is_a_typed_outcome(self):
  with self.assertRaises(tb.Busy):dp.attempt([alldebrid_service(FakeAllDebrid(busy())),torbox_service(FakeAllDebrid(tbusy()))],lambda s:s.make().add('h'))
  with self.assertRaises(c.Outcome) as raised:dp.attempt([],lambda s:None)
  self.assertEqual(raised.exception.kind,c.ACCOUNT_REQUIRED)
 def test_an_unavailable_service_is_tried_last_never_dropped(self):
  names=lambda pool:[s.name for s in dp.ordered(pool)]
  self.assertEqual(names([alldebrid_service(None,down=True),torbox_service(None)]),['torbox','debrid'])
  self.assertEqual(names([alldebrid_service(None,down=True),torbox_service(None,down=True)]),['debrid','torbox'])
  first,second=FakeAllDebrid(),FakeAllDebrid()
  service,_=dp.attempt([alldebrid_service(first,down=True),torbox_service(second)],lambda s:s.make().add('h'));self.assertEqual((service.name,first.calls),('torbox',[]))

class Health(unittest.TestCase):
 def test_unavailable_comes_from_each_services_own_health_record_and_usable_needs_one_that_is_not(self):
  now=[1000.0];health=sh.Health('',lambda:now[0])
  with patch.object(dp,'services',lambda *a,**k:[alldebrid_service(None),torbox_service(None)]):
   self.assertTrue(dp.usable(health=health))
   for _ in range(3):ta.record(health,tbusy())
   self.assertTrue(ta.unavailable(health,now[0]));self.assertTrue(dp.usable(health=health),'AllDebrid still counts')
   for _ in range(3):da.record(health,busy())
   self.assertFalse(dp.usable(health=health),'both cooling down: peers may be offered')
   self.assertTrue(dp.usable(health=None),'no news is not unavailable')
 def test_nobody_signed_in_is_not_usable(self):
  with patch.object(dp,'services',lambda *a,**k:[]):self.assertFalse(dp.usable());self.assertFalse(dp.signed_in())
 def test_a_signed_in_torbox_alone_counts_as_signed_in(self):
  import debrid_token,torbox_token
  with patch.object(debrid_token,'has',return_value=False),patch.object(torbox_token,'has',return_value=True):
   self.assertTrue(dp.signed_in());self.assertEqual([s.name for s in dp.services(keys=False)],['torbox'])
  with patch.object(debrid_token,'has',return_value=False),patch.object(torbox_token,'has',return_value=False):self.assertFalse(dp.signed_in())
 def test_services_are_ordered_alldebrid_then_torbox(self):
  self.assertEqual([s.name for s in dp.services(alldebrid_token='a',torbox_key='b')],['debrid','torbox'])
  self.assertEqual([s.name for s in dp.services(alldebrid_token='',torbox_key='b')],['torbox'])

class TorBoxShape(unittest.TestCase):
 def api(self,fake=None):return dp.TorBoxApi(tb.TorBox('K',fake or FakeTorBox()))
 def test_the_four_calls_have_the_shape_debrid_drive_expects(self):
  api=self.api()
  self.assertEqual(api.add('a'*40),('77',True))
  self.assertEqual(api.status('77'),(ad.READY,1.0,'cached'))
  files=api.files('77');self.assertEqual(files,[('Movie.mkv',5,'tb:77:0')])
  self.assertEqual(api.unlock('tb:77:0'),('https://cdn.example/f.mkv','Movie.mkv',5))
  self.assertEqual(ad.pick(files,'movie')[0][2],'tb:77:0')
 def test_a_restarted_app_can_unlock_a_saved_link_with_the_same_name_and_size(self):
  first=self.api().unlock('tb:77:0');self.assertEqual(self.api().unlock('tb:77:0'),first)
 def test_a_torrent_not_listed_yet_is_not_ready_rather_than_an_error(self):
  class Late(FakeTorBox):
   def __call__(s,method,url,data=None,headers=None):
    if url.split('?')[0].endswith('/torrents/mylist'):
     from test_torbox import reply;return reply(None,'ITEM_NOT_FOUND')
    return FakeTorBox.__call__(s,method,url,data,headers)
  self.assertEqual(self.api(Late()).add('a'*40),('77',False))

class Drive(unittest.TestCase):
 def pool(self,ad_api,tb_api,down=False):return dp.Pooled([alldebrid_service(ad_api,down),torbox_service(tb_api)])
 def test_a_download_goes_to_alldebrid_when_it_works_and_ids_stay_bare(self):
  api=FakeAllDebrid();pool=self.pool(api,self.fresh())
  self.assertEqual(pool.add('h'),('900',True));self.assertEqual(pool.label,'AllDebrid')
  self.assertEqual(pool.status('900')[0],ad.READY);self.assertEqual(pool.unlock('https://alldebrid.example/link')[1],'Movie.mkv')
 def fresh(self):return dp.TorBoxApi(tb.TorBox('K',FakeTorBox()))
 def test_with_alldebrid_down_the_download_runs_through_torbox_and_follows_the_tag(self):
  said=[];pool=dp.Pooled([alldebrid_service(FakeAllDebrid(busy())),torbox_service(self.fresh())],said.append)
  ident,ready=pool.add('a'*40);self.assertEqual((ident,ready,pool.label),('tb:77',True,'TorBox'));self.assertTrue(said)
  self.assertEqual(pool.status(ident)[0],ad.READY)
  chosen=ad.pick(pool.files(ident),'movie');self.assertEqual(chosen[0][2],'tb:77:0')
  self.assertEqual(pool.unlock(chosen[0][2]),('https://cdn.example/f.mkv','Movie.mkv',5))
 def test_a_service_that_is_unavailable_is_skipped_while_the_other_is_healthy(self):
  first=FakeAllDebrid();pool=self.pool(first,self.fresh(),down=True)
  self.assertEqual(pool.add('a'*40)[0],'tb:77');self.assertEqual(first.calls,[])
 def test_a_job_saved_before_torbox_existed_still_goes_to_alldebrid(self):
  api=FakeAllDebrid();pool=dp.Pooled([torbox_service(self.fresh()),alldebrid_service(api)])
  pool.status('123');self.assertEqual(api.calls,[('status','123')])
 def test_torbox_only_account_downloads_through_torbox(self):
  self.assertEqual(dp.Pooled([torbox_service(self.fresh())]).add('a'*40)[0],'tb:77')
 def test_torboxs_own_no_becomes_the_problem_the_queue_ends_a_job_with(self):
  class Refuses(FakeTorBox):
   def __call__(s,method,url,data=None,headers=None):
    from test_torbox import reply
    return reply(None,'MONTHLY_LIMIT') if url.split('?')[0].endswith('/torrents/createtorrent') else FakeTorBox.__call__(s,method,url,data,headers)
  api=dp.TorBoxApi(tb.TorBox('K',Refuses()))
  with self.assertRaises(ad.Problem) as raised:dp.Pooled([torbox_service(api)]).add('a'*40)
  self.assertEqual(raised.exception.code,'MONTHLY_LIMIT')
 def test_both_down_ends_in_a_wait_not_a_failure(self):
  with self.assertRaises(RuntimeError):dp.Pooled([alldebrid_service(FakeAllDebrid(busy())),torbox_service(FakeAllDebrid(tbusy()))]).add('h')   # Busy is a RuntimeError: debrid_drive retries later
 def test_a_job_on_a_service_that_was_signed_out_says_so(self):
  with self.assertRaises(ad.Problem) as raised:dp.Pooled([alldebrid_service(FakeAllDebrid())]).status('tb:77')
  self.assertIn('TorBox',str(raised.exception))
 def test_the_queue_names_the_service_that_holds_a_job(self):
  self.assertEqual((debrid_drive.service_of({'magnet':'tb:77'}),debrid_drive.service_of({'magnet':'900'}),debrid_drive.service_of({})),('TorBox','AllDebrid','AllDebrid'))

class Stream(unittest.TestCase):
 request={'media_type':'movie'}
 def resolve(self,pool,**kw):
  import backup_playback,provider_fallback
  with patch.object(provider_fallback,'verified',return_value=[1]),patch.object(backup_playback,'verify_torrent',return_value='a'*40):
   return integrated_stream.resolve({'provider':'p'},self.request,'',pool=pool,sleep=lambda s:None,**kw)
 def test_a_stream_resolves_on_torbox_when_alldebrid_is_down(self):
  said=[];url=self.resolve([alldebrid_service(FakeAllDebrid(busy())),torbox_service(dp.TorBoxApi(tb.TorBox('K',FakeTorBox())))],log=said.append)
  self.assertEqual(url,'https://cdn.example/f.mkv');self.assertTrue(said)
 def test_a_stream_stays_on_alldebrid_when_it_works(self):
  other=FakeAllDebrid();self.assertEqual(self.resolve([alldebrid_service(FakeAllDebrid()),torbox_service(other)]),'https://ad.cdn/f.mkv');self.assertEqual(other.calls,[])
 def test_a_torrent_the_service_could_not_fetch_is_not_sent_to_the_other_one(self):
  class Failed(FakeAllDebrid):
   def add(s,h):return '1',False
   def status(s,i):return ad.FAILED,0.0,'error'
  other=FakeAllDebrid()
  with self.assertRaises(RuntimeError):self.resolve([alldebrid_service(Failed()),torbox_service(other)])
  self.assertEqual(other.calls,[])
 def test_an_uncached_fetch_is_logged_with_its_progress(self):
  class Slow(FakeAllDebrid):
   n=0
   last_magnet={'seeders':7,'downloadSpeed':2*1048576}
   def add(s,h):return '5',False
   def status(s,i):
    s.n+=1;return (ad.READY,1.0,'Ready') if s.n>3 else (1,s.n*.2,'Downloading')
  said=[];self.resolve(None,api=Slow(),log=said.append)
  text='\n'.join(said)
  self.assertIn('not stored',text);self.assertIn('status=Downloading 20%',text);self.assertIn('seeders=7',text);self.assertIn('speed=2.0 MB/s',text);self.assertIn('ready',said[-1])
 def test_a_fetch_that_stops_says_why(self):
  class Stuck(FakeAllDebrid):
   def add(s,h):return '5',False
   def status(s,i):return 1,0.0,'Downloading'
  said=[];ticks=iter(range(0,1000))
  with self.assertRaises(TimeoutError):self.resolve(None,api=Stuck(),log=said.append,clock=lambda:next(ticks),timeout=5)
  self.assertIn('stopped: TimeoutError',said[-1])
 def test_a_kick_only_adds_and_never_waits(self):
  import backup_playback,provider_fallback
  class Fetching(FakeAllDebrid):
   def add(s,h):s.calls.append(('add',h));return '7',False
  api=Fetching();said=[]
  with patch.object(provider_fallback,'verified',return_value=[1]),patch.object(backup_playback,'verify_torrent',return_value='b'*40):
   self.assertTrue(integrated_stream.kick({'provider':'p','site':'knaben','quality':'1080p','seeders':9},self.request,'',pool=[alldebrid_service(api)],log=said.append))
  self.assertEqual(api.calls,[('add','b'*40)]);self.assertIn('not stored',said[0])
 def test_a_probe_reads_the_services_own_stored_answer(self):
  import backup_playback,provider_fallback
  class Fetching(FakeAllDebrid):
   def add(s,h):s.calls.append(('add',h));return '7',False
  with patch.object(provider_fallback,'verified',return_value=[1]),patch.object(backup_playback,'verify_torrent',return_value='b'*40):
   row={'provider':'p','site':'zilean','quality':'1080p','seeders':2}
   stored,fetching=FakeAllDebrid(),Fetching()
   self.assertIs(integrated_stream.probe(row,self.request,'',pool=[alldebrid_service(stored)]),True)
   self.assertIs(integrated_stream.probe(row,self.request,'',pool=[alldebrid_service(fetching)]),False)
   self.assertIsNone(integrated_stream.probe(row,self.request,'',pool=[]))
  self.assertEqual(stored.calls,[('add','b'*40)])     # only an add: no waiting, no status, no unlock
  with patch.object(provider_fallback,'verified',return_value=[]):self.assertIsNone(integrated_stream.probe({'provider':'p'},self.request,'',pool=[alldebrid_service(FakeAllDebrid())]))
 def test_the_old_single_api_call_still_works(self):
  self.assertEqual(self.resolve(None,api=FakeAllDebrid()),'https://ad.cdn/f.mkv')

class Wiring(unittest.TestCase):
 def test_every_caller_goes_through_debrid_pick(self):
  lib=ROOT/'migration/bundled-bootstrap/resources/lib';service=(ROOT/'migration/bundled-bootstrap/service.py').read_text()
  self.assertIn('debrid_pick.drive_api(profile',service);self.assertNotIn('alldebrid.AllDebrid(token,observe',service)
  for name in ('provider_fallback.py','provider_fallback_hooks.py','direct_stream.py','elementum_cloud.py'):self.assertIn('debrid_pick',(lib/name).read_text(),name)
  self.assertIn('debrid_pick',(lib/'integrated_stream.py').read_text())
 def test_the_workflow_runs_this_test(self):
  self.assertIn('python3 -B scripts/test_debrid_backup.py',(ROOT/'.github/workflows/import-review.yml').read_text())

if __name__=='__main__':unittest.main()

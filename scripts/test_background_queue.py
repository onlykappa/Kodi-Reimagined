"""Execute the service's real scheduling loop against isolated queue/control files."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import os,time,ast,io,json,sys,tempfile,types,unittest
from pathlib import Path
from unittest.mock import patch
import shared_files
ROOT=Path(__file__).resolve().parents[1];LIB=shared_files.LIB
sys.path.insert(0,str(LIB))
import prepare_downloads as prep,preparation_runtime as runtime,transfer_control as control,driveupload,diagnostics,work_state

class Scheduling(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.profile=Path(self.tmp.name)
  self.state={'jobs':{'one':{'source':{'id':'one','name':'Sample.mkv'},'status':'waiting','retry_after':0}}}
  prep.save(self.profile,self.state)
 def queue(self):
  q=prep.Queue(self.profile,object(),object());q.scan=lambda *a,**k:None
  return q
 def service_pass(self,q,uploads=False,signed_in=True):
  tree=ast.parse((shared_files.BOOT/'service.py').read_text())
  fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='drive_uploads')
  loop=next(n for n in fn.body if isinstance(n,ast.While))
  calls=[];waits=[];logs=[]
  def wait(delay):waits.append(delay);return len(waits)>1
  def process(keep):self.assertTrue(keep());calls.append('started');return False
  q.process_one=process
  addon=types.SimpleNamespace(getSetting=lambda key:'',getSettingBool=lambda key:True)
  mods={'xbmcaddon':types.SimpleNamespace(Addon=lambda *a:addon)}
  env=dict(tick=[0.0,0],os=types.SimpleNamespace(name='posix',path=os.path),windows_listed=[0.0],t=lambda text:text,preparation_queue=types.SimpleNamespace(why=None),profile=self.profile,root=str(self.profile/'phone'),state=str(self.profile/'uploads.json'),
           delay=5,last_schedule=None,preparation=q,monitor=types.SimpleNamespace(waitForAbort=wait,abortRequested=lambda:False),
           accounts=types.SimpleNamespace(get_accounts=lambda:{'test':{}} if signed_in else {}),idle=lambda:True,scan_gate=types.SimpleNamespace(ok=lambda:True),log=logs.append,drive=object(),
           xbmcgui=types.SimpleNamespace(Window=lambda n:types.SimpleNamespace(getProperty=lambda k:'',setProperty=lambda k,v:None)),xbmc=types.SimpleNamespace(getCondVisibility=lambda c:False,log=lambda *a:None,LOGINFO=1,LOGWARNING=2,Player=lambda:types.SimpleNamespace(isPlaying=lambda:False)),upload_note=[''],time=time,
           xbmcaddon=mods['xbmcaddon'],xbmcvfs=types.SimpleNamespace(translatePath=lambda p:''),
           urllib=__import__('urllib'),json=json,driveupload=driveupload,prepare_downloads=prep,transfer_control=control,
           diagnostics=diagnostics,work_state=work_state,drive_uploads=types.SimpleNamespace(told_signed_out=False),notices=types.SimpleNamespace(add=lambda *a:None))
  def upload(*args,**kwargs):
   self.assertTrue(args[4]());calls.append('uploaded');return 1
  pending=[{'path':'synthetic'}] if uploads else []
  with patch.dict(sys.modules,mods),patch('urllib.request.urlopen',return_value=io.BytesIO(b'[]')),\
       patch.object(driveupload,'pending',return_value=pending),patch.object(driveupload,'run_once',side_effect=upload):
   exec(compile(ast.Module(body=[loop],type_ignores=[]),'service-scheduling','exec'),env)
  return calls,waits,logs
 def loop_over_torrents(self,rows,home,playing=lambda:False,turns=3,each=lambda n:None):
  """The service's own loop, `turns` passes, with these torrents in the engine -> the ids it removed."""
  import p2p_engine_rest
  tree=ast.parse((shared_files.BOOT/'service.py').read_text(encoding='utf-8'))
  fn=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='drive_uploads')
  loop=next(n for n in fn.body if isinstance(n,ast.While));waits=[];gone=[]
  def wait(delay):waits.append(delay);each(len(waits));return len(waits)>turns
  addon=types.SimpleNamespace(getSetting=lambda key:'',getSettingBool=lambda key:False)
  xbmc=types.SimpleNamespace(getCondVisibility=lambda c:playing() if c=='Player.HasMedia' else False,log=lambda *a:None,LOGINFO=1,LOGWARNING=2)
  env=dict(tick=[0.0,0],os=types.SimpleNamespace(name='posix',path=os.path),windows_listed=[0.0],t=lambda text:text,preparation_queue=types.SimpleNamespace(why=None),profile=self.profile,root=str(self.profile/'phone'),
           state=str(self.profile/'uploads.json'),delay=5,last_schedule=None,preparation=self.queue(),monitor=types.SimpleNamespace(waitForAbort=wait,abortRequested=lambda:False),
           accounts=types.SimpleNamespace(get_accounts=lambda:{'test':{}}),idle=lambda:True,scan_gate=types.SimpleNamespace(ok=lambda:True),log=lambda text:None,drive=object(),
           xbmcgui=types.SimpleNamespace(Window=lambda n:home),xbmc=xbmc,xbmcaddon=types.SimpleNamespace(Addon=lambda *a:addon),xbmcvfs=types.SimpleNamespace(translatePath=lambda p:''),time=time,
           urllib=__import__('urllib'),json=json,driveupload=driveupload,prepare_downloads=prep,transfer_control=control,diagnostics=diagnostics,work_state=work_state,
           drive_uploads=types.SimpleNamespace(told_signed_out=False),notices=types.SimpleNamespace(add=lambda *a:None))
  def forget(h,log=None):gone.append(h);rows[:]=[r for r in rows if r['id']!=h];return True
  want=types.SimpleNamespace(off=lambda:False)
  with patch.dict(sys.modules,{'engine_want':want}),patch('urllib.request.urlopen',side_effect=lambda *a,**k:io.BytesIO(json.dumps(rows).encode())),patch.object(p2p_engine_rest,'forget',forget),\
       patch.object(driveupload,'pending',return_value=[]),patch.object(driveupload,'seeding_pending',return_value=[]):
   exec(compile(ast.Module(body=[loop],type_ignores=[]),'service-scheduling','exec'),env)
  self.assertEqual(len(waits),turns+1)
  return gone

 def test_a_p2p_film_that_is_starting_is_not_cleaned_away(self):
  """Laptop, 2026-12-31 20:07:07: signed in to Drive, a film at 69 % of its first part was removed by this loop, and the card said that no version started."""
  import p2p_streams
  folder=str(self.profile/'addon_data/service.kodi.ios.bootstrap');h='ab'*20
  class Home(dict):
   def getProperty(self,name):return self.get(name,'')
   def setProperty(self,name,value):self[name]=value
  now=time.time();home=Home({'KodiIOS.P2PBeat':'%.3f'%now,'KodiIOS.P2PNoted.'+h:'%.6f a1b2c3'%(now-20)})
  rows=[{'id':h,'progress':12.0}];p2p_streams.note(folder,h)
  self.assertEqual(self.loop_over_torrents(rows,home),[])
  home['KodiIOS.P2PBeat']='%.3f'%(now-100)      # the card is gone, the picture is not there yet
  self.assertEqual(self.loop_over_torrents(rows,home),[])
  home['KodiIOS.P2PBeat']='%.3f'%(now-4000);home['KodiIOS.P2PNoted.'+h]='%.6f a1b2c3'%(now-4000)
  self.assertEqual(self.loop_over_torrents(rows,home,playing=lambda:True),[])      # it plays, or is paused
  self.assertEqual(self.loop_over_torrents(rows,home),[h])      # ended, and its own end did not remove it
  self.assertEqual(p2p_streams.hashes(folder),set())
  rows[:]=[{'id':h,'progress':12.0}];p2p_streams.note(folder,h)
  self.assertEqual(self.loop_over_torrents(rows,Home()),[h])      # Kodi was started again: a note of the session before
  rows[:]=[{'id':h,'progress':12.0}];p2p_streams.note(folder,h)
  self.assertEqual(self.loop_over_torrents(rows,Home({'KodiIOS.P2PBeat':'%.3f'%now})),[])      # an old one waits while another film starts
  with patch.object(p2p_streams,'theirs',lambda *a:True):self.assertEqual(self.loop_over_torrents(rows,Home()),[])      # a download

 def test_the_service_that_takes_downloads_over_leaves_a_stream_alone(self):
  """The other look of the same 20 seconds: with AllDebrid or TorBox and Drive, unfinished torrents go to the service and leave the engine."""
  text=(shared_files.BOOT/'service.py').read_text(encoding='utf-8')
  at=text.index('debrid_drive.adopt(');line=text[text.rindex('\n',0,at):text.index('\n',at)]
  self.assertIn('adopt(profile,_others,',line);self.assertIn('p2p_streams.starting(',line)

 def test_idle_eligible_conversion_starts_automatically(self):
  calls,waits,logs=self.service_pass(self.queue());self.assertEqual(calls,['started']);self.assertEqual(waits,[5,20])
  self.assertTrue(any('"reason":"ready"' in line for line in logs))
 def test_idle_upload_runs_then_the_existing_conversion_starts(self):
  calls,_,_=self.service_pass(self.queue(),uploads=True)
  self.assertEqual(calls,['uploaded','started'])
 def test_missing_account_explains_idle_work_without_touching_the_queue(self):
  calls,_,logs=self.service_pass(self.queue(),signed_in=False)
  self.assertEqual(calls,[]);self.assertTrue(any('drive_account_missing' in line for line in logs))
 def test_a_busy_upload_lock_is_reported_and_retried_automatically(self):
  with driveupload.transfer_lock(str(prep.location(self.profile).parent)):
   calls,waits,logs=self.service_pass(self.queue())
  self.assertEqual(calls,[]);self.assertEqual(waits,[5,20])
  self.assertTrue(any('transfer_lock_busy' in line for line in logs))
 def test_saved_pause_without_an_explicit_start_is_respected_and_logged(self):
  control.set_paused(self.profile,'conv',True)
  calls,_,logs=self.service_pass(self.queue());self.assertEqual(calls,[])
  self.assertTrue(any('"reason":"owner_paused"' in line for line in logs))
 def test_old_pending_start_is_read_before_the_pause_skip(self):
  control.set_paused(self.profile,'conv',True)
  path=prep.location(self.profile).parent/prep.REQUESTS
  path.write_text(json.dumps([{'id':'one','action':'now'}]))
  q=self.queue();calls,waits,_=self.service_pass(q)
  self.assertEqual(calls,['started']);self.assertFalse(control.paused(self.profile,'conv'))
  self.assertEqual(prep.pending_requests(self.profile),[]);self.assertGreater(q.state['jobs']['one']['priority'],0)
 def test_new_start_resumes_immediately_without_unpausing_uploads(self):
  control.set_paused(self.profile,'conv',True);control.set_paused(self.profile,'up',True)
  prep.request(self.profile,'now','one')
  self.assertFalse(control.paused(self.profile,'conv'));self.assertTrue(control.paused(self.profile,'up'))
 def test_reorder_or_missing_or_blocked_start_does_not_clear_owner_pause(self):
  for action,ident in [('next','one'),('now','missing'),('up','one')]:
   control.set_paused(self.profile,'conv',True);prep.request(self.profile,action,ident)
   self.assertTrue(control.paused(self.profile,'conv'))
  self.state['jobs']['one']['blocked']=True;prep.save(self.profile,self.state)
  prep.request(self.profile,'now','one');self.assertTrue(control.paused(self.profile,'conv'))
 def test_schedule_distinguishes_retry_and_completed_work(self):
  self.state['jobs']['one']['retry_after']=200
  self.assertEqual(runtime.schedule(self.state,now=100)['reason'],'retry_wait')
  self.state['jobs']['one']['status']='done'
  self.assertEqual(runtime.schedule(self.state,now=100)['reason'],'no_jobs')
 def test_diagnostics_include_only_control_flags_and_request_count(self):
  control.set_paused(self.profile,'conv',True)
  path=prep.location(self.profile).parent/prep.REQUESTS;path.write_text(json.dumps([{'id':'private-file-id','action':'now'}]))
  result=diagnostics.snapshot(self.profile)
  self.assertTrue(result['controls']['conversion_paused']);self.assertEqual(result['controls']['preparation_requests'],1)
  self.assertNotIn('private-file-id',json.dumps(result))
if __name__=='__main__':unittest.main()

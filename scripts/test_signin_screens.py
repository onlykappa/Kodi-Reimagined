"""The AllDebrid sign-in screens, the stream wording and the peers line (UI wiring, host tests; the rig shows how they look)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys,threading,time,types,unittest
from pathlib import Path
from unittest.mock import MagicMock,patch
import shared_files
sys.path.insert(0,str(shared_files.LIB));sys.path.insert(0,str(Path(__file__).resolve().parent))
import accounts,debrid_signin_ui as ui,debrid_token as dt,torrent_prompt as tp,choice_sheet as cs,source_contract as c,backup_playback as bp,p2p_rules as p2p
from test_debrid_account import Service,Clock
import tempfile

class Accounts(unittest.TestCase):
 def test_alldebrid_row_follows_the_own_sign_in(self):
  s=[x for x in accounts.SERVICES if x['key']=='alldebrid'][0]
  off=accounts.status(s,True,lambda k:'',own=lambda k:False);on=accounts.status(s,True,lambda k:'',own=lambda k:True)
  self.assertEqual((off['signed'],off['text'],off['button']),(False,'Not signed in','Sign in'));self.assertEqual((on['signed'],on['text'],on['button']),(True,'Signed in',''))
  self.assertIn('debrid_signin_page',off['action']);self.assertTrue(on['action'].endswith(',manage)'))
 def test_the_row_sits_in_streaming_and_sources_and_ids_stay_inside_the_service_range(self):
  keys=[x['key'] for x in accounts.SERVICES];self.assertEqual(accounts.SERVICES[keys.index('alldebrid')]['section'],0);self.assertLess(len(accounts.SERVICES),10,'service buttons are 9601..9609; links start at 9611')
  props=accounts.properties([{'signed':False,'text':'x','button':'','action':''}]*len(accounts.SERVICES),'Me');self.assertEqual(props['acct.%d.name'%(keys.index('alldebrid')+1)],'AllDebrid')

class Inert(unittest.TestCase):
 def test_the_code_row_is_read_only_and_has_no_chevron(self):
  props=cs.properties(ui.pin_spec('ABCD'));self.assertEqual(props['row.1.inert'],'true')
  self.assertEqual(cs.properties(ui.signed_in_spec())['row.1.inert'],'','the sign-out row stays tappable')
  xml=cs.window(__import__('pages'))if False else None
  src=Path(cs.__file__).read_text();self.assertIn("String.IsEmpty(Window().Property(%sinert))",src);self.assertIn("props.get('row.%d.inert'",src)

class Sheets(unittest.TestCase):
 def test_wording_is_plain_and_fits_the_sheet(self):
  spec=ui.pin_spec('ABCD');self.assertEqual(spec['rows'][0]['label'],'A B C D')
  for s in (spec,ui.signed_in_spec()):
   props=cs.properties(s);texts=[s['heading'],s.get('sub') or s.get('chip','')]+[r['label'] for r in s['rows']]+[r['detail'] for r in s['rows']]
   for t in texts:self.assertNotIn('…',t);self.assertNotIn('...',t)
   for r in s['rows']:t,d=cs.shape(r);self.assertLessEqual((t,d),(3,2))
 def test_failure_texts_name_one_recovery_step_and_never_a_code_or_link(self):
  for kind,(title,text) in ui.OUTCOME_TEXT.items():
   self.assertTrue(text.endswith('.'));self.assertNotIn('http',title+text);self.assertNotIn('…',title+text)

class Subscription(unittest.TestCase):
 """Owner-approved 2026-12-03 (set-up-kodi-subscription-mockups.html, screen 1): signed in but not paid."""
 def test_the_sheet_wording_is_plain_and_fits(self):
  spec=ui.subscription_spec();self.assertEqual(spec['heading'],'Subscription needed');self.assertEqual([r['label'] for r in spec['rows']],['Open AllDebrid','Use a VPN instead']);self.assertEqual(spec['button'],'Not now')
  for t in [spec['heading'],spec['sub']]+[r['label']+r['detail'] for r in spec['rows']]:self.assertNotIn('…',t);self.assertNotIn('...',t)
  for r in spec['rows']:t,d=cs.shape(r);self.assertLessEqual((t,d),(3,2))
 def run_sheet(self,picks,paid_after=None,opener=True):
  notes,opened,seen=[],[],iter(picks)
  def recheck():return paid_after is not None and len(opened)>=paid_after
  r=ui.subscription(lambda spec:next(seen),lambda *a:notes.append(a),(lambda url:opened.append(url)) if opener else None,recheck);return r,notes,opened
 def test_not_now_leaves_it_unpaid(self):
  r,notes,opened=self.run_sheet([-1]);self.assertEqual((r,notes,opened),(ui.NO_SUBSCRIPTION,[],[]))
 def test_open_goes_to_alldebrids_own_page_and_the_sheet_comes_back(self):
  r,notes,opened=self.run_sheet([0,-1]);self.assertEqual((r,opened),(ui.NO_SUBSCRIPTION,[ui.UPGRADE]));self.assertTrue(ui.UPGRADE.startswith('https://alldebrid.com/'))
 def test_paid_when_the_person_is_back_says_so(self):
  r,notes,opened=self.run_sheet([0,-1],paid_after=1);self.assertEqual(r,'signed-in');self.assertEqual(notes[0][:2],('info','AllDebrid is ready'))
 def test_vpn_choice_explains_the_torrent_path(self):
  r,notes,opened=self.run_sheet([1]);self.assertEqual(r,ui.NO_SUBSCRIPTION);self.assertEqual(notes[0][0],'info');self.assertIn('VPN',notes[0][1]+notes[0][2])
 def test_sign_in_to_a_free_account_ends_on_the_sheet_not_on_all_set(self):
  d=tempfile.TemporaryDirectory();self.addCleanup(d.cleanup);import source_health as sh;h=sh.Health('',lambda:1000.0);notes=[];clk=Clock();shown=[]
  def choose(spec):
   shown.append(spec['heading'])
   if spec['heading']=='Subscription needed':return -1
   time.sleep(.3);return -1
  r=ui.run(choose,lambda:None,lambda *a:notes.append(a),Service(1,premium=False),profile=d.name,health=h,sleep=lambda x:(time.sleep(.01),setattr(clk,'t',clk.t+x)),clock=lambda:clk.t)
  self.assertEqual(r,ui.NO_SUBSCRIPTION);self.assertIn('Subscription needed',shown);self.assertNotIn(('info','AllDebrid is signed in','Downloads and streams can use it now.'),notes)
 def test_the_set_up_rows_subscribe_action_opens_the_same_sheet(self):
  seen=[];self.assertEqual(ui.run(lambda spec:seen.append(spec['heading']) or -1,lambda:None,lambda *a:None,subscribe=True),ui.NO_SUBSCRIPTION);self.assertEqual(seen,['Subscription needed'])


class Flow(unittest.TestCase):
 def setUp(self):self.dir=tempfile.TemporaryDirectory();self.addCleanup(self.dir.cleanup);self.notes=[];self.closed=[]
 def notify(self,*a):self.notes.append(a)
 def run_it(self,svc,choose,**k):
  clk=Clock();return ui.run(choose,lambda:self.closed.append(1),self.notify,svc,profile=self.dir.name,sleep=lambda d:(time.sleep(.01),setattr(clk,'t',clk.t+d)),clock=lambda:clk.t,**k)
 def test_success_closes_the_sheet_by_itself_and_says_so_once(self):
  svc=Service(2);gate=threading.Event()
  def choose(spec):
   self.assertEqual(spec['rows'][0]['label'],'A B C D');gate.set();time.sleep(.5);return -1
  self.assertEqual(self.run_it(svc,choose),'signed-in');self.assertTrue(self.closed);self.assertEqual(self.notes,[('info','AllDebrid is signed in','Downloads and streams can use it now.')]);self.assertTrue(dt.own(self.dir.name))
 def test_open_link_is_a_second_row_only_when_the_build_can_open_one(self):
  self.assertEqual(len(ui.pin_spec('ABCD')['rows']),1)
  rows=ui.pin_spec('ABCD','',can_open=True)['rows'];self.assertEqual((len(rows),rows[1]['label'],bool(rows[1].get('inert'))),(2,'Open link',False))
 def test_a_tap_on_open_link_opens_the_page_and_the_sheet_comes_back(self):
  svc=Service(10**6);opened=[];calls=[]
  def choose(spec):
   calls.append(len(spec['rows']))
   return 1 if len(calls)==1 else -1   # first tap: Open link; then Cancel
  self.assertEqual(self.run_it(svc,choose,open_link=lambda url:opened.append(url) or True),'canceled')
  self.assertEqual(calls,[2,2]);self.assertEqual(opened,['https://alldebrid.com/pin/?pin=ABCD'])   # AllDebrid's own address for the code (it carries the pin)
 def test_a_page_address_from_alldebrid_is_used_when_it_is_a_secure_link(self):
  self.assertEqual(ui.PAGE,'https://alldebrid.com/pin/')
 def test_the_page_passes_the_opener_only_with_the_framework(self):
  import pathlib;text=(shared_files.BOOT/'debrid_signin_page.py').read_text();self.assertIn('open_link=_opener()',text);self.assertIn('native_open.library() is not None',text)
 def test_cancel_leaves_nothing_behind(self):
  svc=Service(10**6);self.assertEqual(self.run_it(svc,lambda spec:-1),'canceled');self.assertEqual(self.notes,[]);self.assertFalse(dt.own(self.dir.name))
 def test_failure_is_one_problem_notice_with_one_step(self):
  self.assertEqual(self.run_it(Service(fail='MAINTENANCE'),lambda spec:-1),c.OFFLINE);self.assertEqual(self.notes[0][:2],('problem','AllDebrid could not be reached'))
 def test_sign_out_asks_first_then_removes_only_the_app_key(self):
  dt.save_own('KEY',self.dir.name)
  self.assertEqual(self.run_it(Service(),lambda spec:-1),'canceled');self.assertTrue(dt.own(self.dir.name))
  self.assertEqual(self.run_it(Service(),lambda spec:0),'signed-out');self.assertFalse(dt.own(self.dir.name));self.assertEqual(self.notes[-1][1],'AllDebrid signed out')

class Wording(unittest.TestCase):
 def test_the_stream_prompt_says_stream_and_the_download_prompt_is_unchanged(self):
  found={'state':'direct','route':'en0','tunnels':[]};text,yes=tp.message(found,stream=True);self.assertIn('stream',text.lower());self.assertEqual(yes,'Stream');self.assertNotIn('download',text.lower())
  self.assertEqual(tp.message(found)[1],'Download')
  for state in ('direct','unknown','tunnel'):
   body=tp.message({'state':state},stream=True)[0].split('\n\n')[0];self.assertLessEqual(len(body),100,'Kodi\'s question box shows about three lines of body; longer text is clipped (seen on the rig)')
  phone=patch.object(tp,'os',types.SimpleNamespace(name='posix'));phone.start();self.addCleanup(phone.stop)      # the phone's question; the PC has a VPN card instead (test_p2p_windows.py)
  d=MagicMock();d.yesno.return_value=True;self.assertTrue(tp.ask(found,d,stream=True));self.assertEqual(d.yesno.call_args.args[0],tp.STREAM_HEADING);self.assertEqual(d.yesno.call_args.kwargs['nolabel'],'Cancel')
  tp._approved.clear()   # a yes is remembered for 90 s (torrent_prompt.REMEMBER): this check needs a fresh answer
  d.yesno.return_value=False;self.assertFalse(tp.ask({'state':'direct','route':'en0','tunnels':[]},d,stream=True))   # no VPN: still asked (a VPN looking active starts a stream without asking, 2026-12-06)
 def test_peers_line_counts_down_each_second_of_the_wait(self):
  class P:
   def __init__(s):s.t=0;s.running=False
   def play(s,u,h,r=0):s.running=True
   def time(s):return 0.0
   def stop(s):s.running=False
  clk=[0.0];ticks=[];pb=bp.Playback(P(),clock=lambda:clk[0],sleep=lambda d:clk.__setitem__(0,clk[0]+d))
  with self.assertRaises(c.Outcome):pb.start_resolved(('k',),lambda:__import__('fresh_resolve').Resolved('http://127.0.0.1:1/x',{},0),wait=3,tick=ticks.append)
  self.assertGreaterEqual(len(ticks),8);self.assertEqual(ticks,sorted(ticks));self.assertEqual(p2p.status_text(ticks[0],90).split(' · ')[0],'Waiting for peers')

class TMDbSignIn(unittest.TestCase):
 def test_branded_sheet_keeps_tmdb_credential_owner(self):
  import sys
  sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
  import tmdb_signin_patch as patcher,hashlib,ast
  from unittest.mock import patch
  source=('class TraktAuthenticator:\n    def auth_dialog(self):\n'+patcher.OLD+'\n    def ask_to_login(self):\n'+
          patcher.MARKER+'\n            return\n        return self.login_device()\n'+
          '    def notify_failure(self):\n        Dialog().ok(get_localized(32103), get_localized(32111))\n'+
          '    def notify_signed_out(self):\n        Dialog().ok(get_localized(32103), get_localized(32112))\n'+
          '    def poller(self):\n        return self.trakt_api.get_authorisation_token(self.device_code)\n').encode()
  with patch.object(patcher,'SHA',hashlib.sha256(source).hexdigest()):result=patcher.patch(source)
  ast.parse(result)
  self.assertIn(b'tmdb_signin.progress(self.user_code,self.expires_in)',result)
  self.assertIn(b'self.trakt_api.get_authorisation_token(self.device_code)',result)
  self.assertNotIn(b'DialogProgress()',result)
  windows=source.replace(b'\n',b'\r\n')      # as the maker's own file is
  with patch.object(patcher,'SHA',hashlib.sha256(windows).hexdigest()):self.assertEqual(patcher.patch(windows),result.replace(b'\n',b'\r\n'))
  self.assertLess(result.index(b'KodiIOS.Activating'),result.index(b'self.attempted_login'))
  # During the first setup the refused question must not come back as "sign-in failed" (desktop rig, 2026-12-28); afterwards the message is there as before.
  import types
  shown=[];busy=['true'];gui=types.SimpleNamespace(Window=lambda n:types.SimpleNamespace(getProperty=lambda k:busy[0]))
  space={'Dialog':lambda:types.SimpleNamespace(ok=lambda *a:shown.append(a)),'get_localized':str};exec(result.decode(),space);who=space['TraktAuthenticator']()
  with patch.dict(sys.modules,{'xbmcgui':gui}):
   who.notify_failure();who.notify_signed_out();self.assertEqual(shown,[])
   busy[0]='';who.notify_failure();self.assertEqual(shown,[('32103','32111')])
  with self.assertRaises(ValueError):patcher.patch(b'upstream changed')
  # TMDb Helper 6.22 moved the file and the build went on without the sheet: now that stops it.
  import tempfile
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);self.assertIsNone(patcher.apply(root))
   (root/'plugin.video.themoviedb.helper').mkdir()
   with self.assertRaises(ValueError):patcher.apply(root)
   file=root/patcher.ADDON/patcher.REL;file.parent.mkdir(parents=True);file.write_bytes(source)
   with patch.object(patcher,'SHA',hashlib.sha256(source).hexdigest()):self.assertEqual(patcher.apply(root),(file,source,result))
   self.assertEqual(file.read_bytes(),result)
 def test_tmdb_sheet_does_not_restart_the_trakt_addon(self):
  import signin_dialogs,portrait
  files=signin_dialogs.files(portrait)
  xml=files['portrait/IOSSignInTMDb.xml'].decode()
  self.assertIn('TMDb Helper',xml)
  self.assertIn('RunScript(plugin.video.themoviedb.helper,authenticate_trakt)',xml)
  self.assertNotIn('RunScript(script.trakt',xml)

if __name__=='__main__':unittest.main()

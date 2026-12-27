"""TorBox as the second debrid service (owner, 2026-12-04): client, key store, device-code sign-in, sheet, Accounts row and the "try the other one" advice.
Against a controlled fake service: real TorBox is never contacted."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json,sys,tempfile,unittest,urllib.error
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'migration/bundled-bootstrap/resources/lib'));sys.path.insert(0,str(Path(__file__).resolve().parent))
sys.dont_write_bytecode=True
import accounts,debrid_advice as adv,source_contract as c,source_health as sh,torbox as tb,torbox_account as ta,torbox_signin_ui as ui,torbox_token as tt
from test_debrid_account import Clock

def reply(data=None,error=None,detail=''):return json.dumps({'success':error is None,'error':error,'detail':detail,'data':data}).encode()

class Service:
 """Fake TorBox: device/start, device/token (the code is entered after N polls), user/me, checkcached, createtorrent, mylist, requestdl."""
 def __init__(s,enter_after=2,fail=None,plan=1,subscribed=True,expires=600):s.polls=0;s.n=enter_after;s.fail=fail;s.plan=plan;s.sub=subscribed;s.expires=expires;s.calls=[]
 def __call__(s,method,url,data=None,headers=None):
  path=url.split('?')[0].replace(tb.BASE,'');s.calls.append((method,path,data,dict(headers or {})))
  if s.fail:
   if isinstance(s.fail,Exception):raise s.fail
   return reply(None,s.fail,'x')
  if path=='/user/auth/device/start':return reply({'device_code':'DEV123','code':'482913','interval':5,'expires_in':s.expires,'verification_url':'https://torbox.app/oauth/device?app=Kodi+iOS','verification_url_complete':'https://torbox.app/oauth/device?app=Kodi+iOS&code=482913','friendly_verification_url':'https://tor.box/link'})
  if path=='/user/auth/device/token':
   s.polls+=1
   return reply({'access_token':'SECRETKEY','token_type':'Bearer'}) if s.polls>=s.n else reply(None,'DEVICE_CODE_NOT_USED')
  if path=='/user/me':return reply({'plan':s.plan,'is_subscribed':s.sub})
  if path=='/torrents/checkcached':return reply({'a'*40:{'name':'x'},'b'*40:None})
  if path=='/torrents/createtorrent':return reply({'hash':'a'*40,'torrent_id':77})
  if path=='/torrents/mylist':return reply({'id':77,'download_state':'cached','download_finished':True,'files':[{'id':0,'name':'Movie/Movie.mkv','size':5}]})
  if path=='/torrents/requestdl':return reply('https://cdn.example/f.mkv')
  raise AssertionError(path)

class Client(unittest.TestCase):
 def test_hash_of_reads_a_magnet_or_a_bare_hash(self):
  self.assertEqual(tb.hash_of('magnet:?xt=urn:btih:'+'A'*40+'&dn=x'),'a'*40);self.assertEqual(tb.hash_of('B'*40),'b'*40);self.assertEqual(tb.hash_of('nothing'),'')
 def test_the_key_goes_in_a_bearer_header_and_a_missing_key_is_a_typed_no(self):
  s=Service();tb.TorBox('K',s).user();self.assertEqual(s.calls[0][3],{'Authorization':'Bearer K'})
  with self.assertRaises(tb.Problem) as raised:tb.TorBox('')
  self.assertEqual(raised.exception.code,'NO_AUTH')
 def test_cached_adds_status_files_and_link_follow_the_documented_answers(self):
  s=Service();api=tb.TorBox('K',s)
  self.assertEqual(api.cached(['a'*40,'b'*40,'junk']),{'a'*40:True})
  self.assertEqual(api.add('magnet:?xt=urn:btih:'+'a'*40),('77','a'*40));sent=[x for x in s.calls if x[1]=='/torrents/createtorrent'][0][2]
  self.assertIsInstance(sent,tb.Form);self.assertIn('btih:'+'a'*40,sent['magnet']);self.assertFalse(sent['add_only_if_cached'])
  self.assertEqual(api.status('77'),(True,1.0,'cached'));self.assertEqual(api.files('77'),[('Movie.mkv',5,'0')]);self.assertEqual(api.link('77','0'),'https://cdn.example/f.mkv')
 def test_errors_are_typed_never_raw(self):
  with self.assertRaises(tb.Problem) as p:tb.TorBox('K',Service(fail='BAD_TOKEN')).user()
  self.assertEqual(p.exception.code,'BAD_TOKEN');self.assertIn('sign in',str(p.exception).lower())
  with self.assertRaises(tb.Busy) as b:tb.TorBox('K',lambda *a:b'<html>maintenance</html>').user()
  self.assertIn('web page',str(b.exception))
  with self.assertRaises(tb.Busy) as b:tb.TorBox('K',Service(fail=TimeoutError())).user()
  self.assertEqual(b.exception.kind,'timeout')
  with self.assertRaises(tb.Busy) as b:tb.TorBox('K',Service(fail='RATE_LIMIT_EXCEEDED')).user()
  self.assertEqual(b.exception.kind,'refused')
 def test_a_503_with_no_body_is_busy_not_a_no(self):
  def request(*a):raise urllib.error.HTTPError('u',503,'x',{},None)
  with self.assertRaises(tb.Busy) as b:tb.TorBox('K',request).user()
  self.assertEqual(b.exception.kind,'offline')
 def test_the_real_request_names_the_app_because_cloudflare_refuses_pythons_default(self):
  from unittest import mock
  seen=[]
  class R:
   def __enter__(s):return s
   def __exit__(s,*a):return False
   def read(s):return b'{}'
  with mock.patch('urllib.request.urlopen',lambda req,timeout=0:(seen.append(req),R())[1]):
   tb.default_request('GET',tb.BASE+'/user/me',None,{'Authorization':'Bearer K'});tb.default_request('POST',tb.BASE+'/x',{'a':1},{})
  self.assertEqual(seen[0].get_header('User-agent'),tb.USER_AGENT);self.assertEqual(seen[0].get_header('Authorization'),'Bearer K');self.assertEqual(seen[1].get_header('Content-type'),'application/json')
 def test_createtorrent_is_sent_as_multipart(self):
  body=tb.multipart({'magnet':'m','add_only_if_cached':True},'B');self.assertIn(b'name="add_only_if_cached"\r\n\r\ntrue',body);self.assertTrue(body.endswith(b'--B--\r\n'))

class Token(unittest.TestCase):
 def test_own_key_outranks_umbrella_and_clears(self):
  with tempfile.TemporaryDirectory() as t:
   self.assertFalse(tt.has(t,umbrella=lambda:''));self.assertTrue(tt.save_own('OWN',t));self.assertEqual(tt.get(t,umbrella=lambda:'UMB'),'OWN');self.assertTrue(tt.own(t))
   self.assertTrue(tt.clear(t));self.assertEqual(tt.get(t,umbrella=lambda:'UMB'),'UMB')
 def test_it_does_not_touch_the_alldebrid_key_files(self):
  import debrid_token as dt;self.assertNotEqual(tt.NAME,dt.NAME);self.assertNotEqual(tt.OWN,dt.OWN)
  with tempfile.TemporaryDirectory() as t:tt.save_own('T',t);self.assertFalse(dt.has(t,umbrella=lambda:''))
 def test_umbrella_gets_the_key_and_enable_on_and_loses_only_the_key_it_was_given(self):
  class Addon:
   def __init__(s,**v):s.v=dict(v)
   def getSetting(s,k):return s.v.get(k,'')
   def setSetting(s,k,x):s.v[k]=x
  a=Addon();self.assertTrue(tt.share_with_umbrella('K',a));self.assertEqual((a.v['torboxtoken'],a.v['torbox.enable']),('K','true'))
  self.assertTrue(tt.unshare_from_umbrella('K',a));self.assertEqual((a.v['torboxtoken'],a.v['torbox.enable']),('','false'))
  typed=Addon(torboxtoken='OWNERS');self.assertFalse(tt.unshare_from_umbrella('K',typed));self.assertEqual(typed.v['torboxtoken'],'OWNERS')

class SignIn(unittest.TestCase):
 def test_device_code_flow_stores_the_key_shares_it_and_never_logs_it(self):
  s,clock=Service(),Clock();shown=[];shared=[]
  with tempfile.TemporaryDirectory() as t:
   h=sh.Health('',lambda:1000.0)
   self.assertTrue(ta.sign_in(lambda *a:shown.append(a),s,profile=t,health=h,sleep=clock.sleep,clock=clock,share=shared.append))
   self.assertEqual(shown,[('482913','tor.box/link','https://torbox.app/oauth/device?app=Kodi+iOS&code=482913')]);self.assertEqual(shared,['SECRETKEY']);self.assertEqual(tt.get(t,umbrella=lambda:''),'SECRETKEY')
   self.assertEqual(h.data['torbox']['paid_once'],True)
   self.assertNotIn('SECRETKEY',json.dumps(h.data))
 def test_the_code_is_polled_at_torboxs_interval(self):
  s,clock=Service(enter_after=3),Clock();start=clock.t
  with tempfile.TemporaryDirectory() as t:ta.sign_in(lambda *a:None,s,profile=t,sleep=clock.sleep,clock=clock)
  self.assertEqual(clock.t-start,10)
 def test_cancel_and_expiry_end_it_with_typed_outcomes(self):
  with tempfile.TemporaryDirectory() as t:
   with self.assertRaises(c.Outcome) as o:ta.sign_in(lambda *a:None,Service(enter_after=99),cancel=lambda:True,profile=t,sleep=lambda d:None)
   self.assertEqual(o.exception.kind,c.CANCELED)
   clock=Clock()
   with self.assertRaises(c.Outcome) as o:ta.sign_in(lambda *a:None,Service(enter_after=99,expires=20),profile=t,sleep=clock.sleep,clock=clock)
   self.assertEqual(o.exception.kind,c.EXPIRED);self.assertFalse(tt.has(t,umbrella=lambda:''))
 def test_failures_map_to_outcomes_and_feed_health(self):
  h=sh.Health('',lambda:1000.0)
  with self.assertRaises(c.Outcome) as o:ta.sign_in(lambda *a:None,Service(fail=OSError()),health=h,sleep=lambda d:None)
  self.assertEqual(o.exception.kind,c.OFFLINE);self.assertEqual(h.data['torbox']['kind'],c.OFFLINE)
 def test_a_free_plan_is_remembered_unpaid_a_paid_one_paid_and_a_bad_key_is_refused(self):
  h=sh.Health('',lambda:1000.0)
  self.assertTrue(ta.verify('K',h,Service(plan=0)));self.assertTrue(ta.unpaid(h.data));self.assertEqual(ta.verify.account,'not paid')
  self.assertTrue(ta.verify('K',h,Service(plan=3)));self.assertFalse(ta.unpaid(h.data));self.assertTrue(ta.was_paid(h.data))
  self.assertFalse(ta.verify('K',h,Service(fail='BAD_TOKEN')));self.assertEqual(ta.auth_problem(h.data),'BAD_TOKEN')
  self.assertTrue(ta.verify('K',h,Service(plan=1)));self.assertEqual(ta.auth_problem(h.data),'')
 def test_an_ended_subscription_counts_as_unpaid(self):
  self.assertFalse(ta.premium_of({'plan':1,'is_subscribed':False}));self.assertTrue(ta.premium_of({'plan':2,'is_subscribed':True}));self.assertIsNone(ta.premium_of({}))
 def test_unavailable_only_after_several_service_failures(self):
  h=sh.Health('',lambda:1000.0)
  for _ in range(2):ta.record(h,tb.Busy('x'))
  self.assertFalse(ta.unavailable(h,1000.0))
  ta.record(h,tb.Busy('x'));self.assertTrue(ta.unavailable(h,1000.0))
  ta.record(h);self.assertFalse(ta.unavailable(h,1000.0))
 def test_torbox_and_alldebrid_health_are_kept_apart(self):
  import debrid_account as da,alldebrid as ad
  h=sh.Health('',lambda:1000.0);da.record(h,ad.Problem('x','AUTH_BAD_APIKEY'))
  self.assertEqual(da.auth_problem(h.data),'AUTH_BAD_APIKEY');self.assertEqual(ta.auth_problem(h.data),'')

class Sheet(unittest.TestCase):
 def test_wording_is_plain_and_fits(self):
  import choice_sheet as cs
  for spec in (ui.pin_spec('482913','tor.box/link',True),ui.signed_in_spec(),ui.subscription_spec()):
   for text in [spec['heading'],spec.get('sub') or spec.get('chip','')]+[r['label']+r['detail'] for r in spec['rows']]:self.assertNotIn('...',text);self.assertNotIn('…',text)
   for r in spec['rows']:t,d=cs.shape(r);self.assertLessEqual((t,d),(3,2))
  self.assertEqual(ui.pin_spec('482913')['rows'][0]['label'],'4 8 2 9 1 3');self.assertTrue(ui.pin_spec('1')['rows'][0]['inert'])
 def test_whole_sign_in_through_the_sheet(self):
  notes=[];s=Service(enter_after=1);closed=[]
  with tempfile.TemporaryDirectory() as t:
   import threading;done=threading.Event()
   def choose(spec):done.wait(5);return -1
   result=ui.run(choose,lambda:(closed.append(1),done.set()),lambda *a:notes.append(a),s,profile=t,health=sh.Health('',lambda:1000.0),sleep=lambda d:None)
   self.assertEqual(result,'signed-in');self.assertEqual(notes[-1][1],'TorBox is signed in')
 def test_a_free_account_gets_the_subscription_sheet_and_not_now_leaves_it(self):
  with tempfile.TemporaryDirectory() as t:
   import threading;done=threading.Event();sheets=[]
   def choose(spec):
    sheets.append(spec['heading'])
    if spec['heading']==ui.HEADING:done.wait(5)
    return -1
   result=ui.run(choose,lambda:done.set(),lambda *a:None,Service(enter_after=1,plan=0),profile=t,health=sh.Health('',lambda:1000.0),sleep=lambda d:None)
   self.assertEqual(result,ui.NO_SUBSCRIPTION);self.assertEqual(sheets[-1],'Subscription needed')
 def test_signed_in_manage_signs_out_and_removes_the_key(self):
  notes=[]
  with tempfile.TemporaryDirectory() as t:
   tt.save_own('K',t);result=ui.run(lambda spec:0,lambda:None,lambda *a:notes.append(a),profile=t,manage=True)
   self.assertEqual(result,'signed-out');self.assertFalse(tt.has(t,umbrella=lambda:''))
 def test_subscription_sheet_opens_the_plans_page_and_rechecks_on_return(self):
  opened=[];picks=iter([0,-1]);notes=[]
  r=ui.subscription(lambda spec:next(picks),lambda *a:notes.append(a),opened.append,lambda:True)
  self.assertEqual((r,opened),('signed-in',[ui.UPGRADE]))

class AllDebridSharing(unittest.TestCase):
 """ISSUE-488 left the app's own AllDebrid key out of Umbrella; the app's sign-in now gives it to Umbrella like TorBox's."""
 class Addon:
  def __init__(s,**v):s.v=dict(v)
  def getSetting(s,k):return s.v.get(k,'')
  def setSetting(s,k,x):s.v[k]=x
 def test_share_and_unshare_keep_a_key_the_owner_typed(self):
  import debrid_token as dt
  a=self.Addon();self.assertTrue(dt.share_with_umbrella('K',a));self.assertEqual((a.v['alldebridtoken'],a.v['alldebrid.enable']),('K','true'))
  self.assertTrue(dt.unshare_from_umbrella('K',a));self.assertEqual((a.v['alldebridtoken'],a.v['alldebrid.enable']),('','false'))
  typed=self.Addon(alldebridtoken='OWNERS');self.assertFalse(dt.unshare_from_umbrella('K',typed));self.assertEqual(typed.v['alldebridtoken'],'OWNERS')
  self.assertFalse(dt.share_with_umbrella('',self.Addon()))
 def test_sign_in_shares_and_sign_out_unshares(self):
  import debrid_account as da,debrid_token as dt
  from test_debrid_account import Service as AD
  a=self.Addon();clock=Clock()
  with tempfile.TemporaryDirectory() as t:
   self.assertTrue(da.sign_in(lambda *x:None,AD(activate_after=1),profile=t,sleep=clock.sleep,clock=clock,share=lambda k:dt.share_with_umbrella(k,a)))
   self.assertEqual(a.v['alldebridtoken'],'SECRETKEY')
   from unittest import mock
   with mock.patch.object(dt,'_umbrella_addon',lambda addon=None:a):
    da.sign_out(t)
   self.assertEqual(a.v['alldebridtoken'],'');self.assertFalse(dt.own(t))
 def test_an_earlier_sign_in_is_synced_once_and_never_over_an_umbrella_key(self):
  import debrid_token as dt
  with tempfile.TemporaryDirectory() as t:
   dt.save_own('MINE',t);a=self.Addon();self.assertTrue(dt.sync_umbrella(t,a));self.assertEqual(a.v['alldebridtoken'],'MINE');self.assertFalse(dt.sync_umbrella(t,a))
   b=self.Addon(alldebridtoken='THEIRS');self.assertFalse(dt.sync_umbrella(t,b));self.assertEqual(b.v['alldebridtoken'],'THEIRS')
  with tempfile.TemporaryDirectory() as t:
   tt.save_own('TB',t);a=self.Addon();self.assertTrue(tt.sync_umbrella(t,a));self.assertEqual((a.v['torboxtoken'],a.v['torbox.enable']),('TB','true'))
   self.assertFalse(dt.sync_umbrella(t,self.Addon()),'no AllDebrid key of its own: nothing to give')
 def test_the_sign_in_page_hands_each_key_to_umbrella(self):
  root=Path(__file__).resolve().parents[1]/'migration/bundled-bootstrap'
  self.assertIn('share=debrid_token.share_with_umbrella',(root/'debrid_signin_page.py').read_text(encoding='utf-8'));self.assertIn('share=torbox_token.share_with_umbrella',(root/'torbox_signin_page.py').read_text(encoding='utf-8'))

class OpenLink(unittest.TestCase):
 """Open link is on TorBox's sheet exactly when it is on AllDebrid's (the phone's native opener exists), and opens TorBox's own page with the code filled in."""
 def test_the_row_is_there_with_an_opener_and_absent_without(self):
  import debrid_signin_ui as ad
  self.assertEqual([r['label'] for r in ui.pin_spec('1',can_open=True)['rows']][1:],['Open link']);self.assertEqual(len(ui.pin_spec('1')['rows']),1)
  self.assertEqual([r['label'] for r in ad.pin_spec('ABCD',can_open=True)['rows']][1:],['Open link'])
 def test_tapping_it_opens_the_page_with_the_code_and_the_sheet_stays(self):
  import threading
  opened=[];taps=iter([1,-1]);done=threading.Event()
  def choose(spec):
   n=next(taps)
   if n==-1:done.wait(5)
   return n
  with tempfile.TemporaryDirectory() as t:
   ui.run(choose,lambda:done.set(),lambda *a:None,Service(enter_after=12),profile=t,health=sh.Health('',lambda:1000.0),sleep=lambda d:__import__('time').sleep(0.02),open_link=opened.append)   # the worker waits between polls, so the tap lands while it is alive (was a race)
  self.assertEqual(opened,['https://torbox.app/oauth/device?app=Kodi+iOS&code=482913'])

class Choose(unittest.TestCase):
 def test_two_rows_name_both_services_and_say_when_signed_in(self):
  import debrid_choose_ui as ch,choice_sheet as cs
  spec=ch.spec({'alldebrid':False,'torbox':True});self.assertEqual([r['label'] for r in spec['rows']],['AllDebrid','TorBox']);self.assertEqual(spec['rows'][1]['detail'],'Signed in. Tap to manage it.');self.assertEqual(spec['button'],'Not now')
  for r in spec['rows']:t,d=cs.shape(r);self.assertLessEqual((t,d),(3,2))
  for text in [spec['heading'],spec['sub']]+[r['label']+r['detail'] for r in spec['rows']]:self.assertNotIn('...',text);self.assertNotIn('\u2026',text)
 def test_the_advice_is_said_plainly_in_the_sheet(self):
  import debrid_choose_ui as ch
  a=adv.advise({'debrid':{'auth':'x'}},{'alldebrid':True,'torbox':False});spec=ch.spec({'alldebrid':True,'torbox':False},a)
  self.assertEqual(spec['rows'][1]['label'],'TorBox');self.assertEqual(spec['sub'],'AllDebrid needs you to sign in again. Sign in to TorBox to keep streaming.')
 def test_a_tap_opens_that_services_page_and_manage_when_signed_in(self):
  import debrid_choose_ui as ch
  went=[];self.assertEqual(ch.run(lambda s:1,went.append,{'alldebrid':False,'torbox':False}),'torbox');self.assertTrue(went[-1].endswith('torbox_signin_page)'))
  self.assertEqual(ch.run(lambda s:0,went.append,{'alldebrid':True,'torbox':False}),'alldebrid');self.assertTrue(went[-1].endswith('debrid_signin_page,manage)'))
  self.assertEqual(ch.run(lambda s:-1,went.append,{}),'');self.assertEqual(len(went),2)
 def test_the_page_is_routed(self):
  root=Path(__file__).resolve().parents[1]/'migration/bundled-bootstrap';self.assertIn("'debrid_choose_page'",(root/'default.py').read_text(encoding='utf-8'));self.assertTrue((root/'debrid_choose_page.py').is_file())

class AccountsRow(unittest.TestCase):
 def test_torbox_row_follows_its_own_sign_in_and_has_its_own_pages(self):
  s=[x for x in accounts.SERVICES if x['key']=='torbox'][0]
  off=accounts.status(s,True,lambda k:'',own=lambda k:False);on=accounts.status(s,True,lambda k:'',own=lambda k:True)
  self.assertEqual((off['signed'],off['text'],off['button']),(False,'Not signed in','Sign In'));self.assertIn('torbox_signin_page',off['action']);self.assertTrue(on['action'].endswith(',manage)'))
  bad=accounts.status(s,True,lambda k:'',own=lambda k:True,own_refused=True);self.assertTrue(bad['attention']);self.assertIn('torbox_signin_page,again',bad['action'])
  old=accounts.status([x for x in accounts.SERVICES if x['key']=='alldebrid'][0],True,lambda k:'',own=lambda k:True,own_refused=True);self.assertIn('debrid_signin_page,again',old['action'])
 def test_the_page_script_is_routed(self):
  src=(Path(__file__).resolve().parents[1]/'migration/bundled-bootstrap/default.py').read_text(encoding='utf-8');self.assertIn("'torbox_signin_page'",src)
  self.assertTrue((Path(__file__).resolve().parents[1]/'migration/bundled-bootstrap/torbox_signin_page.py').is_file())
 def test_service_buttons_stay_inside_the_id_range(self):self.assertLess(len(accounts.SERVICES),10)

class Advice(unittest.TestCase):
 def test_alldebrid_trouble_suggests_torbox_and_the_reverse(self):
  a=adv.advise({'debrid':{'auth':'AUTH_BAD_APIKEY'}},{'alldebrid':True,'torbox':False});self.assertEqual(a['key'],'torbox');self.assertIn('torbox_signin_page',a['action']);self.assertEqual(a['title'],'AllDebrid needs you to sign in again');self.assertEqual(a['sub'],'Sign in to TorBox to keep streaming.')
  b=adv.advise({'torbox':{'premium':False}},{'alldebrid':False,'torbox':True});self.assertEqual(b['key'],'alldebrid');self.assertIn('debrid_signin_page',b['action']);self.assertEqual(b['title'],'TorBox has no active subscription')
  d=adv.advise({'debrid':{'fails':3,'kind':'offline'}},{'alldebrid':True,'torbox':False});self.assertEqual(d['title'],'AllDebrid is down right now')
 def test_no_advice_when_both_are_signed_in_nothing_is_wrong_or_nothing_is_known(self):
  self.assertIsNone(adv.advise({'debrid':{'auth':'x'}},{'alldebrid':True,'torbox':True}));self.assertIsNone(adv.advise({'debrid':{'fails':1,'kind':'offline'}},{'alldebrid':True,'torbox':False}))
  self.assertIsNone(adv.advise({},{'alldebrid':True,'torbox':False}));self.assertIsNone(adv.advise({'debrid':{'auth':'x'}},{'alldebrid':False,'torbox':False}))
 def test_texts_are_plain(self):
  a=adv.advise({'debrid':{'premium':False}},{'alldebrid':True,'torbox':False})
  for t in (a['title'],a['sub']):self.assertNotIn('...',t);self.assertTrue(len(t)<70)

if __name__=='__main__':unittest.main()

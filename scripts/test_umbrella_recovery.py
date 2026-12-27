"""A selected AllDebrid file renews once on expired HTTP links, preserving byte identity and provider headers."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast,concurrent.futures,io,json,sys,tempfile,threading,types,unittest,urllib.error,urllib.request
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];LIB=ROOT/'migration/bundled-bootstrap/resources/lib';sys.path[:0]=[str(LIB),str(ROOT/'scripts')]
import umbrella_recovery as recovery,remote_media
from test_remote_media import DATA,Reply

OLD='https://media.example/old.mkv';NEW='https://media.example/new.mkv';LINK='https://alldebrid.com/f/selected'
RECORD={'source':OLD,'link':LINK,'filename':'episode.mkv','size':len(DATA)}
class Home:
 def __init__(self):self.props={}
 def setProperty(self,key,value):self.props[key]=value
 def getProperty(self,key):return self.props.get(key,'')

class Registration(unittest.TestCase):
 def test_only_the_selected_resolved_file_matches_the_in_memory_record(self):
  home=Home();recovery.remember(LINK,dict(link=OLD,filename='episode.mkv',filesize=len(DATA)),home)
  self.assertEqual(recovery.selected(OLD+'|Cookie=a%3Db',home),RECORD)
  self.assertIsNone(recovery.selected(NEW,home));self.assertIsNone(recovery.selected('http://127.0.0.1/drive',home))
 def test_invalid_resolver_answers_do_not_record_a_renewable_source(self):
  home=Home()
  for answer in (None,{},'url',{'link':'file:///movie.mkv'}):recovery.remember(LINK,answer,home)
  self.assertEqual(home.props,{})
 def test_unlock_uses_existing_account_and_the_same_file_without_a_new_torrent(self):
  calls=[]
  def request(method,url,data,headers):
   calls.append((method,url,data,headers));return json.dumps({'status':'success','data':{'link':NEW,'filename':'episode.mkv','filesize':len(DATA)}}).encode()
  self.assertEqual(recovery.renew(RECORD,token='test',request=request),NEW)
  self.assertEqual(len(calls),1);self.assertIn('/v4/link/unlock?',calls[0][1]);self.assertNotIn('magnet',calls[0][1])
  self.assertEqual(calls[0][3]['Authorization'],'Bearer test')
 def test_changed_size_name_or_invalid_link_cannot_replace_the_current_movie(self):
  for change in ({'filename':'wrong.mkv'},{'filesize':len(DATA)+1},{'link':'file:///wrong'}):
   data=dict(link=NEW,filename='episode.mkv',filesize=len(DATA),**{})
   data.update(change)
   with self.assertRaises(RuntimeError):recovery.renew(RECORD,token='test',request=lambda *a:json.dumps({'status':'success','data':data}).encode())

class Hook(unittest.TestCase):
 SOURCE="class AllDebrid:\n\tdef unrestrict_link(self, link, returnAll=False):\n\t\ttry:\n\t\t\turl='link/unlock'\n\t\t\turl_append=link\n\t\t\tresponse = self._get(url, url_append)\n\t\t\tif returnAll: return response\n\t\t\treturn response['link']\n\t\texcept: return None\n"
 def test_hook_preserves_unlock_returns_and_records_selected_file(self):
  with tempfile.TemporaryDirectory() as tmp:
   path=Path(tmp)/'alldebrid.py';path.write_text(self.SOURCE);self.assertTrue(recovery.hook(path));self.assertFalse(recovery.hook(path))
   code=path.read_text();home=Home();answer=dict(link=OLD,filename='episode.mkv',filesize=len(DATA))
   with patch.dict(sys.modules,{'xbmcvfs':types.SimpleNamespace(translatePath=lambda p:str(LIB)),
                                'xbmcgui':types.SimpleNamespace(Window=lambda n:home)}):
    namespace={};exec(compile(code,str(path),'exec'),namespace);instance=namespace['AllDebrid']();instance._get=lambda *a:answer
    self.assertEqual(instance.unrestrict_link(LINK),OLD);self.assertIs(instance.unrestrict_link(LINK,True),answer)
   self.assertEqual(recovery.selected(OLD,home),RECORD)
 def test_unrecognized_upstream_is_not_rewritten(self):
  with tempfile.TemporaryDirectory() as tmp:
   for source in ('class Unknown: pass\n','invalid python !',self.SOURCE.replace('response = self._get(url, url_append)','response = {}')):
    path=Path(tmp)/'alldebrid.py';path.write_text(source);self.assertFalse(recovery.hook(path));self.assertEqual(path.read_text(),source)

class UnlockCache(unittest.TestCase):
 # ISSUE-494: a second pass over a pack makes no AllDebrid calls
 SOURCE=Hook.SOURCE.replace("class AllDebrid:\n","class AllDebrid:\n\tdef _get(self, url, url_append=''):\n\t\tself.calls = getattr(self, 'calls', 0) + 1\n\t\treturn {'link': 'https://h.example/f/' + url_append + '.mkv', 'filename': url_append, 'filesize': 5}\n")
 def klass(self,clock):
  recovery.UNLOCK_CACHE.clear()
  ns={};exec(compile(self.SOURCE,'x','exec'),ns);cls=ns['AllDebrid'];self.assertTrue(recovery.wrap_get(cls,clock));return cls
 def test_a_repeated_unlock_is_answered_from_memory_for_ten_minutes(self):
  now=[1000.0];cls=self.klass(lambda:now[0]);one=cls()
  first=one._get('link/unlock','L1');one._get('link/unlock','L2')
  self.assertEqual(one.calls,2)
  again=one._get('link/unlock','L1');self.assertEqual(again,first);self.assertIsNot(again,first);self.assertEqual(one.calls,2)   # a copy, no call
  now[0]+=recovery.UNLOCK_FRESH+1;one._get('link/unlock','L1');self.assertEqual(one.calls,3)                                   # stale: asked again
 def test_only_a_successful_unlock_is_kept_and_other_calls_pass_through(self):
  cls=self.klass(lambda:1000.0);one=cls()
  one._get('magnet/status','M');one._get('magnet/status','M');self.assertEqual(one.calls,2)
  cls._get=lambda self,url,url_append='':{'error':'x'}
  recovery.UNLOCK_CACHE.clear()
  self.assertTrue(recovery.wrap_get(cls,lambda:1000.0));cls()._get('link/unlock','B');self.assertEqual(recovery.UNLOCK_CACHE,{})
 def test_the_file_is_patched_once_and_still_runs_the_one_check_per_pick(self):
  with tempfile.TemporaryDirectory() as tmp:
   path=Path(tmp)/'alldebrid.py';path.write_text(self.SOURCE)
   self.assertTrue(recovery.hook(path));self.assertTrue(recovery.cache_hook(path));self.assertFalse(recovery.cache_hook(path))
   code=path.read_text();self.assertEqual(code.count(recovery.CACHE_MARK),1);recovery.UNLOCK_CACHE.clear();home=Home()
   with patch.dict(sys.modules,{'xbmcvfs':types.SimpleNamespace(translatePath=lambda p:str(LIB)),'xbmcgui':types.SimpleNamespace(Window=lambda n:home)}):
    ns={};exec(compile(code,str(path),'exec'),ns);one=ns['AllDebrid']()
    one.unrestrict_link('L1');one.unrestrict_link('L1');self.assertEqual(one.calls,1)
    self.assertEqual(recovery.selected('https://h.example/f/L1.mkv',home)['link'],'L1')   # the selected-file record still runs on the cached answer
 def test_unrecognised_modules_are_left_alone(self):
  with tempfile.TemporaryDirectory() as tmp:
   for source in ('class Unknown: pass\n','invalid python !',Hook.SOURCE):
    path=Path(tmp)/'alldebrid.py';path.write_text(source);self.assertFalse(recovery.cache_hook(path));self.assertEqual(path.read_text(),source)

class ExpiredLink(unittest.TestCase):
 def source(self,opener,renew=lambda record:NEW):
  source=remote_media.Foreground(OLD+'|User-Agent=Player&Cookie=a%3Db',open_url=opener)
  source.configure_renewal(RECORD,renew);self.addCleanup(source.close);return source
 def reply(self,req):
  a,b=map(int,req.get_header('Range')[6:].split('-'));return Reply(DATA,a,min(b,len(DATA)-1))
 def expired(self,req,code=403):raise urllib.error.HTTPError(req.full_url,code,'expired',{},io.BytesIO())
 def test_each_expiry_status_refreshes_once_and_preserves_range_and_headers(self):
  for code in (401,403,404,410):
   calls=[];renewals=[]
   def open(req,timeout):
    calls.append(req)
    return self.expired(req,code) if req.full_url==OLD else self.reply(req)
   s=self.source(open,lambda r:(renewals.append(r),NEW)[1]);body,total=s._fetch('media',123,999)
   self.assertEqual(body,DATA[123:1000]);self.assertEqual(total,len(DATA));self.assertEqual(len(renewals),1)
   self.assertEqual([r.full_url for r in calls],[OLD,NEW]);self.assertEqual(calls[1].get_header('Range'),'bytes=123-999')
   self.assertEqual(calls[1].get_header('Cookie'),'a=b');self.assertEqual(calls[1].get_header('User-agent'),'Player')
 def test_repeated_expiry_or_failed_renewal_cannot_loop(self):
  for failed in (False,True):
   renewals=[]
   def renew(r):
    renewals.append(1)
    if failed:raise RuntimeError('provider unavailable')
    return NEW
   s=self.source(lambda req,timeout:self.expired(req),renew)
   for _ in range(2):
    with self.assertRaises(urllib.error.HTTPError):s._fetch('media',0,99)
   self.assertEqual(len(renewals),1)
 def test_a_later_expiry_can_renew_again_during_the_same_movie(self):
  clock=[0.0];expired={OLD};fresh=iter([NEW,'https://media.example/newer.mkv']);renewals=[]
  def open(req,timeout):return self.expired(req) if req.full_url in expired else self.reply(req)
  s=remote_media.Foreground(OLD,open_url=open,clock=lambda:clock[0]);self.addCleanup(s.close)
  s.configure_renewal(RECORD,lambda r:(renewals.append(r),next(fresh))[1])
  self.assertEqual(s._fetch('media',0,9)[0],DATA[:10])
  clock[0]=3601;expired.add(NEW)
  self.assertEqual(s._fetch('media',100,109)[0],DATA[100:110])
  self.assertEqual(len(renewals),2)
 def test_concurrent_readers_share_one_renewal(self):
  barrier=threading.Barrier(2);renewals=[]
  def open(req,timeout):
   if req.full_url==OLD:barrier.wait(timeout=3);return self.expired(req)
   return self.reply(req)
  s=self.source(open,lambda r:(renewals.append(1),NEW)[1])
  with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
   results=list(pool.map(lambda n:s._fetch('media',n,n+9),[0,100]))
  self.assertEqual(len(renewals),1);self.assertEqual([r[0] for r in results],[DATA[:10],DATA[100:110]])
 def test_transient_server_errors_retry_without_requesting_a_new_source(self):
  calls=[];renewals=[]
  def open(req,timeout):
   calls.append(1)
   if len(calls)==1:return self.expired(req,503)
   return self.reply(req)
  s=self.source(open,lambda r:(renewals.append(1),NEW)[1]);self.assertEqual(s._fetch('media',0,9)[0],DATA[:10]);self.assertEqual(renewals,[])
 def test_unregistered_sources_never_use_account_link_recovery(self):
  s=remote_media.Foreground(OLD,open_url=lambda req,timeout:self.expired(req));self.addCleanup(s.close)
  with self.assertRaises(urllib.error.HTTPError):s._fetch('media',0,9)
  self.assertFalse(s.renewed)
 def test_changed_total_cannot_mix_another_file_with_cached_bytes(self):
  s=self.source(lambda req,timeout:self.reply(req));s.blocks.sizes['media']=len(DATA)+1
  with self.assertRaisesRegex(ConnectionError,'different file'):s._fetch('media',0,9)
 def test_broker_retains_recovery_and_exposes_only_safe_status(self):
  renewals=[]
  def factory(url):
   return remote_media.Foreground(url,open_url=lambda req,timeout:self.expired(req) if req.full_url==OLD else self.reply(req))
  broker=remote_media.Broker(source_factory=factory,renew_link=lambda r:(renewals.append(1),NEW)[1]);self.addCleanup(broker.close)
  home=Home();home.setProperty(remote_media.PROPERTY,broker.url);home.setProperty(recovery.PROPERTY,json.dumps(RECORD))
  url,lease=remote_media.acquire(OLD,home)
  with urllib.request.urlopen(urllib.request.Request(url,headers={'Range':'bytes=0-9'}),timeout=5) as response:self.assertEqual(response.read(),DATA[:10])
  status=lease.status();self.assertEqual(status['renewal'],'refreshed')
  self.assertGreater(status['stats']['http_requests'],0);self.assertEqual(status['stats']['last_status'],206)
  self.assertNotIn(OLD,json.dumps(status));self.assertNotIn(NEW,json.dumps(status))
  self.assertEqual(renewals,[1]);lease.close()

class OneCheckPerPick(unittest.TestCase):
 # ISSUE-490 (owner log f155938b): a movie pick unlocks one link, an episode pick 3-20, each checked for 1.3 s
 def want(self,**k):return json.dumps(dict({'t':100.0},**k))
 def test_episode_names(self):
  for name in ('Show.S01E01.1080p.WEB.mkv','show s1 e1 720p.mkv','Show.1x01.avi','Show Season 1 Episode 1.mkv','show.s01.e01.mkv','Show.S01E01E02.mkv'):
   self.assertTrue(recovery.episode_named(name,1,1),name)
  for name in ('Show.S01E02.mkv','Show.S01E10.mkv','Show.S02E01.mkv','Show.S01.Complete.mkv','Show.S01E011.mkv'):
   self.assertFalse(recovery.episode_named(name,1,1),name)
  self.assertTrue(recovery.episode_named('',1,1))   # no name: cannot say
 def test_only_the_file_that_names_the_episode_is_checked_and_only_once(self):
  state={};want=self.want(season=1,episode=1)
  self.assertFalse(recovery.worth_checking(want,'Show.S01E07.mkv',state))     # another file of a pack: handed back untouched
  self.assertFalse(recovery.worth_checking(want,'Show.S01.Complete.mkv',state))
  self.assertTrue(recovery.worth_checking(want,'Show.S01E01.1080p.mkv',state))
  self.assertFalse(recovery.worth_checking(want,'Show.S01E01.720p.mkv',state))  # a second one of the same pick: no second check
 def test_a_movie_pick_is_checked_once_and_a_new_pick_checks_again(self):
  state={}
  self.assertTrue(recovery.worth_checking(self.want(),'Movie.2026.1080p.mkv',state))
  self.assertFalse(recovery.worth_checking(self.want(),'Movie.2026.2160p.mkv',state))
  self.assertTrue(recovery.worth_checking(json.dumps({'t':200.0}),'Movie.2026.1080p.mkv',state))
 def test_no_pick_note_checks_as_before(self):
  for note in ('',None,'not json','{}'):self.assertTrue(recovery.worth_checking(note,'x.mkv',{}))
 def test_the_picker_leaves_the_note_and_the_hook_reads_it(self):
  lib=Path(__file__).resolve().parents[1]/'migration/bundled-bootstrap/resources/lib'
  self.assertIn('umbrella_recovery.WANT',(lib/'umbrella_picker.py').read_text())
  self.assertIn("worth_checking(home.getProperty(WANT),record['filename'],_CHECKED)",(lib/'umbrella_recovery.py').read_text())

if __name__=='__main__':unittest.main()

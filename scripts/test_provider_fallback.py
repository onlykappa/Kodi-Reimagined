"""Fallback policy tests: failure recovery, strict identity/quality, cancellation and resolver safety."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys,time,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'migration/bundled-bootstrap/resources/lib'))
import provider_fallback as f

class Transport:
 def __init__(self,answers):self.answers=answers;self.calls=[]
 def available(self,p):return p in self.answers
 def search(self,p,r,d,c):
  self.calls.append(p);answer=self.answers[p]
  if isinstance(answer,Exception):raise answer
  return answer
 def resolve(self,p,c,r,d,cancel):return c.get('url')

class Fallback(unittest.TestCase):
 def setUp(self):
  self.request={'media_type':'movie','title':'Example Film','year':2024,'quality':'1080p','profile':{'quality':'1080p','strict_quality':True}}
  self.source={'name':'Example.Film.2024.1080p.WEB-DL.mkv','quality':'1080p','url':'https://fixture.invalid/media.mkv','size':1,'seeders':0}
 def test_first_success_stops_later_backups(self):
  t=Transport({'pov':[self.source],'prism':[self.source]})
  self.assertEqual(f.search(self.request,transport=t)[0]['provider'],'pov');self.assertEqual(t.calls,['pov'])
 def test_offline_and_empty_continue(self):
  for first in (ConnectionError('private-url'),[]):
   t=Transport({'pov':first,'prism':[self.source]})
   self.assertEqual(f.search(self.request,transport=t)[0]['provider'],'prism');self.assertEqual(t.calls,['pov','prism'])
 def test_wrong_title_year_and_quality_are_not_usable(self):
  wrong=[dict(self.source,name='Other.Film.2024.1080p.mkv'),dict(self.source,name='Example.Film.2025.1080p.mkv'),dict(self.source,quality='720p')]
  t=Transport({'pov':wrong,'prism':[self.source]})
  self.assertEqual(f.search(self.request,transport=t)[0]['provider'],'prism')
 def test_cancel_never_searches_backup(self):
  t=Transport({'pov':[self.source]})
  with self.assertRaises(f.Canceled):f.search(self.request,transport=t,cancel=lambda:True)
  self.assertEqual(t.calls,[])
 def test_no_anime_guess_or_primary_recursion(self):
  t=Transport({'pov':[self.source],'otaku':[self.source],'prism':[self.source]})
  self.assertEqual(f.search(self.request,primary='pov',transport=t)[0]['provider'],'prism');self.assertEqual(t.calls,['prism'])
 def test_empty_and_deadline(self):
  self.assertEqual(f.search(self.request,transport=Transport({})),[])
  with self.assertRaises(TimeoutError):f.search(self.request,transport=Transport({}),timeout=0)
 def test_exact_episode_identity(self):
  r={'media_type':'episode','show_title':'Example Show','title':'Pilot','season':2,'episode':3}
  wrong=dict(self.source,name='Example.Show.S02E04.1080p.mkv');right=dict(self.source,name='Example.Show.S02E03.1080p.mkv')
  self.assertEqual(len(f.verified([wrong,right],r,'prism')),1)
 def test_duplicates_and_nonfinite_sizes_rejected(self):
  self.assertEqual(len(f.verified([self.source,self.source,dict(self.source,size=float('nan'))],self.request,'prism')),1)
 def test_resolve_only_verified_origin(self):
  c=f.verified([self.source],self.request,'prism')[0]
  self.assertEqual(f.resolve(c,self.request,transport=Transport({})),self.source['url'])
  with self.assertRaises(ValueError):f.resolve(dict(c,name='Other.Film.2024.mkv'),self.request,transport=Transport({}))
 def test_executable_urls_and_header_injection_rejected(self):
  for url in ['plugin://evil/play','file:///private/movie.mkv','javascript:alert(1)','{}://{}:{}{}fixture.invalid/x'.format('https','user','pass',chr(64)),'https://fixture.invalid/x\nsecret']:
   with self.subTest(url=url),self.assertRaises(ValueError):f.safe_url(url)
  with self.assertRaises(ValueError):f.safe_url({'url':'https://fixture.invalid/x','headers':{'X':'a\nb'}})
  with self.assertRaises(ValueError):f.safe_url('https://fixture.invalid/x|Cookie=a%0D%0Ab')
 def test_header_preservation(self):
  self.assertEqual(f.safe_url({'url':'https://fixture.invalid/x','headers':{'User-Agent':'A B'}}),'https://fixture.invalid/x|User-Agent=A+B')
class Typed(unittest.TestCase):
 def test_search_notes_one_typed_status_per_failure_without_a_link(self):
  import types
  logs=[];fake=types.SimpleNamespace(LOGINFO=1,log=lambda m,l:logs.append(m));sys.modules['xbmc']=fake
  try:
   class H(Exception):
    def __init__(s,code):super().__init__('https://private.invalid/?token=SECRET');s.code=code
   src={'name':'Example.Film.2024.1080p.WEB-DL.mkv','quality':'1080p','url':'https://fixture.invalid/m.mkv','size':1,'seeders':0}
   t=Transport({'pov':H(403),'otaku':H(401),'prism':[src]})
   req={'media_type':'episode','title':'Example Film','show_title':'Example Film','year':2024,'season':1,'episode':1,'profile':{}}
   t.answers['prism']=[dict(src,name='Example.Film.S01E01.1080p.WEB.mkv')]
   f.search(req,transport=t)
   f.search(req,transport=Transport({'otaku':ValueError('x')}))
  finally:sys.modules.pop('xbmc',None)
  text='\n'.join(logs)
  for want in ('provider=pov status=refused','provider=otaku status=account-required','provider=otaku status=unsupported','provider=prism status=ready'):
   self.assertIn(want,text)
  self.assertNotIn('SECRET',text);self.assertNotIn('private.invalid',text)

class Independent(unittest.TestCase):
 req={'media_type':'movie','title':'Example Film','year':2024,'quality':'1080p','profile':{}}
 def test_local_search_runs_only_after_every_add_on_failed_and_is_never_default_in_tests(self):
  t=Transport({'pov':[],'prism':ConnectionError()});calls=[]
  def local(request,cancel=None,timeout=0):calls.append(1);return 'ok',[{'provider':'local','name':'Example.Film.2024.1080p','torrent_hash':'a'*40,'magnet':'magnet:?xt=urn:btih:'+'a'*40}]
  self.assertEqual(f.search(self.req,transport=t),[]);self.assertEqual(calls,[])
  self.assertEqual(f.search(self.req,transport=t,independent=local)[0]['provider'],'local');self.assertEqual(calls,[1])
  ok=Transport({'pov':[{'name':'Example.Film.2024.1080p.mkv','quality':'1080p','url':'https://fixture.invalid/m.mkv','size':1,'seeders':0}]})
  f.search(self.req,transport=ok,independent=local);self.assertEqual(calls,[1],'an add-on result means no local search')
 def test_local_excluded_cancel_and_resolve_uses_the_magnet(self):
  t=Transport({})
  def local(request,cancel=None,timeout=0):return 'canceled',[]
  self.assertEqual(f.search(self.req,transport=t,independent=local,exclude=('local',)),[])
  with self.assertRaises(f.Canceled):f.search(self.req,transport=t,independent=local)
  cand=dict(f.normalize({'name':'Example.Film.2024.1080p','torrent_hash':'a'*40,'magnet':'magnet:?xt=urn:btih:'+'a'*40,'seeders':4},'local'))
  cand['magnet']='magnet:?xt=urn:btih:'+'a'*40
  self.assertEqual(f.resolve(cand,dict(self.req,purpose='download'),transport=t),cand['magnet'])

if __name__=='__main__':unittest.main()

"""Independent site adapters (roadmap step 9): synthetic pages in each site's documented JSON format; fail one backend at a time."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json,sys,unittest
from pathlib import Path
import shared_files
sys.path.insert(0,str(shared_files.LIB))
import independent_sites as s, source_contract as c, source_health as sh
import torrent_gate  # noqa: E402
torrent_gate.needed = lambda profile=None: False      # these tests are about the adapters, on fake pages; the torrent gate has its own tests (test_torrent_gate.py)
sys.path.insert(0,str(Path(__file__).resolve().parent))
from fixtures_site_captures import CAPTURES

H=lambda n:('%040x'%n)
MOVIE={'media_type':'movie','title':'Example Film','year':2024,'imdb':'tt1234567','profile':{}}
EP={'media_type':'episode','show_title':'Example Show','title':'Example Show','year':2020,'season':2,'episode':5,'imdb':'tt7654321','profile':{}}
def apibay(*rows):return json.dumps([{'id':str(i),'name':n,'info_hash':h,'seeders':str(sd),'size':str(sz)} for i,(n,h,sd,sz) in enumerate(rows,1)])
NONE=json.dumps([{'id':'0','name':'No results returned','info_hash':'0'*40,'seeders':'0','size':'0'}])
def yts(*movies):return json.dumps({'status':'ok','data':{'movie_count':len(movies),'movies':[{'title':t,'year':y,'torrents':[{'hash':h,'quality':q,'type':'web','seeds':sd,'size_bytes':sz} for (h,q,sd,sz) in tor]} for (t,y,tor) in movies]}})
def eztv(*rows):return json.dumps({'torrents':[{'filename':n,'hash':h,'seeds':sd,'size_bytes':sz,'season':str(se),'episode':str(ep)} for (n,h,sd,sz,se,ep) in rows]})
def knaben(*rows):return json.dumps({'hits':[{'title':n,'hash':h,'seeders':sd,'bytes':sz} for (n,h,sd,sz) in rows]})
LEET_LIST='<table><tbody></tbody></table>'

class Fetch:
 """host -> page text, or an Exception; records every URL."""
 def __init__(s_,pages):s_.pages=pages;s_.calls=[]
 def __call__(s_,url,timeout):
  s_.calls.append(url)
  for host,v in s_.pages.items():
   if url.startswith(host):
    if isinstance(v,Exception):raise v
    return v
  raise ConnectionError('no fixture')
def pages(movie=True):
 if movie:return {'https://apibay.org':apibay(('Example.Film.2024.1080p.WEB-DL.x264',H(1),50,2e9),('Example.Film.2019.1080p',H(2),99,2e9),('Other.Film.2024.1080p',H(3),99,2e9)),
  'https://movies-api.accel.li':yts(('Example Film',2024,[(H(4),'1080p',30,1.5e9),(H(1),'720p',5,1e9)]),('Example Film',2019,[(H(5),'1080p',80,1e9)])),
  'https://eztvx.to':ConnectionError(),'https://api.knaben.org':knaben(('Example.Film.2024.1080p.BluRay',H(1),70,3e9),('Example.Film.2024.2160p.WEB',H(12),15,9e9),('Example.Film.2023.1080p',H(13),99,1e9)),'https://1337x.to':LEET_LIST}
 return {'https://apibay.org':apibay(('Example.Show.S02E05.1080p.WEB',H(6),20,1e9),('Example.Show.S02E04.1080p.WEB',H(7),99,1e9),('Example.Show.S02.COMPLETE.1080p',H(8),99,9e9)),
  'https://eztvx.to':eztv(('Example.Show.S02E05.720p.HDTV.x264-GRP',H(9),12,5e8,2,5),('Example.Show.S02E04.720p.HDTV',H(10),90,5e8,2,4),('Example.Show.S02E05.mislabeled.S09E09',H(11),90,5e8,2,6)),
  'https://movies-api.accel.li':yts(),'https://api.knaben.org':knaben(('Example.Show.S02E05.2160p.WEB-DL',H(14),8,4e9),('Example.Show.S02E06.1080p',H(15),90,1e9)),'https://1337x.to':LEET_LIST}

class Parsers(unittest.TestCase):
 def test_apibay_placeholder_and_layout_change(self):
  self.assertEqual(s.Apibay().parse(NONE,MOVIE),[])
  with self.assertRaises(ValueError):s.Apibay().parse('{"error":1}',MOVIE)
  with self.assertRaises(ValueError):s.Apibay().parse('[{"x":1}]',MOVIE)
 def test_yts_layout_and_names(self):
  rows=s.Yts().parse(yts(('Example Film',2024,[(H(4),'1080p',30,1.5e9)])),MOVIE);self.assertEqual(rows[0]['name'],'Example.Film.2024.1080p.WEB.x264-YTS')
  with self.assertRaises(ValueError):s.Yts().parse('{"status":"error"}',MOVIE)
 def test_eztv_requires_imdb_and_site_numbers(self):
  self.assertFalse(s.Eztv().applies(dict(EP,imdb='')));self.assertFalse(s.Eztv().applies(MOVIE));self.assertTrue(s.Eztv().applies(EP))
  self.assertEqual([r['name'] for r in s.Eztv().parse(eztv(('A.S02E05',H(1),1,1,2,5),('B',H(2),1,1,2,4)),EP)],['A.S02E05'])
 def test_torrentio_and_torrents_csv_real_shapes(self):
  tio=json.dumps({'streams':[{'name':'Torrentio\n4k','title':'Big Buck Bunny 4K WEB-DL 2160p\n\U0001F464 7 \U0001F4BE 531.71 MB \u2699\ufe0f MagnetDL','infoHash':'69033cebd0f892bf7e9181b8002923936b9ac604','fileIdx':0},{'title':'no hash','infoHash':''}]})
  rows=s.Torrentio().parse(tio,MOVIE)
  self.assertEqual([(r['name'],r['torrent_hash'],r['seeders']) for r in rows],[('Big Buck Bunny 4K WEB-DL 2160p','69033cebd0f892bf7e9181b8002923936b9ac604',7)])
  self.assertGreater(rows[0]['size'],5e8)
  self.assertTrue(s.Torrentio().plan(MOVIE)[0].endswith('/stream/movie/tt1234567.json'))
  self.assertTrue(s.Torrentio().plan(EP)[0].endswith('/stream/series/tt7654321:2:5.json'))
  self.assertFalse(s.Torrentio().applies(dict(MOVIE,imdb='')))
  for bad in ('{"streams":3}','[]'):
   with self.assertRaises(ValueError):s.Torrentio().parse(bad,MOVIE)
  csv=json.dumps({'torrents':[{'infohash':'dd8255ecdc7ca55fb0bbf81323d87062db1f6d1c','name':'Big Buck Bunny','size_bytes':276445467,'seeders':348}],'next':1})
  r=s.TorrentsCsv().parse(csv,MOVIE)[0];self.assertEqual((r['torrent_hash'],r['seeders']),('dd8255ecdc7ca55fb0bbf81323d87062db1f6d1c',348))
  with self.assertRaises(ValueError):s.TorrentsCsv().parse('{"torrents":"x"}',MOVIE)
  self.assertTrue(s.TorrentsCsv().plan(MOVIE)[0].endswith('q=Example+Film'),'a year hides every hit in this index');self.assertTrue(s.TorrentsCsv().plan(EP)[0].endswith('S02E05'))

 def test_knaben_layout_and_rows(self):
  self.assertEqual(s.Knaben().parse(knaben(('Example.Film.2024',H(1),5,1)),MOVIE)[0]['torrent_hash'],H(1))
  with self.assertRaises(ValueError):s.Knaben().parse('{"hits":3}',MOVIE)
  self.assertIn('c=3000000',s.Knaben().plan(MOVIE)[0]);self.assertIn('c=2000000',s.Knaben().plan(EP)[0])
 def test_zero_hash_and_bad_numbers_dropped(self):
  self.assertEqual(s.Apibay().parse(apibay(('Example.Film.2024',H(0),5,1)),MOVIE),[])
  self.assertEqual(s.Apibay().parse(apibay(('Example.Film.2024',H(1),'x','y')),MOVIE)[0]['seeders'],0)

class Search(unittest.TestCase):
 def setUp(self):
  # These captures exercise the original adapters; the native pack has its own fixtures.
  from unittest.mock import patch
  import stream_providers
  import provider_upstreams
  p=patch.object(stream_providers,'off_keys',return_value=set(provider_upstreams.PACK)-{'dmm'})
  p.start();self.addCleanup(p.stop)
 def test_movie_merges_and_dedupes_by_hash_and_rejects_wrong_matches(self):
  fx=Fetch(pages());out,found,report=s.search_all(MOVIE,fetch=fx)
  self.assertEqual(out,c.OK);names=[i['name'] for i in found]
  self.assertEqual(sorted(i['torrent_hash'] for i in found),[H(1),H(4),H(12)]);self.assertNotIn(H(2),[i['torrent_hash'] for i in found])
  self.assertEqual(found[0]['torrent_hash'],H(1),'best-seeded first, one row for a hash two sites share');self.assertEqual(found[0]['seeders'],70)
  self.assertEqual({k:report[k] for k in ('apibay','yts','knaben','1337x')},{'apibay':c.OK,'yts':c.OK,'knaben':c.OK,'1337x':c.EMPTY});self.assertNotIn('eztv',report,'eztv is TV only')
  self.assertTrue(all(i['magnet'].startswith('magnet:?xt=urn:btih:') and 'download' in i['capabilities'] for i in found))
 def test_episode_exact_numbers_only(self):
  out,found,report=s.search_all(EP,fetch=Fetch(pages(False)))
  # S02E04 and the site-mislabelled row are out; a pack for the right season stays (source_match's existing rule), a wrong-season pack would not.
  self.assertEqual(sorted(i['torrent_hash'] for i in found),sorted([H(14),H(6),H(8),H(9)]));self.assertNotIn('yts',report)
 def test_each_site_failing_alone_leaves_the_others_unchanged(self):
  for failing in ('apibay','yts','knaben'):
   host={'apibay':'https://apibay.org','yts':'https://movies-api.accel.li','knaben':'https://api.knaben.org'}[failing];p=pages();p[host]=TimeoutError()
   fx=Fetch(p);out,found,report=s.search_all(MOVIE,fetch=fx)
   self.assertEqual(report[failing],c.TIMEOUT,failing);self.assertEqual(out,c.OK)
   self.assertTrue(found and all(i['site']!=failing for i in found),'the other family still answers and nothing comes from the failed one')
 def test_disabled_site_is_never_requested_by_anyone(self):
  for site,host in (('apibay','https://apibay.org'),('yts','https://movies-api.accel.li'),('knaben','https://api.knaben.org'),('1337x','https://1337x.to')):
   fx=Fetch(pages());out,found,report=s.search_all(MOVIE,fetch=fx,disabled=(site,))
   self.assertFalse(any(u.startswith(host) for u in fx.calls),site);self.assertNotIn(site,report)
  fx=Fetch(pages(False));s.search_all(EP,fetch=fx,disabled=('eztv',));self.assertFalse(any('eztvx' in u for u in fx.calls))
 def test_all_sites_failing_gives_a_typed_outcome_not_empty(self):
  p={h:ConnectionError() for h in ('https://apibay.org','https://movies-api.accel.li','https://eztvx.to','https://api.knaben.org','https://1337x.to')}
  out,found,report=s.search_all(MOVIE,fetch=Fetch(p));self.assertEqual((out,found),(c.OFFLINE,[]));self.assertEqual(set(report.values()),{c.OFFLINE})
 def test_changed_layout_everywhere_is_unsupported(self):
  p={'https://apibay.org':'{"x":1}','https://movies-api.accel.li':'<html>','https://api.knaben.org':'{"x":1}','https://1337x.to':'<html>'}
  out,found,report=s.search_all(MOVIE,fetch=Fetch(p));self.assertEqual(out,c.UNSUPPORTED)
 def test_cancel_and_ineligible(self):
  fx=Fetch(pages());self.assertEqual(s.search_all(MOVIE,fetch=fx,cancel=lambda:True)[0],c.CANCELED)
  self.assertEqual(s.search_all({'media_type':'movie','title':'X','profile':{}},fetch=Fetch({}))[0],c.UNSUPPORTED)
 def test_coverage_table_matches_the_adapters(self):
  self.assertEqual(set(s.COVERAGE),set(s.SITES))

BBB={'media_type':'movie','title':'Big Buck Bunny','year':2008,'profile':{}}
ONE={'media_type':'episode','show_title':'One Piece','title':'One Piece','year':1999,'season':23,'episode':6,'profile':{}}
class RealCaptures(unittest.TestCase):
 """Excerpts of real pages captured 2026-11-26: they prove each parser against the sites' actual markup at that date, not that the markup stays."""
 def test_each_parser_reads_its_real_page(self):
  want={'bitsearch':(BBB,'dd8255ecdc7ca55fb0bbf81323d87062db1f6d1c','Big Buck Bunny',48),
   'torrentdownload':(BBB,'c39fe3eefbdb62da9c27eb6398ff4a7d2e26e7ab','Big Buck Bunny BDRip XviD MEDiC',161),
   'limetorrents':(BBB,'3180e68a4ec7c6f181cdba8cb37b2d3ac8e50ae2','Big Buck Bunny trailer',7),
   'kick4ss':(BBB,'5b8c29a1e13d409422089cf113851dec9e2f4e97','Big Buck Bunny 4K UHD HFR 60 fps FLAC WEBRip 2160p X265 ZMachine',1),
   'nyaa':(ONE,'829226a0bfb3e1d42c5f007da6027f7912d4f3b6','[AnoZu] One Piece S23E06 1080p CR WEB-DL Dual-Audio DDP 2.0 H.264',197)}
  adapters={a.name:a for a in s.SIMPLE}
  for name,(req,h,title,seeds) in want.items():
   rows=adapters[name].parse(CAPTURES[name],req)
   self.assertEqual(len(rows),2,name);self.assertEqual((rows[0]['torrent_hash'],rows[0]['name'],rows[0]['seeders']),(h,title,seeds),name);self.assertGreater(rows[0]['size'],1e6,name)
 def test_real_pages_end_to_end_apply_the_strict_identity_check(self):
  # A real page for Big Buck Bunny has no row that is verifiably the 2008 film by name alone (no year in the names), so none passes.
  p={'https://bitsearch.eu':CAPTURES['bitsearch'],'https://www.torrentdownload.info':CAPTURES['torrentdownload'],'https://www.limetorrents.lol':CAPTURES['limetorrents'],s.Kick().host:CAPTURES['kick4ss']}
  out,found,report=s.search_all(BBB,fetch=Fetch(p),disabled=('apibay','yts','knaben','1337x'))
  self.assertEqual(found,[]);self.assertTrue(all(report[k]==c.EMPTY for k in ('bitsearch','torrentdownload','limetorrents','kick4ss')),report)
  out,found,report=s.search_all(ONE,fetch=Fetch({'https://nyaa.si':CAPTURES['nyaa']}),disabled=('apibay','knaben','1337x','bitsearch','torrentdownload','limetorrents','kick4ss','eztv'))
  self.assertEqual([i['torrent_hash'] for i in found],['829226a0bfb3e1d42c5f007da6027f7912d4f3b6'],'only the exact S23E06 row; S01E1161 is another episode')
 def test_bitsearch_reads_the_seeders_in_their_own_span(self):
  # 2026-12-27: the number sits in one more span than in the capture above. An invented card in that form.
  card=('<li class="torrent-result-card"><h3><a href="/t/1">Some Film 2000</a></h3><a href="/download/torrent/'+'a'*40+'">get</a>'
        '<span class="font-medium"><span data-swarm-id="x" data-swarm-field="seeders">1,805</span></span>\n <span>seeders</span>'
        '<span class="font-medium"><span data-swarm-id="x" data-swarm-field="leechers">135</span></span> <span>leechers</span></li>')
  self.assertEqual([r['seeders'] for r in s.Bitsearch().parse(card,BBB)],[1805])
 def test_changed_layout_per_family_is_unsupported_and_feed_tricks_rejected(self):
  for a in (s.Bitsearch(),s.TorrentDownload(),s.Lime(),s.Kick()):
   with self.assertRaises(ValueError):a.parse('<html>redesigned</html>',BBB)
  with self.assertRaises(ValueError):s.Nyaa().parse('<html>',ONE)
  with self.assertRaises(ValueError):s.Nyaa().parse('<rss><!DOCTYPE x [<!ENTITY a "b">]></rss>',ONE)
 def test_kick4ss_tries_its_other_domains_when_one_is_refused(self):
  # ISSUE-646: one domain answered HTTP 403 on the phone (build 1057) while other domains of the same site answer; the first that answers wins and is tried first next time.
  import urllib.error
  asked=[]
  def fetch(url,timeout):
   asked.append(url)
   if url.startswith(('https://kickasstorrents.id','https://kkat.net')):raise urllib.error.HTTPError(url,403,'Forbidden',None,None)
   return CAPTURES['kick4ss']
  k=s.Kick();rows=s._one(k,BBB,fetch,1e9,lambda:0)
  self.assertEqual(len(rows),2);self.assertEqual([u.split('/usearch')[0] for u in asked],['https://kickasstorrents.id','https://kkat.net','https://kickasstorrents.bz'])
  self.assertEqual(k.order()[0],'https://kickasstorrents.bz');asked.clear();s._one(k,BBB,fetch,1e9,lambda:0)
  self.assertEqual(len(asked),1,'the domain that worked is asked first')
  def all_refused(url,timeout):raise urllib.error.HTTPError(url,403,'Forbidden',None,None)
  with self.assertRaises(urllib.error.HTTPError):s._one(s.Kick(),BBB,all_refused,1e9,lambda:0)
 def test_nyaa_only_for_episodes(self):
  self.assertTrue(s.Nyaa().applies(ONE));self.assertFalse(s.Nyaa().applies(BBB))

import time as _time
class Early(unittest.TestCase):
 def slow_pages(self):
  p=pages();return p
 def test_a_slow_site_does_not_hold_up_enough_candidates(self):
  old=(s.GRACE,s.EARLY_CANDIDATES);s.GRACE=.3;s.EARLY_CANDIDATES=2;self.addCleanup(lambda:(setattr(s,'GRACE',old[0]),setattr(s,'EARLY_CANDIDATES',old[1])))
  base=Fetch(pages())
  def fetch(url,timeout):
   if url.startswith('https://bitsearch.eu'):_time.sleep(2.0);return base.pages['https://apibay.org'] if False else '<x/>'
   return base(url,timeout)
  h=sh.Health('',lambda:1e6);t0=_time.time();out,found,rep=s.search_all(MOVIE,fetch=fetch,health=h);took=_time.time()-t0
  self.assertEqual(out,c.OK);self.assertLess(took,1.5,'returned without waiting two seconds for bitsearch');self.assertEqual(rep['bitsearch'],'pending')
  self.assertEqual(h.state('bitsearch'),'unknown','a site that was merely late is not penalised')
 def test_with_too_few_candidates_it_still_waits_for_the_slow_site(self):
  old=(s.GRACE,s.EARLY_CANDIDATES);s.GRACE=.2;s.EARLY_CANDIDATES=50;self.addCleanup(lambda:(setattr(s,'GRACE',old[0]),setattr(s,'EARLY_CANDIDATES',old[1])))
  base=Fetch(pages());done=[]
  def fetch(url,timeout):
   if url.startswith('https://bitsearch.eu'):_time.sleep(.8);done.append(1);return CAPTURES['bitsearch']
   return base(url,timeout)
  out,found,rep=s.search_all(MOVIE,fetch=fetch);self.assertTrue(done);self.assertNotEqual(rep['bitsearch'],'pending')
 def test_on_early_gets_the_candidates_in_hand_once_when_the_grace_starts(self):
  old=(s.GRACE,s.EARLY_CANDIDATES);s.GRACE=.2;s.EARLY_CANDIDATES=2;self.addCleanup(lambda:(setattr(s,'GRACE',old[0]),setattr(s,'EARLY_CANDIDATES',old[1])))
  seen=[];out,found,rep=s.search_all(MOVIE,fetch=Fetch(pages()),on_early=seen.append)
  self.assertEqual(len(seen),1);self.assertGreaterEqual(len(seen[0]),2)
  def boom(items):raise RuntimeError('x')
  self.assertEqual(s.search_all(MOVIE,fetch=Fetch(pages()),on_early=boom)[0],c.OK)   # a failing callback never breaks the search
 def weak(self):
  p=pages();p['https://apibay.org']=apibay(*[('Example.Film.2024.1080p.WEB-DL.x264',H(n),1,2e9) for n in (1,2,3)])
  p['https://api.knaben.org']=knaben(*[('Example.Film.2024.1080p.BluRay',H(n),1,3e9) for n in (4,5,6)]);p['https://movies-api.accel.li']=yts();return p
 def test_five_weak_rows_do_not_end_the_search_while_slower_sites_may_still_answer(self):   # owner, log 1fecf60d: the search stopped on knaben's five one-peer rows with 17 sites unasked
  old=(s.GRACE,s.EARLY_CANDIDATES,s.PATIENT);s.GRACE=.2;s.EARLY_CANDIDATES=2;s.PATIENT=3.0;self.addCleanup(lambda:(setattr(s,'GRACE',old[0]),setattr(s,'EARLY_CANDIDATES',old[1]),setattr(s,'PATIENT',old[2])))
  base=Fetch(self.weak());done=[]
  def fetch(url,timeout):
   if url.startswith('https://bitsearch.eu'):_time.sleep(.9);done.append(1);return CAPTURES['bitsearch']
   return base(url,timeout)
  out,found,rep=s.search_all(MOVIE,fetch=fetch);self.assertTrue(done);self.assertNotEqual(rep['bitsearch'],'pending')
 def test_the_patience_ends_the_wait_for_slow_sites(self):
  from unittest.mock import patch
  pc=patch.object(s,'os');pc.start().name='nt';self.addCleanup(pc.stop)
  old=(s.GRACE,s.EARLY_CANDIDATES,s.PATIENT);s.GRACE=.2;s.EARLY_CANDIDATES=2;s.PATIENT=.6;self.addCleanup(lambda:(setattr(s,'GRACE',old[0]),setattr(s,'EARLY_CANDIDATES',old[1]),setattr(s,'PATIENT',old[2])))
  base=Fetch(self.weak())
  def fetch(url,timeout):
   if url.startswith('https://bitsearch.eu'):_time.sleep(3.0);return '<x/>'
   return base(url,timeout)
  t0=_time.time();out,found,rep=s.search_all(MOVIE,fetch=fetch);self.assertLess(_time.time()-t0,2.0);self.assertEqual(rep['bitsearch'],'pending')
 def test_every_site_is_asked_at_once(self):
  self.assertGreaterEqual(s.MAX_WORKERS,len(s.SIMPLE)+1)
 def test_nothing_pending_when_everything_answers_fast(self):
  out,found,rep=s.search_all(MOVIE,fetch=Fetch(pages()));self.assertNotIn('pending',rep.values())

class MoreSites(unittest.TestCase):
 def test_stremio_style_sites_read_title_or_description_and_filename(self):
  body=json.dumps({'streams':[{'name':'X\n1080p','description':'\U0001F4C4 Example Film 2024 1080p WEB.mkv\n\U0001F4BE 2.00 GiB   \U0001F465 9 seeders','infoHash':H(1)},
   {'name':'X','title':'Example Film\n\U0001F464 4 \U0001F4BE 1.5 GB','infoHash':H(2),'behaviorHints':{'filename':'Example.Film.2024.720p.mkv'}},{'infoHash':'','description':'none'}]})
  for site in (s.TorrentsDb(),s.Meteor()):
   rows=site.parse(body,MOVIE);self.assertEqual([r['torrent_hash'] for r in rows],[H(1),H(2)])
   self.assertEqual((rows[0]['seeders'],rows[1]['seeders']),(9,4));self.assertGreater(rows[0]['size'],2e9)
   self.assertTrue(site.plan(EP)[0].endswith('/stream/series/tt7654321:2:5.json'));self.assertFalse(site.applies(dict(MOVIE,imdb='')))
   for bad in ('[]','{"streams":3}','{"streams":[1]}'):
    with self.assertRaises(ValueError):site.parse(bad,MOVIE)
 def test_zilean_reads_its_list_and_plans_by_year_or_episode(self):
  z=s.Zilean();body=json.dumps([{'raw_title':'Example Film 2024 1080p','info_hash':H(3),'size':'1000000000'},{'raw_title':'no hash','info_hash':''}])
  rows=z.parse(body,MOVIE);self.assertEqual(len(rows),1);self.assertEqual(rows[0]['torrent_hash'],H(3));self.assertGreater(rows[0]['seeders'],0)
  self.assertIn('Year=2024',z.plan(MOVIE)[0]);self.assertIn('Season=2&Episode=5',z.plan(EP)[0])
  with self.assertRaises(ValueError):z.parse('{"a":1}',MOVIE)
 def test_rutor_reads_magnet_size_and_seeders_and_flags_a_changed_layout(self):
  row='<tr class="gai"><td>x</td><td ><a class="downgif" href="//d/1"></a><a href="magnet:?xt=urn:btih:%s&dn=x"><img/></a>\n<a href="/torrent/1/example">Example Film (2024) WEB 1080p</a></td><td align="right">1<img/></td>\n<td align="right">1.50&nbsp;GB</td><td align="center"><span class="green"><img src="a/arrowup.gif" alt="S" />&nbsp;31</span></td></tr>'%H(4)
  r=s.Rutor();rows=r.parse('<html><table>'+row+'</table></html>',MOVIE)
  self.assertEqual((rows[0]['torrent_hash'],rows[0]['seeders']),(H(4),31));self.assertGreater(rows[0]['size'],1.4e9)
  with self.assertRaises(ValueError):r.parse('<html>blocked</html>',MOVIE)
 def test_the_new_sites_are_listed_and_covered(self):
  for name in ('torrentsdb','meteor','zilean','rutor'):self.assertIn(name,s.SITES);self.assertIn(name,s.COVERAGE)

class FiveMore(unittest.TestCase):
 def test_comet_has_no_seeder_count_so_a_listed_release_counts_as_one(self):
  body=json.dumps({'streams':[{'name':'C 1080p','description':'\U0001F4C4 Example.Film.2024.1080p.mkv\n\U0001F4BE 2 GB','infoHash':H(5),'behaviorHints':{'filename':'Example.Film.2024.1080p.mkv','videoSize':2000000000}}]})
  r=s.Comet().parse(body,MOVIE);self.assertEqual(r[0]['seeders'],1);self.assertGreater(r[0]['size'],1.9e9)
 def test_torz_reads_json_and_survives_an_answer_cut_at_the_size_limit(self):
  item=lambda n,h:'{"hash": "%s", "name": "Example Film 2024 %d", "size": 123, "indexer": "", "src": "dht", "category": "movie", "seeders": 7, "files": [{"p": "/a", "i": 0}]}'%(h,n)
  whole='{"data": {"items": [%s, %s]}}'%(item(1,H(6)),item(2,H(7)))
  self.assertEqual([x['torrent_hash'] for x in s.Torz().parse(whole,MOVIE)],[H(6),H(7)])
  cut=whole[:whole.index(H(7))+40]       # the second item is cut off inside its hash
  rows=s.Torz().parse(cut,MOVIE);self.assertEqual([x['torrent_hash'] for x in rows],[H(6)]);self.assertEqual(rows[0]['seeders'],7)
  with self.assertRaises(ValueError):s.Torz().parse('{"x":1}',MOVIE)
  with self.assertRaises(ValueError):s.Torz().parse('not json at all',MOVIE)
 def test_torznab_feeds_bitmagnet_and_torlock(self):
  feed=lambda extra:'<?xml version="1.0"?><rss version="2.0" xmlns:torznab="http://torznab.com/schemas/2015/feed"><channel><title>t</title><item><title>Example Film 2024 1080p</title><guid>%s</guid><size>1500000000</size>%s</item><item><title>no hash</title><guid>x</guid></item></channel></rss>'%(H(8),extra)
  bm=s.BitMagnet().parse(feed('<torznab:attr name="infohash" value="%s"/>'%H(8)),MOVIE);self.assertEqual((bm[0]['torrent_hash'],bm[0]['seeders']),(H(8),1))
  tl=s.Torlock().parse(feed('<torznab:attr name="infohash" value="%s"/><torznab:attr name="seeders" value="574"/>'%H(8)),MOVIE);self.assertEqual(tl[0]['seeders'],574);self.assertEqual(len(tl),1)
  for site in (s.BitMagnet(),s.Torlock()):
   for bad in ('<html>blocked</html>','not xml'):
    with self.assertRaises(ValueError):site.parse(bad,MOVIE)
  self.assertIn('imdbid=tt7654321&season=2&ep=5',s.BitMagnet().plan(EP)[0]);self.assertFalse(s.BitMagnet().applies(dict(MOVIE,imdb='')))
  self.assertIn('t=tvsearch',s.Torlock().plan(EP)[0])
 def test_torrentgalaxy_reads_posts(self):
  body=json.dumps({'count':1,'results':[{'n':'Example Film 2024 1080p','s':1500000000,'se':12,'h':H(9)},{'n':'x','h':''}]})
  r=s.TorrentGalaxy().parse(body,MOVIE);self.assertEqual((len(r),r[0]['seeders'],r[0]['torrent_hash']),(1,12,H(9)))
  with self.assertRaises(ValueError):s.TorrentGalaxy().parse('{"a":1}',MOVIE)
 def test_all_listed(self):
  for name in ('comet','torz','bitmagnet','torlock','torrentgalaxy'):self.assertIn(name,s.SITES);self.assertIn(name,s.COVERAGE)

class Torrentz2Test(unittest.TestCase):
 def test_reads_a_list_row_and_flags_a_changed_layout(self):
  row='<dl><dt><a href="/x">Example Film 2024</a></dt><dd><span><a href="magnet:?xt=urn:btih:%s&amp;dn=Example.Film.2024.1080p&amp;tr=udp://t">m</a></span><span>3 days</span><span>1.5 GB</span><span>1,204</span></dd></dl>'%H(10)
  r=s.Torrentz2().parse('<html>'+row+'</html>',MOVIE)
  self.assertEqual((r[0]['torrent_hash'],r[0]['name'],r[0]['seeders']),(H(10),'Example.Film.2024.1080p',1204));self.assertGreater(r[0]['size'],1.4e9)
  with self.assertRaises(ValueError):s.Torrentz2().parse('<html>blocked</html>',MOVIE)
  self.assertIn('torrentz2',s.SITES)

if __name__=='__main__':unittest.main()

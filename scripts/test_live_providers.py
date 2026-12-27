"""Live providers (DEC-104): the built-in free providers, the Spokane station pages, stream health and source order. Small fixtures, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys,tempfile,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'migration/bundled-bootstrap/resources/lib'))
sys.dont_write_bytecode=True
import live_health as lh,live_playlist as lp,live_providers as pv,live_tv as lt,live_view as lv

PAGE='<script>var u="https://video.tegnaone.com/krem/live/v1/master/abc/index.m3u8?ad=1";var b="https://video.tegnaone.com/krem/live/v1/master/abc/index.m3u8";var x="https://cdn.other.com/other/live.m3u8"</script>'
def req_for(pages):
 def req(url,*a):
  if url in pages:
   v=pages[url]
   if isinstance(v,Exception):raise v
   return v.encode()
  if url.endswith('.m3u') and 'plutotv' in url:return b'#EXTM3U\n#EXTINF:-1 tvg-id="p1" group-title="News",CNN Headlines\nhttps://jmp2.uk/plu-1.m3u8\n#EXTINF:-1 tvg-id="p2" group-title="News",Blocked (geo-blocked)\nhttps://x/2.m3u8\n'
  raise OSError('no '+url)
 return req

class Catalog(unittest.TestCase):
 def test_sports_list_includes_provider_channels_by_name(self):
  import live_playlist as lp
  chans=[{'name':'CBS Sports HQ','group':'Sports'},{'name':'NFL Channel','group':'Undefined'},{'name':'NBC Sports','group':''},{'name':'CNN','group':'News'}]
  self.assertEqual([c['name'] for c in lp.sports(chans)],['CBS Sports HQ','NFL Channel','NBC Sports'])
 def test_every_provider_is_on_until_switched_off(self):
  d={};self.assertEqual({p['provider'] for p in pv.entries(d)},set(pv.IDS))
  self.assertNotIn('pluto',{p['provider'] for p in pv.entries({'providers_off':['pluto']})});self.assertEqual(pv.entries({'providers_all_off':True}),[])
 def test_unsupported_providers_are_not_listed(self):
  for k in pv.UNSUPPORTED:self.assertNotIn(k,pv.IDS)
  for p in pv.PROVIDERS:self.assertNotRegex(p['url'],r'token|X-Plex')
 def test_geo_blocked_streams_are_dropped(self):
  self.assertFalse(pv.usable({'quality':'1080p [Geo-blocked]'}));self.assertTrue(pv.usable({'quality':'720p'}))

class Stations(unittest.TestCase):
 def krem(self):return next(s for s in pv.STATIONS if s['key']=='krem')
 def test_page_scrape_prefers_the_bare_address_and_ignores_other_hosts(self):
  self.assertEqual(pv.find_stream(PAGE,self.krem()),'https://video.tegnaone.com/krem/live/v1/master/abc/index.m3u8');self.assertEqual(pv.find_stream('<p>none</p>',self.krem()),'')
 def test_station_address_is_kept_then_falls_back_to_last_good_then_seed(self):
  d=tempfile.mkdtemp();ok=req_for({'https://www.krem.com/':PAGE})
  SP=pv.stations_for('Spokane');u=pv.station_urls(d,ok,now=1000.0,stations=SP);self.assertIn('abc/index.m3u8',u['krem']);self.assertEqual(u['kxly'],next(s['seed'] for s in pv.STATIONS if s['key']=='kxly'))
  down=req_for({});self.assertEqual(pv.station_urls(d,down,now=1000.0+3600,stations=SP)['krem'],u['krem'])         # still fresh: no request
  self.assertEqual(pv.station_urls(d,down,now=1000.0+7*3600,stations=SP)['krem'],u['krem'])                         # page down: last good
  self.assertEqual(pv.station_urls(tempfile.mkdtemp(),down,now=5.0,stations=SP)['krem'],self.krem()['seed'])        # never seen: the verified seed
 def test_a_rotated_address_is_found_again_after_a_failure(self):
  d=tempfile.mkdtemp();pv.station_urls(d,req_for({'https://www.krem.com/':PAGE}),now=1000.0,stations=pv.stations_for('Spokane'))
  new=PAGE.replace('/abc/','/xyz/');req=req_for({'https://www.krem.com/':new});old=pv.station_urls(d,req_for({'https://www.krem.com/':PAGE}),now=1001.0,force=True,stations=pv.stations_for('Spokane'))['krem']
  self.assertIn('/abc/',old);self.assertIn('/xyz/',pv.refresh_station(d,req,old,now=1002.0));self.assertEqual(pv.refresh_station(d,req,'https://nowhere/x.m3u8'),'')
 def test_stations_have_the_names_people_know_and_are_not_labelled_as_the_network(self):
  names=[c['name'] for c in pv.station_channels(tempfile.mkdtemp(),req_for({}),now=1.0,area='Spokane, WA')];self.assertEqual(len(names),3);self.assertTrue(all(c in ' '.join(names) for c in ('KREM','KXLY','KHQ')))
  self.assertTrue(all(n['group']=='Local news' for n in pv.station_channels(tempfile.mkdtemp(),req_for({}),now=1.0,area='Spokane, WA')))

class Logos(unittest.TestCase):
 def test_the_station_logo_is_its_largest_touch_icon_as_a_full_address(self):
  html='<link rel="icon" href="/f.ico"><link rel="apple-touch-icon" sizes="120x120" href="/a120.png"><link rel="apple-touch-icon" sizes="180x180" href="/a180.png?x=1&amp;y=2"><link rel="icon" href="/m.svg">'
  self.assertEqual(pv.find_logo(html,'https://www.king5.com/'),'https://www.king5.com/a180.png?x=1&y=2');self.assertEqual(pv.find_logo('<p>x</p>','https://a/'),'')
 def test_station_rows_carry_the_logo_the_page_named_and_the_network(self):
  d=tempfile.mkdtemp();page=PAGE+'<link rel="apple-touch-icon" href="/logo.png">'
  got=pv.station_channels(d,req_for({'https://www.krem.com/':page}),now=1.0,area='Spokane')
  krem=next(c for c in got if 'KREM' in c['name']);self.assertEqual(krem['quality'],'CBS · Local news')
  self.assertEqual(krem['logo'],pv.ls.LOGOS['krem'])        # a market's hand-checked logo wins over a 16 px icon the page names (2026-12-10: KREM's page names a favicon)
  import live_stations as ls;saved=dict(ls.LOGOS);ls.LOGOS.clear()
  try:
   d2=tempfile.mkdtemp();got=pv.station_channels(d2,req_for({'https://www.krem.com/':page}),now=1.0,area='Spokane')
   self.assertEqual(next(c for c in got if 'KREM' in c['name'])['logo'],'https://www.krem.com/logo.png')    # no checked logo: the page's largest touch icon, as before
  finally:ls.LOGOS.update(saved)

class Spokane(unittest.TestCase):
 def test_the_station_pages_fill_the_local_tab_for_spokane_without_a_new_tab(self):
  d=tempfile.mkdtemp();lt.save(d,{'providers_off':[p for p in pv.IDS if p!='stations']});lv.set_setting(d,'area','Spokane')
  v=lv.build(d,req_for({'https://www.krem.com/':PAGE}),now=1000.0)
  self.assertEqual(v['state'],'ok');self.assertEqual(sorted(k['label'] for k in v['local_news']),['KHQ 6 Spokane (NBC)','KREM 2 Spokane (CBS)','KXLY 4 Spokane (ABC)'])
 def test_other_cities_do_not_get_them(self):
  d=tempfile.mkdtemp();lt.save(d,{'providers_off':[p for p in pv.IDS if p!='stations']});lv.set_setting(d,'area','Chicago')
  self.assertEqual(lv.build(d,req_for({}),now=1000.0).get('local_news',[]),[])
 def test_any_known_city_finds_its_own_stations_by_reading_their_pages(self):
  page=lambda stem:'<script>"https://video.example.net/%s/live/index.m3u8"</script>'%stem
  d=tempfile.mkdtemp();lt.save(d,{'providers_off':[p for p in pv.IDS if p!='stations']});lv.set_setting(d,'area','Seattle, WA')
  v=lv.build(d,req_for({'https://www.king5.com/':page('king5'),'https://www.komonews.com/':page('komo')}),now=1000.0)
  self.assertEqual(sorted(k['label'] for k in v['local_news']),['KING 5 Seattle (NBC)','KOMO 4 Seattle (ABC)'])      # KIRO and Q13 showed no stream: not listed
 def test_market_names_nicknames_and_unknown_areas(self):
  self.assertEqual(pv.market_of('Seattle, WA'),'seattle');self.assertEqual(pv.market_of('nyc'),'new york');self.assertEqual(pv.market_of('Tacoma'),'seattle');self.assertEqual(pv.market_of('Springfield'),'')
  self.assertEqual(pv.stations_for(''),[]);self.assertTrue(all(len(v[1])>=2 for v in __import__('live_stations').MARKETS.values()))

class Health(unittest.TestCase):
 def test_failures_demote_a_source_and_a_day_later_it_is_tried_again(self):
  d=tempfile.mkdtemp();u='https://a/1.m3u8'
  for i in range(lt.DEAD_AFTER):lh.record(d,u,False,now=1000.0+i)
  h=lt.load(d)['health'];self.assertEqual(lh.state(h,u,now=1100.0),2);self.assertEqual(lh.state(h,u,now=1000.0+lh.RETRY_AFTER+60),0)
  lh.record(d,u,True,now=2000.0);self.assertEqual(lh.state(lt.load(d)['health'],u,now=2001.0),0)
 def test_merge_puts_the_healthy_source_first_and_keeps_the_rest_as_fallbacks(self):
  ch=lp.parse_m3u('#EXTM3U\n#EXTINF:-1 group-title="News",CNN Headlines\nhttps://a/1.m3u8\n#EXTINF:-1 group-title="News",CNN Headlines\nhttps://b/2.m3u8\n')
  for c,s in zip(ch,('pluto','samsung')):c['src']=s
  health={lh.key('https://a/1.m3u8'):[0,lt.DEAD_AFTER,1000.0]};m=lv.merge(ch,health,now=1100.0)
  self.assertEqual(len(m),1);self.assertEqual(m[0]['url'],'https://b/2.m3u8');self.assertEqual(m[0]['alts'],['https://a/1.m3u8'])
 def test_probe_needs_a_playlist_with_a_picture(self):
  good=lambda u,*a:b'#EXTM3U\n#EXT-X-STREAM-INF:BANDWIDTH=1\nv.m3u8' if u.endswith('m.m3u8') else b'#EXTM3U\n#EXTINF:4,\nseg.ts\n'
  self.assertTrue(lh.probe('https://x/m.m3u8',good));self.assertFalse(lh.probe('https://x/m.m3u8',lambda u,*a:b'<html>'))
  def bad(u,*a):raise OSError('x')
  self.assertFalse(lh.probe('https://x/m.m3u8',bad))

class Providers(unittest.TestCase):
 def test_provider_channels_are_read_tagged_and_filtered(self):
  d=tempfile.mkdtemp();lt.save(d,{'providers_off':[p for p in pv.IDS if p!='pluto']})
  v=lv.build(d,req_for({}),now=1000.0);self.assertEqual(v['state'],'ok');self.assertEqual([c['label'] for c in v['cards']],['CNN Headlines'])
 def test_the_same_channel_from_two_providers_is_one_card(self):
  ch=[dict(c,src=s) for c,s in zip(lp.parse_m3u('#EXTM3U\n#EXTINF:-1 group-title="News",BBC News (North America)\nhttps://a/1.m3u8\n#EXTINF:-1 group-title="News",BBC News (North America) HD\nhttps://b/2.m3u8\n'),('pluto','roku'))]
  m=lv.merge(ch);self.assertEqual(len(m),1);self.assertEqual(m[0]['ver'],2)
 def test_free_network_owned_channels_are_quick_picks_under_their_own_names(self):
  for n,p in (('ABC News Live','news'),('CBS News 24/7','news'),('NBC News NOW','news'),('NFL Channel',''),('CBS Sports HQ',''),('PBS Kids','kids')):self.assertEqual(lv.pack_of({'name':n}),p,n)
  for n in ('CBS News Boston','Newsmax'):self.assertEqual(lv.pack_of({'name':n}),'',n)

if __name__=='__main__':unittest.main()

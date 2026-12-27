"""Live page redesign (owner-approved mockup, 2026-12-08): the data side. Small fixtures, no network."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import gzip,json,sys,tempfile,time,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'migration/bundled-bootstrap/resources/lib'))
sys.dont_write_bytecode=True
import live_playlist as lp,live_tv as lt,live_view as lv

def m3u(*rows):
 out=['#EXTM3U']
 for i,(name,group,extra) in enumerate(rows):
  out.append('#EXTINF:-1 tvg-id="id%d" tvg-logo="https://x/%d.png" group-title="%s",%s'%(i,i,group,name));out.append('https://s.test/%d.m3u8'%i)
 return '\n'.join(out)

class Names(unittest.TestCase):
 def test_clean_names_drop_prefix_and_hd_tag(self):
  self.assertEqual(lv.clean_name('US| ABC HD'),'ABC');self.assertEqual(lv.clean_name('CNN'),'CNN');self.assertEqual(lv.clean_name('Fox News  FHD'),'Fox News')
 def test_main_channels_match_by_exact_reduced_name(self):
  for name,pack in (('ABC','broadcast'),('ABC HD','broadcast'),('Fox','broadcast'),('Fox News','news'),('CNN (720p)','news'),('Discovery Channel','docs'),('Animal Planet','docs'),
                    ('A&E','docs'),('ESPN2',''),('Cartoon Network','kids'),('HBO East','movies'),('The CW','broadcast')):
   self.assertEqual(lv.pack_of({'name':name}),pack,name)
 def test_lookalikes_are_not_main_channels(self):
  for name in ('CNN Turk','Foxtel','CBS News Boston','Newsmax','Abcdef','Hbomax Fan Channel'):
   self.assertEqual(lv.pack_of({'name':name}),'',name)
 def test_a_stations_and_brand_named_channels_go_under_their_switch(self):   # owner, 2026-12-09: the pills would not switch on because nothing matched exactly
  for name,pack in (('ABC 7 New York','broadcast'),('Fox 5 Atlanta','broadcast'),('NBC 10 Providence MA','broadcast'),('CBS 9 Oklahoma City OK (KWTV-DT1)','broadcast'),
                    ('ABC (WPLG-DT1) Miami FL','broadcast'),('PBS KET2','broadcast'),('Discovery Science','docs'),('History 2','docs'),('A&E Crime 360','docs'),
                    ('AMC Thrillers','movies'),('HBO Boxing','movies')):
   self.assertEqual(lv.pack_of({'name':name}),pack,name)

class Category(unittest.TestCase):
 def test_group_and_name_give_the_category(self):
  c=lambda name,group='':lv.category_of({'name':name,'group':group})
  self.assertEqual(c('Match Day','Sports'),'sports');self.assertEqual(c('CNN'),'news');self.assertEqual(c('Cinema One','Movies'),'movies');self.assertEqual(c('Pony Club','Kids'),'kids')
  self.assertEqual(c('Mystery','Undefined'),'other');self.assertEqual(c('ABC'),'ent');self.assertEqual(c('Fox Sports 1'),'sports')

class Local(unittest.TestCase):
 def test_area_is_a_whole_word_in_the_name_or_group(self):
  self.assertTrue(lv.local_match({'name':'Channel 9 Springfield','group':''},'springfield'));self.assertTrue(lv.local_match({'name':'Evening News','group':'US Springfield'},'Springfield'))
  self.assertFalse(lv.local_match({'name':'Springfieldia TV','group':''},'Springfield'));self.assertFalse(lv.local_match({'name':'Anything','group':''},''));self.assertFalse(lv.local_match({'name':'Ab','group':''},'ab'))

class Merge(unittest.TestCase):
 def test_duplicates_become_the_best_source_and_keep_the_others(self):
  ch=lp.parse_m3u('#EXTM3U\n#EXTINF:-1 group-title="News",CNN (480p)\nhttps://a/1.m3u8\n#EXTINF:-1 group-title="News",CNN HD (1080p)\nhttps://a/2.m3u8\n#EXTINF:-1 group-title="News",CNN (720p)\nhttps://a/3.m3u8\n')
  out=lv.merge(ch)
  self.assertEqual(len(out),1);self.assertEqual(out[0]['url'],'https://a/2.m3u8');self.assertEqual(out[0]['ver'],3);self.assertEqual(sorted(out[0]['alts']),['https://a/1.m3u8','https://a/3.m3u8'])

def profile_with(text,name='My IPTV'):
 d=tempfile.mkdtemp();lt.save(d,{'playlists':[{'name':name,'url':'https://p.test/l.m3u','guide':''}],'providers_all_off':True})
 return d,lambda url,*a:text.encode()

class Choice(unittest.TestCase):
 def big(self):
  rows=[('ABC','Entertainment',0),('CNN','News',0),('Springfield 4 News','News',0),('Shopping %d','Other',0)]
  rows=rows[:3]+[('Filler %d'%i,'Other',0) for i in range(300)]
  return m3u(*rows)
 def test_a_small_playlist_shows_everything_until_the_person_chooses(self):
  d,req=profile_with(m3u(('ABC','Entertainment',0),('Odd One','Other',0)))
  v=lv.build(d,req,now=1000.0);self.assertEqual(v['state'],'ok');self.assertEqual(v['count'],2)
 def test_a_big_playlist_shows_main_local_and_favourites_only(self):
  d,req=profile_with(self.big());lv.set_setting(d,'area','Springfield')
  v=lv.build(d,req,now=1000.0);self.assertEqual(sorted(k['label'] for k in v['cards']),['ABC','CNN','Springfield 4 News'])
  self.assertEqual([k['label'] for k in v['local_news']],['Springfield 4 News']);self.assertEqual(v['total'],303)
 def test_choice_is_saved_and_reset(self):
  d,req=profile_with(self.big());cat=lv.catalog(d,req,now=1000.0)
  keys={c['key'] for c in cat['channels'] if c['display'].startswith('Filler 1')}
  lv.set_chosen(d,keys);v=lv.build(d,req,now=1000.0);self.assertEqual(v['count'],len(keys));self.assertTrue(all(k['label'].startswith('Filler 1') for k in v['cards']))
  lv.reset_choice(d);self.assertEqual(lv.build(d,req,now=1000.0)['count'],2)
 def test_nothing_chosen_is_the_empty_state(self):
  d,req=profile_with(self.big());lv.set_chosen(d,[]);self.assertEqual(lv.build(d,req,now=1000.0)['state'],'empty')
 def test_dead_and_hidden_channels_stay_out_and_come_back_when_the_switch_is_off(self):
  d,req=profile_with(m3u(('ABC','Entertainment',0),('CNN','News',0)));cat=lv.catalog(d,req,now=1000.0);abc=[c for c in cat['channels'] if c['display']=='ABC'][0]
  for _ in range(3):lt.mark_failed(d,abc)
  self.assertEqual([k['label'] for k in lv.build(d,req,now=1000.0)['cards']],['CNN'])
  lv.set_setting(d,'hide_dead',False);self.assertEqual(len(lv.build(d,req,now=1000.0)['cards']),2)
 def test_no_playlist_and_unreachable_playlist(self):
  e=tempfile.mkdtemp();lt.save(e,{'providers_all_off':True});self.assertEqual(lv.build(e,now=1000.0),{'state':'none'})
  d=tempfile.mkdtemp();lt.save(d,{'playlists':[{'name':'X','url':'https://p.test/l.m3u'}],'providers_all_off':True})
  def bad(url,*a):raise OSError('down')
  self.assertEqual(lv.build(d,bad,now=1000.0)['state'],'error')

class Sections(unittest.TestCase):
 def test_sections_the_page_draws(self):
  text=m3u(('ESPN','Sports',0),('NBA TV','Sports',0),('CNN','News',0),('Channel 9 Springfield','News',0),('Springfield Weather Now','News',0),('Cinema One','Movies',0),('Kids Fun','Kids',0))
  d,req=profile_with(text);lv.set_setting(d,'area','Springfield');lt.toggle(d,'fav',{'id':'id2','url':'https://s.test/2.m3u8'})
  v=lv.build(d,req,now=1000.0)
  self.assertEqual([k['label'] for k in v['local_news']],['Channel 9 Springfield']);self.assertEqual([k['label'] for k in v['local_other']],['Springfield Weather Now'])
  self.assertNotIn('sports',v);self.assertEqual([k['label'] for k in v['favs']],['CNN'])
  self.assertEqual([m[0] for m in v['more']],['movies','kids']);self.assertNotIn('Channel 9 Springfield',[k['label'] for k in v['cats']['news']])
 def test_guide_gives_now_next_and_progress(self):
  text=m3u(('CNN','News',0));d=tempfile.mkdtemp();lt.save(d,{'playlists':[{'name':'P','url':'https://p.test/l.m3u','guide':'https://g.test/g.xml'}],'providers_all_off':True})
  xml=('<tv><programme start="20261204190000 +0000" stop="20261204200000 +0000" channel="id0"><title>Newsroom</title></programme>'
       '<programme start="20261204200000 +0000" stop="20261204210000 +0000" channel="id0"><title>Politics</title></programme></tv>').encode()
  now=lp._stamp('20261204193000 +0000')
  v=lv.build(d,lambda url,*a:text.encode() if url.endswith('.m3u') else xml,now=now)
  c=v['cards'][0];self.assertEqual((c['line'],c['next'],c['bar']),('Newsroom','Politics','5'));self.assertNotEqual(c['times'],'')

class Edit(unittest.TestCase):
 def test_counts_and_search(self):
  d,req=profile_with(m3u(('ABC','Entertainment',0),('CNN','News',0),('CNN Turk','News',0),('Cinema One','Movies',0)));cat=lv.catalog(d,req,now=1000.0)
  cats,packs=lv.counts(cat['channels']);self.assertEqual(cats['news'],[2,2]);self.assertEqual(packs['broadcast'],[1,1]);self.assertEqual(packs['news'],[1,1])
  self.assertEqual([c['display'] for c in lv.search(cat['channels'],'cn')],['CNN','CNN Turk']);self.assertEqual(lv.search(cat['channels'],'zzz'),[]);self.assertEqual(lv.search(cat['channels'],''),[])

if __name__=='__main__':unittest.main()


class PushRecent(unittest.TestCase):
    def test_newest_first_each_once_and_three_at_most(self):
        import live_view as lv
        self.assertEqual(lv.push_recent([], 'a'), ['a'])
        self.assertEqual(lv.push_recent(['a', 'b'], 'b'), ['b', 'a'])
        self.assertEqual(lv.push_recent(['a', 'b', 'c'], 'd'), ['d', 'a', 'b'])
        self.assertEqual(lv.push_recent('junk', 'x'), ['x'])

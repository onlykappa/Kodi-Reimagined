import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import ast,importlib.util,json,sys,tempfile,unittest,xml.etree.ElementTree as ET
from pathlib import Path
import shared_files
ROOT=Path(__file__).resolve().parents[1];BOOT=shared_files.BOOT
sys.path.insert(0,str(BOOT/'resources/lib'))
import notices,portrait
spec=importlib.util.spec_from_file_location('notifications_page',BOOT/'notifications.py');page=importlib.util.module_from_spec(spec);spec.loader.exec_module(page)

TORRENTS=[{'id':'a','name':'Scary Movie','progress':64,'status':'Downloading','size_bytes':18*1024**3,'download_rate':10240},
          {'id':'b','name':'Paused one','progress':10,'status':'Paused','size_bytes':1024**3,'download_rate':0},
          {'id':'c','name':'Done','progress':100,'status':'Seeding','size_bytes':1024**3,'download_rate':0}]

class NoticeTests(unittest.TestCase):
 def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.profile=self.tmp.name
 def tearDown(self):self.tmp.cleanup()
 def test_store_newest_first_dedupe_and_cap(self):
  notices.add(self.profile,'drive','A',now=100);notices.add(self.profile,'drive','A',now=130);notices.add(self.profile,'nonsense','B',now=200)
  items=notices.load(self.profile);self.assertEqual([i['title'] for i in items],['B','A']);self.assertEqual(items[0]['kind'],'info')
  for n in range(60):notices.add(self.profile,'info','m%d'%n,now=300+n*100)
  self.assertEqual(len(notices.load(self.profile)),notices.MAX)
 def test_a_finished_or_failed_download_replaces_its_saving_row(self):
  P=self.profile
  notices.add(P,'download','Saving to This PC','Charade \u00b7 It is in Library when it finishes',now=100)
  notices.add(P,'download','Saving to This PC','Smallville \u00b7 S01 E01 \u00b7 It is in Library when it finishes',now=200)
  notices.add(P,'download','Saved to this PC','Charade \u00b7 in Library',now=300)
  notices.add(P,'problem',"Couldn't download this",'Smallville \u00b7 S01 E01: Choose another source.',now=400)
  self.assertEqual([i['title'] for i in notices.load(P)],["Couldn't download this",'Saved to this PC'])
  notices.add(P,'download','Saving to This PC','Other \u00b7 It is in Library when it finishes',now=500)
  notices.add(P,'download','Saved to this PC','Charade \u00b7 in Library',now=600)
  self.assertEqual(sum(1 for i in notices.load(P) if i['title']=='Saving to This PC'),1)      # another download's row stays

 def test_a_saved_notice_that_says_more_still_replaces_its_saving_row(self):
  P=self.profile
  for n,name in enumerate(('Charade','Moon','Moon \u00b7 S01 E01')):notices.add(P,'download','Saving to This PC',name+' \u00b7 It is in Library when it finishes',now=100*(n+1))
  notices.add(P,'download','Saved to this PC','Charade \u00b7 4K \u2192 720p \u00b7 1.8 GB \u00b7 in Library',now=500)
  notices.add(P,'download','Saved to this PC','Moon \u00b7 S01 E01 \u00b7 D:\\Films',now=600)      # another folder is named (pc_downloads)
  self.assertEqual([i['text'] for i in notices.load(P) if i['title']=='Saving to This PC'],['Moon \u00b7 It is in Library when it finishes'])

 def test_a_download_that_is_already_on_this_pc_replaces_its_saving_row(self):
  P=self.profile
  notices.add(P,'download','Saving to This PC','Moon \u00b7 It is in Library when it finishes',now=100)
  notices.add(P,'download','Saving to This PC','Breaking Bad \u00b7 S02 E01 \u00b7 It is in Library when it finishes',now=150)
  notices.add(P,'download','Saving to This PC','Other \u00b7 It is in Library when it finishes',now=200)
  notices.add(P,'download','Already on this PC','Moon \u00b7 It is in Library',now=300)          # own_download's wording
  notices.add(P,'download','Already on this PC','Breaking Bad \u00b7 S02 E01',now=400)            # pc_downloads' wording
  self.assertEqual([(i['title'],i['text']) for i in notices.load(P)],[('Already on this PC','Breaking Bad \u00b7 S02 E01'),('Already on this PC','Moon \u00b7 It is in Library'),('Saving to This PC','Other \u00b7 It is in Library when it finishes')])

 def test_a_final_failure_takes_its_trying_another_source_rows_and_a_cancel_takes_all_of_them(self):
  P=self.profile
  notices.add(P,'download','Trying another source (2 of 3)','Smallville \u00b7 S01 E01',now=100)
  notices.add(P,'download','Trying another source (3 of 3)','Smallville \u00b7 S01 E01',now=200)
  notices.add(P,'download','Trying another source (2 of 3)','Other \u00b7 S01 E01',now=300)
  notices.add(P,'problem',"Couldn't download this",'Smallville \u00b7 S01 E01: Choose another source.',now=400)
  self.assertEqual([(i['title'],i['text']) for i in notices.load(P)],[("Couldn't download this",'Smallville \u00b7 S01 E01: Choose another source.'),('Trying another source (2 of 3)','Other \u00b7 S01 E01')])
  notices.add(P,'download','Saving to This PC','Moon \u00b7 It is in Library when it finishes',now=500)
  notices.dismiss_download(P,'Moon');notices.dismiss_download(P,'Other \u00b7 S01 E01')
  self.assertEqual([i['title'] for i in notices.load(P)],["Couldn't download this"])
  notices.dismiss_download(P,'');notices.dismiss_download(P,'Nothing')      # nothing to drop: no error, nothing lost
  self.assertEqual(len(notices.load(P)),1)

 def test_unread_and_clear(self):
  notices.add(self.profile,'problem','X',now=1);notices.add(self.profile,'update','Y',now=2)
  self.assertEqual(notices.unread(self.profile),2);notices.mark_all_read(self.profile);self.assertEqual(notices.unread(self.profile),0)
  notices.clear(self.profile);self.assertEqual(notices.load(self.profile),[])
 def test_broken_store_reads_empty(self):
  path=notices.store(self.profile);path.parent.mkdir(parents=True);path.write_text('{nope')
  self.assertEqual(notices.load(self.profile),[])
 def test_downloads_from_engine(self):
  out=notices.downloads(lambda url:json.dumps(TORRENTS))
  self.assertEqual([d['id'] for d in out],['a','b'])
  self.assertEqual(out[0]['line'],'64%  ·  11.5 GB of 18.0 GB');self.assertIn('10.0 MB/s',out[0]['speed']);self.assertEqual(out[1]['speed'],'Paused')
  def down(url):raise OSError('refused')
  self.assertEqual(notices.downloads(down),[])
 def test_engine_actions(self):
  seen=[];notices.engine_action('cancel','a',seen.append);notices.engine_action('pause','a',seen.append)
  self.assertEqual(seen,[notices.ENGINE+'/torrents/delete/a?files=true&torrent=true',notices.ENGINE+'/torrents/pause/a'])
 def test_uploads_and_badge(self):
  self.assertEqual(notices.badge(self.profile,lambda url:'[]'),('',''))
  state=Path(self.profile)/'addon_data/service.kodi.ios.bootstrap/drive-uploads.json'
  state.parent.mkdir(parents=True,exist_ok=True);state.write_text(json.dumps({'current':{'name':'Pilot.mkv','folder':'TV','sent':50,'total':200}}))
  self.assertEqual(notices.uploads(self.profile)[0]['progress'],25.0)
  notices.add(self.profile,'info','x')
  # Build 193: "something moves" is the status model's (work_state), not a file of any age.
  import work_state,time
  now=time.time()
  work_state.save(self.profile,work_state.build({'phone':notices.uploads(self.profile)},now))
  self.assertEqual(notices.badge(self.profile,lambda url:'[]',now=now+1),('1','true'))
  self.assertEqual(notices.badge(self.profile,lambda url:'[]',now=now+60),('1',''))   # an old snapshot never counts as moving
 def test_ingest_kodi_popups(self):
  path=notices.toasts(self.profile);path.parent.mkdir(parents=True,exist_ok=True)
  path.write_text('\n'.join([json.dumps({'time':10,'type':'info','caption':'TMDbHelper','description':'Lists refreshed in 1.665s'}),
   'not json',json.dumps({'time':20,'type':'error','caption':'Umbrella','description':'Scraper failed'}),
   json.dumps({'time':30,'type':'default','caption':'','description':''}),
   json.dumps({'time':40,'type':'default','caption':'','description':'Only text'})])+'\n')
  self.assertEqual(notices.ingest(self.profile),3);self.assertFalse(path.exists())
  items=notices.load(self.profile)
  self.assertEqual([(i['kind'],i['title'],i['text']) for i in items],
   [('general','Kodi','Only text'),('problem','Umbrella','Scraper failed'),('general','TMDbHelper','Lists refreshed in 1.665s')])   # ISSUE-289: Trakt connecting is not kept
  self.assertEqual(items[2]['time'],10.0);self.assertEqual(notices.ingest(self.profile),0)
  props,shown=page.message_properties(items,'general',now=50);self.assertEqual([i['title'] for i in shown],['Kodi','TMDbHelper'])
  props,shown=page.message_properties(items,'problems',now=50);self.assertEqual([i['title'] for i in shown],['Umbrella'])
 def test_ingest_resumes_an_interrupted_take(self):
  path=notices.toasts(self.profile);path.parent.mkdir(parents=True,exist_ok=True)
  path.with_suffix('.taking').write_text(json.dumps({'time':1,'type':'warning','caption':'A','description':'b'})+'\n')
  path.write_text(json.dumps({'time':2,'type':'info','caption':'C','description':'d'})+'\n')
  self.assertEqual(notices.ingest(self.profile),1);self.assertTrue(path.exists())
  self.assertEqual(notices.ingest(self.profile),1);self.assertEqual([i['title'] for i in notices.load(self.profile)],['C','A'])
 def test_ago(self):
  self.assertEqual([notices.ago(0,n) for n in (5,120,7200,200000)],['now','2m','2h','2d'])

class TorrentListTests(unittest.TestCase):
 def test_engine_list_shared_for_two_seconds(self):
  import p2p_switch
  from unittest.mock import patch
  with patch.object(p2p_switch,'windows',return_value=False):self.assertEqual(notices.torrent_list(),[])      # a phone has no engine to ask
  pc=patch.object(p2p_switch,'windows',return_value=True);pc.start();self.addCleanup(pc.stop)
  calls=[]
  def fake(url):calls.append(url);return b'[]'
  notices._LIST.update(at=-1e9,data=None)
  real=notices.urllib.request.urlopen
  class R:
   def __init__(self):pass
   def read(self):calls.append(1);return b'[{"id":"a"}]'
  notices.urllib.request.urlopen=lambda url,timeout=3:R()
  try:
   t=[0.0]
   self.assertEqual(notices.torrent_list(clock=lambda:t[0]),[{'id':'a'}]);t[0]=1.5;notices.torrent_list(clock=lambda:t[0])
   self.assertEqual(len(calls),1)
   t[0]=2.5;notices.torrent_list(clock=lambda:t[0]);self.assertEqual(len(calls),2)
   notices.torrent_list(fake);self.assertEqual(calls[-1],notices.ENGINE+'/torrents/list')  # a custom get always asks
  finally:notices.urllib.request.urlopen=real;notices._LIST.update(at=-1e9,data=None)

class PageTests(unittest.TestCase):
 def test_layout_ids_match_controller(self):
  root=ET.fromstring(portrait.notices_page().encode())
  ids={int(c.get('id')) for c in root.iter('control') if c.get('id')}
  need={9001,9002,9101,9102,9103,9104,9300,9432,9433,9440}|set(range(9436,9440))|{9500+n for n in range(1,page.ROWS+1)}
  self.assertTrue(need<=ids,need-ids)
  self.assertEqual((portrait.NOTICE_SLOTS,portrait.NOTICE_ROWS),(page.SLOTS,page.ROWS))
  # Board 5: the running cards have no "•••"; a long press on the card still opens Pause / Cancel (onAction).
  self.assertNotIn('•••',portrait.notices_page());self.assertNotIn('ellipsis',portrait.notices_page())
  self.assertIn('if self.long_press(*card)',(BOOT/'notifications.py').read_text())
 def test_card_and_message_properties(self):
  props=page.card_properties(notices.downloads(lambda url:json.dumps(TORRENTS)),[])
  self.assertEqual((props['has.dl'],props['dl.1.pausetext'],props['dl.2.pausetext'],props['dl.3.title'],props['dl.summary']),('true','Pause','Resume','','1 active'))
  items=[{'kind':'problem','title':'P','time':0},{'kind':'drive','title':'D','time':0,'was_read':True}]
  props,shown=page.message_properties(items,'problems',now=60)
  self.assertEqual([i['title'] for i in shown],['P']);self.assertEqual((props['msg.1.icon'],props['msg.1.unread'],props['msg.2.title']),('triangle-exclamation.png','true',''))
  props,shown=page.message_properties(items,'downloads',now=60);self.assertEqual(props['msg.1.title'],'D');self.assertEqual(props['msg.1.unread'],'')
 def test_bell_in_hub_and_page_headers(self):
  for xml in (portrait.page_header('Library'),):
   self.assertIn('id="9207"',xml);self.assertIn('RunScript(service.kodi.ios.bootstrap,notifications)',xml)
  self.assertIn('ring.png',portrait.textures())
 def test_service_starts_publisher(self):
  tree=ast.parse((BOOT/'service.py').read_text(encoding='utf-8'))
  self.assertTrue(any(isinstance(n,ast.Attribute) and n.attr=='publish' for n in ast.walk(tree)))

def label_boxes(group):
 """(left, top, right, bottom, text) for each label directly inside a group."""
 out=[]
 # A grouplist lays its children out one after another (build 194: "4.8" + "MB/s", a grey line + an accent link),
 # so their own left/top/width ("auto") are not boxes on the page.
 if group.get('type')=='grouplist':return out
 for c in group.findall('control'):
  if c.get('type')!='label':continue
  num=lambda tag:float(c.findtext(tag) or 0)
  out.append((num('left'),num('top'),num('left')+num('width'),num('top')+num('height'),c.findtext('label')))
 return out

class OverlapTests(unittest.TestCase):
 """ISSUE-101: two labels drawn into the same box overlapped in Notifications (build-152)."""
 def test_no_two_labels_on_the_notifications_page_overlap(self):
  root=ET.fromstring(portrait.notices_page().split('\n',2)[2])
  for group in root.iter('control'):
   boxes=label_boxes(group)
   for i,a in enumerate(boxes):
    for b in boxes[i+1:]:
     overlap=a[0]<b[2] and b[0]<a[2] and a[1]<b[3] and b[1]<a[3]
     self.assertFalse(overlap,'labels overlap: %r and %r'%(a[4],b[4]))
 def test_every_button_is_at_least_44_pt_tall(self):
  root=ET.fromstring(portrait.notices_page().split('\n',2)[2])
  import notifications_skin as ns
  # A message row is stacked from parts (title, text, Fix, end); each part has its own tap area of exactly its own height, all opening the row.
  # The row is the target: its smallest form (a one-line title and nothing else) is the title part plus the end part, and that must be 44 pt.
  parts=set(range(ns.TAP_HEAD+1,ns.TAP_HEAD+portrait.NOTICE_ROWS+1))|set(range(ns.TAP_TEXT+1,ns.TAP_TEXT+portrait.NOTICE_ROWS+1))|set(range(ns.TAP_END+1,ns.TAP_END+portrait.NOTICE_ROWS+1))
  self.assertGreaterEqual(ns.PAD+ns.TITLE_LINE+ns.END_H,118)
  for c in root.iter('control'):
   if c.get('type')=='button' and c.findtext('height') and int(c.get('id') or 0) not in parts:self.assertGreaterEqual(int(c.findtext('height')),118,c.get('id'))
  for g in root.iter('control'):
   inner=g.find("control[@type='button']")
   if g.get('type')=='group' and inner is not None and inner.findtext('height') is None and g.findtext('height'):
    self.assertGreaterEqual(int(g.findtext('height')),118)
 def test_detector_catches_the_build_152_layout(self):
  bad=ET.fromstring('<control type="group"><control type="label"><left>238</left><top>158</top><width>762</width><height>46</height><label>a</label></control>'
                    '<control type="label"><left>238</left><top>158</top><width>762</width><height>46</height><label>b</label></control></control>')
  a,b=label_boxes(bad);self.assertTrue(a[0]<b[2] and b[0]<a[2] and a[1]<b[3] and b[1]<a[3])
 def test_no_dim_text_on_the_notifications_page(self):
  # DIM (30 % grey) is about 2.2:1 on black, below the HIG 4.5:1 text minimum (docs/design/APPLE-UI-POLICY.md section 4.3).
  self.assertNotIn('<textcolor>%s</textcolor>'%portrait.DIM,portrait.notices_page())
 def test_transfer_rows_have_one_label_per_line_and_readable_titles(self):
  xml=portrait.notices_page()
  self.assertNotIn('then off the phone',xml);self.assertNotIn('source resolution',xml)
  for pre in ('up.','prepare.'):
   for key in ('title','line'):self.assertIn('Window().Property(%s%s)'%(pre,key),xml)
  props=page.card_properties([],[{'title':'Fall (2022)','folder':'Movies','progress':5,'line':'5%'}])
  self.assertEqual(props['up.summary'],'Movies · then off the phone')
  self.assertEqual(notices.drivelibrary.display_title('Lanterns.S01E01.Pilot.2160p.10bit.WEB-DL.mkv'),'Lanterns · S1 E1')
  self.assertEqual(notices.drivelibrary.display_title('INCEPTION.2010.PROPER.1080p.BluRay.x264'),'Inception (2010)')
  self.assertEqual(notices.drivelibrary.display_title('Movies and shows'),'Movies and shows')
  # PC 2026-12-19: a P2P row read "www UIndex org - The Office US · S2 E1"
  self.assertEqual(notices.drivelibrary.display_title('www.Example.org - The.Office.US.S02E01.720p.mkv'),'The Office US · S2 E1')
  self.assertEqual(notices.drivelibrary.display_title('[ www.example.com ] - Inception.2010.1080p.mkv'),'Inception (2010)')
  self.assertEqual(notices.drivelibrary.display_title('Agent.Smith - The.Movie.2019.mkv'),'Agent Smith - The Movie (2019)')

class BellMatchesPage(unittest.TestCase):
 def test_every_job_the_bell_counts_has_a_card(self):
  # Owner (2026-11-12): the bell said 1 running while Notifications showed RUNNING NOW over nothing (Drive's check).
  src=(BOOT/'notifications.py').read_text()
  self.assertIn("work_state.job(model,'conv') or work_state.job(model,'check')",src)
  self.assertIn("item.get('kind')=='check':return False",src)
  import re,work_state
  kinds=set(re.findall(r"'kind': *'([a-z]+)'",(BOOT/'resources/lib/work_state.py').read_text()))
  shown={'down','copy','upload','conv','repack','check'}
  self.assertTrue(kinds<=shown,kinds-shown)

class OnePerSeasonRequest(unittest.TestCase):
 """ISSUE-268 (owner: "per episode alerts only when I download per episode, full season alerts when I do a full season")."""
 def test_a_season_request_is_one_entry_and_single_episodes_stay_their_own(self):
  import tempfile
  with tempfile.TemporaryDirectory() as p:
   for e in range(33,54):
    notices.add(p,'drive','Saved to Google Drive','Naruto Shippuuden \u00b7 S2 E%d \u00b7 straight from AllDebrid'%e,now=1000+e*100,group='season:31910:2:1')
   notices.add(p,'drive','Saved to Google Drive','Naruto Shippuuden \u00b7 S3 E1 \u00b7 straight from AllDebrid',now=9000)   # one episode
   notices.add(p,'drive','Saved to Google Drive','Naruto Shippuuden \u00b7 S3 E2 \u00b7 straight from AllDebrid',now=9100)
   items=notices.load(p)
   self.assertEqual(len(items),3)
   self.assertEqual((items[2]['count'],items[2]['text']),(21,'Naruto Shippuuden \u00b7 21 episodes \u00b7 straight from AllDebrid'))
   self.assertEqual(items[0]['text'],'Naruto Shippuuden \u00b7 S3 E2 \u00b7 straight from AllDebrid')
   notices.add(p,'problem',"Couldn't download to Google Drive",'Naruto Shippuuden \u00b7 S2 E40: no peer',now=9600,group='season:31910:2:1')
   notices.add(p,'problem',"Couldn't download to Google Drive",'Naruto Shippuuden \u00b7 S2 E41: no video file',now=9700,group='season:31910:2:1')
   self.assertEqual(notices.load(p)[0]['text'],'Naruto Shippuuden \u00b7 2 episodes \u00b7 no video file')
 def test_the_copy_loop_tags_its_messages(self):
  import importlib
  dd=importlib.import_module('debrid_drive')
  self.assertEqual(dd.episode_label({'title':'Naruto Shippuuden','kind':'episode','season':'2','episode':'33'}),'Naruto Shippuuden \u00b7 S2 E33')
  src=(Path(dd.__file__)).read_text()
  self.assertIn("return say(kind, title_, text, group=group)",src)
  for f in ('season_sources.py','../../library_repair_page.py','elementum_cloud.py'):
   self.assertIn('batch',(Path(dd.__file__).parent/f).read_text())


class StaleUpdate(unittest.TestCase):
    def test_an_update_notice_for_an_installed_build_is_hidden(self):
        old={'kind':'update','title':'Update available: build 840'}
        self.assertTrue(notices.stale_update(old,840))
        self.assertTrue(notices.stale_update(old,845))
        self.assertFalse(notices.stale_update(old,839))
        self.assertFalse(notices.stale_update(old,0))   # no build number known: nothing is hidden
        self.assertFalse(notices.stale_update({'kind':'problem','title':'build 1'},900))


if __name__=='__main__':unittest.main()

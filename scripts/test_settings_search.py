import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import importlib.util,io,os,sys,types,unittest
from unittest import mock
from pathlib import Path
import shared_files
ROOT=Path(__file__).resolve().parents[1];BOOT=shared_files.BOOT
sys.path.insert(0,str(BOOT/'resources/lib'))   # settings_search imports settings_find
def load(name,path):
 spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
search=load('settings_search',BOOT/'resources/lib/settings_search.py')
find=load('settings_find',BOOT/'resources/lib/settings_find.py')
sp=load('settings_page_q',BOOT/'resources/lib/settings_page.py')
default=load('default_q',BOOT/'default.py')
KODI=('<settings version="1"><section id="player" label="14200"><category id="videoplayer" label="14215">'
 '<group id="1"><setting id="videoplayer.autoplaynextitem" type="list[integer]" label="13433"><level>0</level></setting>'
 '<setting id="videoplayer.secret" type="boolean" label="999"><level>4</level></setting></group></category></section>'
 '<section id="unknown" label="1"><category id="x" label="2"><group id="1"><setting id="a" label="3" /></group></category></section></settings>')
NAMES={14200:'Player',14215:'Videos',13433:'Play next video automatically',999:'Internal'}

class SettingsSearch(unittest.TestCase):
 def test_the_old_transfer_settings_page_is_not_found(self):
  import settings_page,settings_search
  found=settings_search.page_entries(settings_page)
  self.assertNotIn('Transfer settings',[e[0] for e in found])
  self.assertNotIn('Addon.OpenSettings(service.kodi.ios.bootstrap)',[e[2] for e in found])

 def test_page_rows_are_indexed_with_their_actions(self):
  entries=search.page_entries(sp)
  self.assertIn(('Player','Settings','RunScript(service.kodi.ios.bootstrap,section_page,player)'),entries)
  self.assertTrue(any(l=='Tabs' and w.startswith('Customisation') for l,w,_ in entries))
 def test_kodi_settings_open_their_section_at_the_category(self):
  entries=search.kodi_entries(KODI,NAMES.get)
  self.assertIn(('Play next video automatically','Player › Videos','RunScript(service.kodi.ios.bootstrap,settings_category,player,videoplayer,videoplayer.autoplaynextitem)'),entries)   # our page, on that row
  self.assertIn(('Videos','Player','RunScript(service.kodi.ios.bootstrap,settings_category,player,videoplayer)'),entries)   # a category result opens its page
  self.assertFalse(any('ActivateWindow(' in a for _,w,a in entries))   # never Kodi's own settings window with its pills (owner, 2026-11-30)
  self.assertFalse(any(l=='Internal' for l,_,_ in entries))   # level 4 is hidden in Kodi too
  self.assertFalse(any(a.endswith(',x)') for _,_,a in entries))
  self.assertEqual(search.kodi_entries('<broken',NAMES.get),[])
 def test_matching_is_by_words_label_first_and_unique(self):
  entries=search.page_entries(sp)+search.kodi_entries(KODI,NAMES.get)
  found=find.search(entries,'  PLAYER ')
  self.assertEqual(found[0][0],'Player');self.assertIn('Play next video automatically',[f[0] for f in found])   # section match
  self.assertEqual([f[0] for f in find.search(entries,'next video')],['Play next video automatically'])
  self.assertEqual(find.search(entries,''),[]);self.assertEqual(find.search(entries,'zzzz'),[])
  self.assertEqual(len(find.search(entries+entries,'player')),len(find.search(entries,'player')))
 def test_the_results_come_back_once_the_opened_page_is_left(self):
  """HOME PC: search "subtitle", open Subtitles, Back led to the Player page and the search was gone."""
  page=load('settings_search_page',BOOT/'settings_search.py');base=(10004,9999);up=(10004,13001)
  def go(looks,said=None,**more):
   clock=[0.0];looks=list(looks)
   def sleep(seconds):clock[0]+=seconds
   def where():return looks.pop(0) if len(looks)>1 else looks[0]
   return page.came_back(where,base,lambda:said is not None and clock[0]>=said,sleep,lambda:clock[0],**more),round(clock[0],1)
  self.assertEqual(go([base]*5+[up]*30+[base])[0],True)
  self.assertEqual(go([base]*5+[up]*30,said=2),(True,2.0))   # the category page says so itself: at once
  back,at=go([base]*3+[up]*10+[base]*6+[up]*20+[base]);self.assertTrue(back);self.assertGreater(at,4)   # one page of ours after another: the moment between them is not the end
  # The page said that another follows: a slow PC may take seconds for it, and the word counts once.
  coming=[True];came=lambda:coming.__setitem__(0,False)
  back,at=go([base]*3+[up]*10+[base]*50+[up]*20+[base],coming=lambda:coming[0],came=came);self.assertTrue(back);self.assertTrue(9<at<11,at);self.assertFalse(coming[0])
  self.assertEqual(go([up]*5+[(10000,9999)])[0],False)   # went Home
  self.assertEqual(go([base])[0],False)   # nothing opened
  ctl=(BOOT/'settings_category.py').read_text(encoding='utf-8')
  self.assertIn("home.getProperty('Settings.Search.Return') == '%s,%s' % (section, category)",ctl);self.assertEqual(page.RETURN,'Settings.Search.Return')
  section=(BOOT/'section_page.py').read_text(encoding='utf-8');self.assertEqual((section.count("'%s', 'back')"%page.RETURN),section.count(page.NEXT),ctl.count(page.NEXT)),(1,1,2))
 def test_a_page_inside_settings_leads_back_too(self):
  """A phone: Tabs, Customisation and the others are no windows of their own, only a property of Settings."""
  page=load('settings_search_inside',BOOT/'settings_search.py');base=(10004,9999)
  def go(name,pages,window=base):
   clock=[0.0];left=list(pages)
   def sleep(s):clock[0]+=s;len(left)>1 and left.pop(0)
   return page.left_inside(lambda:window if len(left)==1 else base,base,lambda:left[0],name,sleep,lambda:clock[0])
  self.assertTrue(go('tabs',['','tabs','tabs','custom']));self.assertTrue(go('custom',['','custom','']))
  self.assertTrue(go('custom',['','custom','tabs','tabs','custom','']));self.assertEqual(go('custom',['','custom','tabs'],(10000,9999)),'home')   # a page opened from it is not the end; the Back key closes Settings
  self.assertEqual(go('tabs',['','tabs','tabs'],(12005,9999)),False);self.assertEqual(go('tabs',['',''],(10000,9999)),False)   # a film plays; Home without the page
  self.assertEqual(go('tabs',['']),False)
  names={a[len(page.INSIDE):].split(',')[0] for _,_,a in search.page_entries(sp) if a.startswith(page.INSIDE)}
  self.assertTrue({'custom','tabs'}<=names,names)
 def test_the_phones_only(self):
  page=load('settings_search_where',BOOT/'settings_search.py');self.assertEqual((page.PHONE,11105 in page.GONE),(os.name!='nt',os.name!='nt'))   # Windows as it was
 def test_the_order_a_real_kodi_showed(self):
  """From Settings, "player", Player, Subtitles, Back, Back, as logged on the PC on 2026-12-30: (seconds, window, pop-up, Return, Next). The results come at once, not after a pause."""
  page=load('settings_search_order',BOOT/'settings_search.py')
  order=[(34.99,10004,9999,'wait',''),(35.43,10004,13000,'wait',''),(37.69,10004,13000,'wait','1'),(37.76,10004,9999,'wait','1'),(38.30,10004,13000,'wait','1'),
         (40.57,10004,9999,'wait','1'),(40.96,10004,13000,'wait','1'),(42.60,10004,9999,'back','')]
  def go(rows):
   clock=[rows[0][0]];taken=[]
   at=lambda:[r for r in rows if r[0]<=clock[0]+1e-6][-1]
   def came():taken.append(at()[0])
   found=page.came_back(lambda:at()[1:3],(10004,9999),lambda:at()[3]=='back',lambda s:clock.__setitem__(0,clock[0]+s),lambda:clock[0],
    coming=lambda:at()[4]=='1' and at()[0] not in taken,came=came)
   return found,round(clock[0]-42.60,1)
  back,late=go(order);self.assertTrue(back);self.assertTrue(0<=late<=.1,late)
  back,late=go([(a,b,c,'wait','') for a,b,c,_,_ in order]);self.assertTrue(back);self.assertTrue(1<late<1.5,late)   # pages that say nothing: after a pause
  text=(BOOT/'settings_search.py').read_text(encoding='utf-8');self.assertLess(text.index('home.clearProperty(NEXT)   #'),text.index('home.setProperty(RETURN,'))   # a mark of an earlier page counts for nothing
 def test_the_iphones_list_keeps_the_focus_when_the_word_changes(self):
  """Emptying the list cost it the focus and a connected keyboard's keys did nothing (real Kodi on the PC with a stand-in for the iPhone's field, 2026-12-31). Kodi named the list then, on the PC's page also the hidden field. The visible field of the others is left alone."""
  page=load('settings_search_focus',BOOT/'settings_search.py');LIST,FIELD,BACK=page.LIST,page.FIELD,page.BACK
  class Any:
   def __init__(self,*a):pass
   def __getattr__(self,name):return lambda *a:''
  class Dialog(Any):
   at=FIELD;asked=()
   def getFocusId(self):
    if self.at is None:raise RuntimeError('no focus')
    return self.at
   def setFocusId(self,to):self.at=to;self.asked+=(to,)
   def getControl(self,_):
    dialog=self
    class Rows(Any):
     def reset(self):dialog.at=BACK if dialog.at==BACK else dialog.lost   # Kodi drew while it was empty
    return Rows()
   lost=FIELD
   def doModal(self):
    self.onInit()
    for self.lost in (FIELD,LIST,None):
     for start,word in ((LIST,'player'),(LIST,'zzzz'),(None,'player'),(BACK,'sub')):
      self.at=start or self.at;self.asked=();self.refresh(word);seen.append((self.lost,word,self.at,self.asked))
  gui=types.SimpleNamespace(WindowXMLDialog=Dialog,Window=Any,ListItem=Any);kodi=types.SimpleNamespace(Monitor=Any,getLocalizedString=str,log=print,LOGWARNING=2)
  vfs=types.SimpleNamespace(File=lambda path:io.StringIO(KODI))
  for lib in (Any(),None):
   seen=[]
   with mock.patch.dict(sys.modules,xbmc=kodi,xbmcgui=gui,xbmcvfs=vfs),mock.patch.object(page,'native_field',lambda:lib),mock.patch.object(page.page_wait,'idle',lambda *a:True):page.run()
   self.assertEqual(len(seen),12)
   for lost,word,at,asked in seen:
    if lib is None or word=='zzzz':self.assertEqual(asked,(),(lost,word))
    elif word=='player':self.assertEqual(at,LIST,(lost,word))
    else:self.assertEqual((at,asked),(BACK,()),(lost,word))
 def test_one_press_of_the_arrow_leaves_once(self):
  """The arrow's own Close and its click both call leave(): the second run opened the Player page over the results (a real tap on Android, a real click on the PC, 2026-12-31)."""
  page=load('settings_category_leave',BOOT/'settings_category.py');self.assertIn("[('', 'Close')]",(BOOT/'resources/lib/settings_category_page.py').read_text(encoding='utf-8'))
  RETURN,NEXT='Settings.Search.Return','Settings.Search.Next'
  class Any:
   def __init__(self,*a):pass
   def __getattr__(self,name):return lambda *a:''
  class Home(Any):
   def getProperty(self,k):return home.get(k,'')
   def setProperty(self,k,v):home[k]=v
  class Dialog(Any):
   closed=0
   def close(self):self.closed+=1
   def doModal(self):
    for press in presses:press(self)
    closed.append(self.closed)
  tap=lambda p:p.onClick(9001);key=lambda p:p.onAction(types.SimpleNamespace(getId=lambda:92));answered=lambda p:home.pop(RETURN,None)   # the search read it and took it away
  ran=[];closed=[]
  kodi=types.SimpleNamespace(executebuiltin=ran.append,executeJSONRPC=lambda q:'{}',getLocalizedString=str)
  mods=dict(xbmc=kodi,xbmcgui=types.SimpleNamespace(WindowXMLDialog=Dialog,Window=Home,Dialog=Any),xbmcvfs=types.SimpleNamespace(File=lambda path:io.StringIO(KODI),translatePath=str),
            choice_sheet=Any(),win_dialogs=types.SimpleNamespace(wrap=lambda d:d))
  player='RunScript(service.kodi.ios.bootstrap,section_page,player)'
  with mock.patch.dict(sys.modules,mods):
   for presses in ((lambda p:p.leave(),)*2,(key,tap),(tap,key),(key,answered,tap)):
    for opened,after,runs in (('player,videoplayer','back',[]),('',None,[player]),('player,subtitles','player,subtitles',[player])):   # a result; no search; a result that opened another page
     home={RETURN:opened} if opened else {};ran.clear();closed.clear()
     page.run('player','videoplayer')
     self.assertEqual((ran,closed),(runs,[1]),(opened,presses))
     if answered not in presses:self.assertEqual(home.get(RETURN),after)
     self.assertEqual(home.get(NEXT),'1' if runs else None)
 def test_script_is_a_bootstrap_page(self):
  self.assertIn('settings_search',default.PAGES);self.assertTrue((BOOT/'settings_search.py').is_file())
  self.assertEqual(sp.SEARCH,'RunScript(service.kodi.ios.bootstrap,settings_search)')
 def test_library_scan_still_runs_but_left_the_settings_page(self):
  # ISSUE-329: the rows went from Settings › Library; the script stays (the service and the add-on settings use it).
  self.assertEqual(find.search(search.page_entries(sp),'scan iPhone'),[])
  self.assertEqual(find.search(search.page_entries(sp),'refresh library'),[])
  path,argv=default.target(['service.kodi.ios.bootstrap','library_scan'])
  self.assertEqual(Path(path),BOOT/'library_scan.py');self.assertEqual(argv,[path])


class NeverAnInvisibleDialog(unittest.TestCase):
 """Owner (build 168 log): "Control 9160 in window 13000 has been asked to focus, but it can't" - the search page was
 hidden until something was typed, yet sat over Settings: taps went nowhere and Back was hidden. The page is always
 shown, lists Settings' own rows before typing, and opens with the field focused."""
 def test_page_always_shown_and_lists_settings_before_typing(self):
  xml=sp.search_window(types_portrait())
  self.assertNotIn('<visible>',xml.split('<controls>',1)[1].split('<control type="group">',1)[0])
  ctl=(BOOT/'settings_search.py').read_text()
  self.assertIn("refresh('')",ctl);self.assertIn("[e for e in entries if e[1]=='Settings']",ctl)
  self.assertIn('self.setFocusId(FIELD)',ctl);self.assertIn('settings_page.SEARCH_LIST',ctl)

def types_portrait():
 import types
 return types.SimpleNamespace(**load('portrait_for_search',BOOT/'resources/lib/portrait.py').__dict__)

if __name__=='__main__':unittest.main()

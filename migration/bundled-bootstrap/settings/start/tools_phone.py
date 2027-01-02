"""RunScript(service.kodi.ios.bootstrap,tools_phone,<events|info|files>): What happened lately, System information or the File manager on a phone, iPhone and Android
(board v1.5/mobile-24). The layout is resources/lib/tools_phone_page.py, the words and rules resources/lib/tools_phone_rules.py. Nothing here asks the network."""
import os,sys
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))
import json,threading,time
import tools_phone_page as layout
import tools_phone_rules as rules
from reimagined_words import t

BACK_KEYS=(9,10,92,110)
BOOT='RunScript(service.kodi.ios.bootstrap,%s)'
PLACES='file-places.json'
CHUNK=4*1024*1024
TURN='file-moves.lock'      # one copy or move at a time, also from a page opened a second time
RED_ID=60      # a red button of the card at the foot: pages.foot_card gives it its id + 10 times the six buttons

def log(text):
 import xbmc
 xbmc.log('Kodi iOS tools: '+text,xbmc.LOGINFO)

def small(words):
 """The size of two buttons side by side: '' the usual one, '1' or '2' smaller when one of them has more words than fit ("Fehlerbericht speichern", "Guardar un informe de error")."""
 import portrait,notifications_skin
 return next((mark for mark,size in (('',40),('1',35)) if all(notifications_skin.text_width(w,size,True)<=layout.half(portrait)-40 for w in words)),'2')

def many(n):return t('%d file' if n==1 else '%d files')%n

def quiet(work,other=''):
 """What `work` gives, or `other` when it cannot be read: a value that fails never stops a page."""
 try:return work()
 except Exception as error:
  log('a value could not be read (%s)'%type(error).__name__);return other

class Screen:
 """One page's content. rows: tools_phone_rules rows; the window calls tap(n), button(1|2), back() -> True when it stays open."""
 title='';b1=b2='';red=False;caps=False;empty='';credits=('','')
 def __init__(self,window):self.window=window;self.rows=[]
 def begin(self):self.window.show(self)
 def tap(self,n):pass
 def button(self,which):pass
 def back(self):return False

class Events(Screen):
 def begin(self,keep=0):
  import xbmcvfs,notices,notice_help
  from pathlib import Path
  self.profile=Path(xbmcvfs.translatePath('special://profile/'))
  self.only=getattr(self,'only',False)
  self.items=quiet(lambda:list(notices.load(self.profile)),[])
  self.rows=rules.events(self.items,self.only,notice_help.explain)
  self.title=t('What happened lately');self.empty=t('Nothing to show')
  has=bool(self.items);self.b1=(t('Show everything') if self.only else t('Only problems')) if has else '';self.b2=t('Clear the list') if has else '';self.red=True
  self.window.show(self,keep)
 def tap(self,n):
  import xbmc,notice_help
  row=self.rows[n];item=self.items[row['at']]
  action=(item.get('action') if row['action']=='notice' else notice_help.FIX_ACTIONS.get(row['action'])) or ''
  def chosen(which):
   if action and which==1:self.window.close();xbmc.executebuiltin(action)
  self.window.ask(row['label'],row['long']+('[CR]'+row['text'] if row['text'] else ''),([row['fix']] if action else [])+[t('Close')],chosen)
 def button(self,which):
  if which==1:self.only=not self.only;self.begin();return
  import xbmcgui,notices
  if xbmcgui.Dialog().yesno(t('Clear the list?'),t('Everything in it goes away. It cannot be undone.'),t('Cancel'),t('Clear')):
   quiet(lambda:notices.clear(self.profile));self.only=False;self.begin()
 def back(self):
  if not self.only:return False
  self.only=False;self.begin();return True

class Info(Screen):
 caps=True;more=False
 def begin(self,keep=0):
  self.title=t('More details') if self.more else t('System information')
  self.rows=rules.facts(self.more,lambda name:quiet(getattr(self,name)))
  self.credits=tuple(t(words) for words in rules.CREDITS) if self.more else ('','')      # board v1.5/credits-01
  self.b1,self.b2=('','') if self.more else (t('More details'),t('Report a problem'));self.window.show(self,keep)
 def button(self,which):
  if which==2:
   import xbmc
   self.window.close();xbmc.executebuiltin(BOOT%'report_page')      # Report a problem (board mobile-13)
  else:self.more=True;self.begin()
 def back(self):
  if not self.more:return False
  self.more=False;self.begin();return True
 # --- the values
 def version(self):
  with open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'build.json'),encoding='utf-8') as f:info=json.load(f)
  return ' · '.join(x for x in (str(info.get('version') or ''),t('build %s')%info['build'] if info.get('build') else '') if x)
 def running(self):
  import xbmcgui
  began=xbmcgui.Window(10000).getProperty('KodiIOS.Began');return rules.running(time.time()-float(began)) if began else ''
 def system(self):
  import xbmc
  busy=xbmc.getLocalizedString(503)      # Kodi reads this one beside the page and says "Busy" until it has it
  for _ in range(20):
   found=xbmc.getInfoLabel('System.OSVersionInfo')
   if found and found!=busy:return found.split(' (')[0]
   xbmc.sleep(100)
  return ''
 def screen(self):
  import xbmc
  return rules.screen(xbmc.getInfoLabel('System.ScreenResolution')) or rules.screen('%sx%s'%(xbmc.getInfoLabel('System.ScreenWidth'),xbmc.getInfoLabel('System.ScreenHeight')))
 def space(self):
  import shutil,xbmcvfs,phone_space
  home=xbmcvfs.translatePath('special://home/');return rules.space(phone_space.free(home),shutil.disk_usage(home).total)
 def link(self):
  import cache_tune
  return {'wifi':'Wi-Fi','cellular':t('Mobile data')}.get(cache_tune.link_kind(),'')
 def address(self):
  import cache_tune
  return rules.address(cache_tune.local_address())
 def speed(self):
  import connection_speed
  found=connection_speed.open_speeds().estimate(connection_speed.current_key());return '%d Mbit/s'%round(found) if found else t('Not tested')
 def model(self):
  import xbmc
  return xbmc.getInfoLabel('System.FriendlyName') if xbmc.getCondVisibility('System.Platform.Android') else os.uname().machine
 def memory(self):
  import re,xbmc
  if xbmc.getCondVisibility('System.Platform.Android'):
   with open('/proc/meminfo',encoding='utf-8') as f:return rules.memory(*rules.android_memory(f.read()))
  used,total=(re.match(r'(\d+)',xbmc.getInfoLabel('System.Memory(%s)'%k)) for k in ('used','total'))
  return rules.memory(int(used[1])*2**20,int(total[1])*2**20) if used and total else ''

class Files(Screen):
 """The places, a folder, choosing several, or a folder to copy or move into (`carry`)."""
 def begin(self,keep=0):
  self.place=None;self.path='';self.ticked=getattr(self,'ticked',None);self.carry=None;self.places();
 # --- places
 def added(self):
  import xbmcvfs
  self.store=xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/'+PLACES)
  try:
   with open(self.store,encoding='utf-8') as f:return [(str(n),str(p)) for n,p in json.load(f)]
  except (OSError,ValueError,TypeError):return []
 def phone(self):
  import xbmc,xbmcvfs
  return rules.phone_folders(xbmcvfs.translatePath('special://home/'),bool(xbmc.getCondVisibility('System.Platform.Android')))
 def network(self):
  import xbmc
  found=quiet(lambda:json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc':'2.0','id':1,'method':'Files.GetSources','params':{'media':'files'}})))['result'].get('sources') or [],[])
  return [(s['label'],s['file']) for s in found if s.get('file','').startswith(('smb://','nfs://','dav://','davs://','ftp://','sftp://'))]+[a for a in self.added() if '://' in a[1]]
 def places(self):
  import xbmcvfs,download_route
  profile=xbmcvfs.translatePath('special://profile/');self.place=None;self.path='';net=self.network()
  signed=lambda on:t('Signed in') if on else t('Not signed in')
  self.kinds=[('phone',None)]
  self.rows=[{'label':t('This phone'),'line':t('Your videos, pictures and downloads'),'kind':'tile','look':'blue','icon':'folder-closed.png','more':'1'}]
  if not self.carry:      # copying to a cloud goes through Downloads and the account's own page
   self.kinds+=[('drive',BOOT%'drive_accounts_page'),('premiumize',BOOT%'reimagined_values,premiumize')]
   self.rows+=[{'label':'Google Drive','line':signed(quiet(download_route.drive_signed,False)),'kind':'tile','logo':layout_logo('brand_drive.png'),'more':'1'},
               {'label':'Premiumize','line':signed(quiet(lambda:download_route.premiumize_signed(profile),False)),'kind':'tile','logo':layout_logo('brand_premiumize.png'),'more':'1'}]
  self.kinds.append(('net',None));self.rows.append({'label':t('Network folders'),'line':t('%d added')%len(net) if net else t('None yet'),'kind':'tile','look':'teal','icon':'folder-closed.png','more':'1'})
  for name,path in self.added():
   if '://' not in path:self.kinds.append(('folder',path));self.rows.append({'label':name,'line':t('Folder'),'kind':'tile','look':'blue','icon':'folder-closed.png','more':'1'})
  self.title=self.heading() or t('File manager');self.b1,self.b2=(t('Cancel'),'') if self.carry else ('+ '+t('Add a folder'),'');self.window.show(self)
 def heading(self):return '' if not self.carry else t('Move to…') if self.carry[1] else t('Copy to…')
 def roots(self,name,found):
  self.place=(name,'');self.path='';self.found=[{'name':n,'path':p,'folder':True,'root':True} for n,p in found]
  self.rows=rules.file_rows(self.found);self.title=self.heading() or name;self.empty=t('Nothing here yet');self.b1,self.b2=(t('Cancel'),'') if self.carry else ('','');self.window.show(self)
 # --- a folder
 def own(self,path,above=False):
  """The app's own folders: never opened, listed or added; a folder above them is not added either."""
  import xbmcvfs
  path=xbmcvfs.translatePath(path) if path.startswith('special://') else path
  return rules.apps_own(path,[xbmcvfs.translatePath('special://%s/'%k) for k in ('home','profile','temp','xbmc')],[p for _,p in self.phone()],above)
 def refused(self):self.window.say(t("That didn't work"),t('Kodi keeps its own files there. Choose another folder.'))
 def open(self,path,keep=0):
  import xbmcvfs
  if self.own(path):self.places();self.refused();return
  self.path=path;self.ticked=None
  try:self.found=rules.listing(path,xbmcvfs.listdir,lambda p:quiet(lambda:xbmcvfs.Stat(p).st_size(),0),self.own)
  except Exception as error:log('a folder could not be read (%s)'%type(error).__name__);self.found=[]
  if self.carry:self.found=[f for f in self.found if f['folder']]
  self.draw(keep)
 def draw(self,keep=0):
  self.rows=rules.file_rows(self.found,self.ticked);self.empty=t('Nothing here yet');self.title=rules.crumb(self.place[0],self.place[1],self.path)
  if self.carry:self.b1,self.b2=t('Move here') if self.carry[1] else t('Copy here'),t('Cancel')
  elif self.ticked is not None:self.title=t('Choose files');self.b1,self.b2=many(len(self.ticked)),t('Cancel')
  else:self.b1,self.b2=t('New folder'),t('Choose several') if any(not f['folder'] for f in self.found) else ''
  self.window.show(self,keep)
 def back(self):
  if self.ticked is not None:self.ticked=None;self.draw();return True
  if self.path:
   above=rules.parent(self.path,self.place[1])
   if above:self.open(above)
   elif self.kind in ('phone','net'):self.roots(self.top,self.phone() if self.kind=='phone' else self.network())
   else:self.places()
   return True
  if self.place:self.places();return True
  if self.carry:self.stop_carry();return True
  return False
 def tap(self,n):
  import xbmc
  if not self.place:
   kind,data=self.kinds[n];name=self.rows[n]['label'];self.kind=kind;self.top=name
   if kind in ('drive','premiumize'):xbmc.executebuiltin(data)
   elif kind=='folder':self.place=(name,data);self.open(data)
   else:self.roots(name,self.phone() if kind=='phone' else self.network())
   return
  row=self.found[n]
  if row['folder']:
   if self.ticked is not None:return
   if row.get('root'):self.place=(self.place[0]+' › '+row['name'],row['path'])
   self.open(row['path'])
  elif self.ticked is not None:
   self.ticked^={row['path']};self.draw(n)
  else:self.actions(row)
 # --- one file, or several
 def actions(self,row):
  import xbmc,xbmcgui,xbmcvfs
  def chosen(which):
   if which==1:
    self.window.close()
    if rules.kind_of(row['name'])=='Picture':xbmc.executebuiltin('ShowPicture("%s")'%row['path'])
    else:quiet(lambda:__import__('p2p_leave').first(xbmc));xbmc.Player().play(row['path'])
   elif which in (2,3):self.start_carry([row],which==3)
   elif which==4:
    name=rules.safe_name(xbmcgui.Dialog().input(t('Rename'),row['name']))
    if name and name!=row['name']:
     if xbmcvfs.exists(rules.join(self.path,name)):self.window.say(t('That name is taken'),t('Choose another name.'))
     else:self.told(xbmcvfs.rename(row['path'],rules.join(self.path,name)));self.open(self.path)
   elif which==5:self.delete([row])
  playable=rules.kind_of(row['name']) in ('Video','Music','Picture')
  words=[t('Play') if playable else '',t('Copy to…'),t('Move to…'),t('Rename'),t('Delete'),t('Close')]
  skip=0 if playable else 1      # a text file has nothing to play
  self.window.ask(row['name'],rules.about(row['name'],row.get('size',0)),words[skip:],lambda which:chosen(which+skip),red=5-skip)
 def delete(self,rows):
  import xbmcgui,xbmcvfs
  what=rows[0]['name'] if len(rows)==1 else many(len(rows))
  line=t('It goes from that folder and cannot be undone.') if '://' in self.path else t('It goes from this phone and cannot be undone.')
  if not xbmcgui.Dialog().yesno(t('Delete %s?')%what,line,t('Cancel'),t('Delete')):return
  left=sum(not xbmcvfs.delete(r['path']) for r in rows);self.open(self.path)
  if left and left<len(rows):self.window.say(t("That didn't work"),t('%d of %d could not be deleted.')%(left,len(rows)))
  else:self.told(not left)
 def told(self,worked):
  if not worked:self.window.say(t("That didn't work"),t('Nothing was changed.'))
 def start_carry(self,rows,moving):self.home=(self.place,self.path,self.kind,self.top);self.carry=(rows,moving);self.ticked=None;self.places()
 def stop_carry(self):
  self.carry=None;self.place,path,self.kind,self.top=self.home;self.open(path)
 def put(self):
  rows,moving=self.carry;target=self.path
  if target.rstrip('/')==self.home[1].rstrip('/') and moving:self.stop_carry();return      # it is there already
  jobs=[(r['path'],target,r['name']) for r in rows]
  threading.Thread(target=carry_files,args=(jobs,moving),name='kodi-phone-file-copy',daemon=False).start()
  self.stop_carry()
 def button(self,which):
  import xbmcgui,xbmcvfs
  if self.carry:
   if self.path and which==1:self.put()
   else:self.stop_carry()
  elif not self.place:self.add()
  elif self.ticked is not None:
   if which==2:self.ticked=None;self.draw()
   elif self.ticked:
    rows=[f for f in self.found if f['path'] in self.ticked];n=len(rows)
    self.window.ask(many(n),'',[t('Copy %d')%n,t('Move %d')%n,t('Delete %d')%n,t('Close')],lambda w:self.start_carry(rows,w==2) if w in (1,2) else self.delete(rows) if w==3 else None,red=3)
  elif which==1:
   name=rules.safe_name(xbmcgui.Dialog().input(t('New folder')))
   if name:self.told(xbmcvfs.mkdir(rules.join(self.path,name)));self.open(self.path)
  else:self.ticked=set();self.draw()
 def add(self):
  import xbmcgui
  def chosen(which):
   if which==1:path=xbmcgui.Dialog().browseSingle(0,t('Choose a folder'),'files')
   elif which==2:
    path=xbmcgui.Dialog().input(t('A network folder'),'smb://').strip()
    if path in ('','smb://','smb:///'):return
    if '@' in path.split('://',1)[-1].split('/',1)[0]:      # it would be kept here as plain text
     self.window.say(t('Leave the user name and password out'),t('Kodi asks for them when it opens the folder.'));return
    if not path.startswith(('smb://','nfs://')):self.window.say(t("That didn't work"),t('Type the computer and the folder, for example smb://server/share.'));return
   else:return
   if not path:return
   path=path if path.endswith('/') else path+'/'
   if self.own(path,above=True):self.refused();return
   known=self.added()
   if path not in [p for _,p in known]:
    os.makedirs(os.path.dirname(self.store),exist_ok=True)
    with open(self.store,'w',encoding='utf-8') as f:json.dump(known+[(path.rstrip('/').rsplit('/',1)[-1] or path,path)],f)
   self.places()
  self.window.ask(t('Add a folder'),t('Where is it?'),[t('A folder on this phone'),t('A network folder'),t('Close')],chosen)

def layout_logo(name):
 if name=='brand_drive.png':return 'special://skin/extras/portrait/'+name
 return os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','logos',name)

def carry_files(jobs,moving):
 """carry() when it is its turn: two at once could take the same free name, write over each other and then both empty the old place."""
 import xbmc,xbmcvfs,file_lock
 folder=xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/');os.makedirs(folder,exist_ok=True);monitor=xbmc.Monitor()
 while not monitor.abortRequested():
  try:
   with file_lock.exclusive(os.path.join(folder,TURN),blocking=False):carry(jobs,moving,monitor);return
  except BlockingIOError:monitor.waitForAbort(0.5)

def free_target(folder,name):
 """Where a file goes in a folder: a name nothing there has, looked up at the moment it is needed."""
 import xbmcvfs
 taken=list(xbmcvfs.listdir(folder)[1])
 while True:
  leaf=rules.free_name(name,taken);target=rules.join(folder,leaf)
  if not xbmcvfs.exists(target):return target
  taken.append(leaf)

def carry(jobs,moving,monitor):
 """Copies files in the background with Kodi's progress line; a moved file's old place is emptied only once every byte is there. A copy that ends early is taken away again."""
 import xbmcgui,xbmcvfs
 bar=xbmcgui.DialogProgressBG();word=t('Moving') if moving else t('Copying');bar.create(word,jobs[0][2]);failed=0
 try:
  for source,folder,name in jobs:
   worked=False;began=False
   try:
    if not xbmcvfs.exists(source):raise IOError('gone')      # moved or deleted while this one waited
    target=free_target(folder,name);size=xbmcvfs.Stat(source).st_size();got=0;reader=xbmcvfs.File(source)
    try:
     began=True;writer=xbmcvfs.File(target,'w')
     try:
      while not monitor.abortRequested():
       block=reader.readBytes(CHUNK)
       if not block:break
       if not writer.write(block):raise IOError('write')
       got+=len(block);bar.update(int(got*100/max(1,size)),word,name)
     finally:writer.close()
    finally:reader.close()
    worked=got==size==xbmcvfs.Stat(target).st_size()==xbmcvfs.Stat(source).st_size()      # the source again: a file still being written is not moved
   except Exception as error:log('a copy stopped (%s)'%type(error).__name__)
   if worked and moving:worked=bool(xbmcvfs.delete(source))
   elif not worked and began:xbmcvfs.delete(target)
   failed+=not worked
 finally:bar.close()
 import notices
 what=jobs[0][2] if len(jobs)==1 else many(failed or len(jobs))
 if failed:notices.note('problem',t("That didn't work"),what)      # how many did not, not how many were asked
 else:notices.note('download',t('Moved') if moving else t('Copied'),what)

def run(argv=()):
 import xbmc,xbmcgui,tool_windows
 first={'info':Info,'files':Files}.get(argv[0] if argv else '',Events)

 class Page(xbmcgui.WindowXMLDialog):
  screen=None;answer=None
  def onInit(self):
   if self.screen is None:self.screen=first(self);self.screen.begin()
  def show(self,screen,keep=0):
   rows=screen.rows
   for key,value in (('tp.title',screen.title),('tp.count',str(min(len(rows),layout.ROWS) or 1)),('tp.b1',screen.b1),('tp.b2',screen.b2),('tp.b2red','1' if screen.red else ''),('tp.small',small((screen.b1,screen.b2)) if screen.b2 else ''),
                     ('tp.caps','1' if screen.caps else ''),('tp.credit1',screen.credits[0]),('tp.credit2',screen.credits[1]),('tp.empty','' if rows else screen.empty)):self.setProperty(key,value)
   control=self.getControl(layout.LIST);control.reset()
   for row,pos in zip(rows,rules.positions([r['kind']=='cap' for r in rows])):
    item=xbmcgui.ListItem(row['label'],row.get('value',''));item.setProperty('pos',pos)
    for key in ('line','kind','look','icon','logo','more','tick'):item.setProperty(key,row.get(key,''))
    control.addItem(item)
   if rows:control.selectItem(min(keep,len(rows)-1))
   self.focus(layout.LIST if rows else layout.BACK)
  def focus(self,ident):
   try:self.setFocusId(ident)
   except RuntimeError:pass
  def ask(self,heading,text,buttons,answer,red=0):
   """The card at the foot; answer(n) with the button tapped (1 on), nothing for Close by Back or beside it."""
   self.answer=answer
   for key,value in [('h',heading),('b',text),('red',str(red))]+[('b%d'%n,buttons[n-1] if n<=len(buttons) else '') for n in range(1,7)]+[('n',str(len(buttons)))]:self.setProperty('sheet.'+key,value)
   xbmc.sleep(60);self.focus(layout.SHEET)
  def say(self,heading,text):self.ask(heading,text,[t('Close')],lambda _:None)
  def put_away(self):
   self.setProperty('sheet.n','');self.focus(layout.LIST);answer,self.answer=self.answer,None;return answer
  def back(self):
   if self.getProperty('sheet.n'):self.put_away()
   elif not self.screen.back():self.close()
  def onAction(self,action):
   if action.getId() in BACK_KEYS:self.back()
  def onClick(self,ident):
   if self.getProperty('sheet.n'):
    place=ident-layout.SHEET+1;place=place-RED_ID if place>RED_ID else place
    answer=self.put_away()
    if 1<=place<=6 and answer:answer(place)
   elif ident==layout.BACK:self.back()
   elif ident==layout.LIST:
    n=self.getControl(layout.LIST).getSelectedPosition()
    if 0<=n<len(self.screen.rows):self.screen.tap(n)
   elif ident in (layout.B1,layout.WIDE):self.screen.button(1)
   elif ident in (layout.B2,layout.B2_RED):self.screen.button(2)
 tool_windows.show(Page,layout.WINDOW)

if __name__=='__main__':run(sys.argv[1:])

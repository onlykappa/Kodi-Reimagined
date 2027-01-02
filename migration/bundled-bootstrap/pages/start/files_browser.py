"""RunScript(service.kodi.ios.bootstrap,files_browser,<title>,<url-quoted path>[,search]): a folder list in the app's own look for Premiumize cloud ("Browse My Files") and Google Drive ("My Drive",
"Search"). The old route opened Kodi's stock Videos window, which the PC skin does not draw. This page reads the directory with Files.GetDirectory (any plugin path), shows folders and videos as
rows, opens a folder in the same page (Back goes up one), and plays a video through the plugin's own route. `search` asks for the words first and adds them as &query=. Layout IOSFilesBrowser.xml
(migration/windows/ui/cloudpages.py); rules and words: resources/lib/files_browser_rules.py."""
import os,sys
from reimagined_words import t
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))
BACK_KEYS=(9,10,92,110);LIST=9300;BACK=9001

def run(argv=()):
 import json,threading,urllib.parse,xbmc,xbmcgui
 import files_browser_rules as rules
 here=os.path.dirname(os.path.abspath(__file__))
 title=argv[0] if argv else t('Files');path=urllib.parse.unquote(argv[1]) if len(argv)>1 else '';search=len(argv)>2 and argv[2]=='search'
 if search:
  keyboard=xbmc.Keyboard('',t('Search %s')%title);keyboard.doModal()
  if not keyboard.isConfirmed() or not keyboard.getText().strip():return
  path=rules.with_query(path,keyboard.getText().strip());title='%s: %s'%(title,keyboard.getText().strip())

 def read(folder):
  reply=json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc':'2.0','id':1,'method':'Files.GetDirectory','params':{'directory':folder,'media':'files','properties':['size']}})))
  if 'error' in reply:raise RuntimeError('directory')
  return rules.rows((reply.get('result') or {}).get('files') or [])

 class Page(xbmcgui.WindowXMLDialog):
  def onInit(self):
   self.stack=[(path,title)];self.found=[];self.play=None;self.busy=False;self.setProperty('title',title)
   self.load(path,title)
  def load(self,folder,name):
   if self.busy:return
   self.busy=True;self.setProperty('busy','1');self.setProperty('empty','');self.setProperty('title',name)
   threading.Thread(target=self.fill,args=(folder,),daemon=True).start()
  def fill(self,folder):
   try:found=read(folder);failed=False
   except Exception as error:
    xbmc.log('Kodi iOS files browser: %s'%type(error).__name__,xbmc.LOGWARNING);found=[];failed=True
   try:
    control=self.getControl(LIST);control.reset();self.found=found
    for n,row in enumerate(found):
     item=xbmcgui.ListItem(row['name'],row['detail']);item.setProperty('kind',row['kind']);item.setProperty('first','1' if n==0 else '');control.addItem(item)
    self.setProperty('empty',t(rules.EMPTY_FAILED) if failed else (t(rules.EMPTY) if not found else ''))
    if found:self.setFocusId(LIST)
   finally:
    self.setProperty('busy','');self.busy=False
  def up(self):
   if len(self.stack)>1:
    self.stack.pop();folder,name=self.stack[-1];self.load(folder,name)
   else:self.close()
  def onAction(self,action):
   if action.getId() in BACK_KEYS:self.up()
  def onClick(self,control):
   if control==BACK:self.up()
   elif control==LIST:
    index=self.getControl(LIST).getSelectedPosition()
    if not 0<=index<len(self.found):return
    row=self.found[index]
    if row['kind']=='folder':self.stack.append((row['file'],row['name']));self.load(row['file'],row['name'])
    else:self.play=row['file'];self.close()
 page=Page('IOSFilesBrowser.xml',here,'Default','1080i')
 page.doModal();target=getattr(page,'play',None);del page
 if target:
  __import__('p2p_leave').first(xbmc)
  xbmc.executebuiltin('PlayMedia(%s)'%target)

if __name__=='__main__':run(sys.argv[1:])

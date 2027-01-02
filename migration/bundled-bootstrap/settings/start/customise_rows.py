"""RunScript(service.kodi.ios.bootstrap,customise_rows,tab=<home|movies|tv>): Settings › Customisation › Tabs & Rows ›
a tab. Shows the tab's rows (portrait/IOSRows.xml, rows_page.py), and every change goes through rows_editor into the
same Skin Variables list Home reads. When the page closes after a change, the portrait folder is rebuilt from the new
list and the skin reloads, so the tab shows the new rows at once."""
import os,sys
HERE=os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0,os.path.join(HERE,'resources','lib'))
import rows_editor as re_
import rows_page as page
from reimagined_words import t

BACK_ACTIONS=(9,10,92,110)

def tab_from(args):
 for a in args:
  value=a.split('=',1)[1] if a.startswith('tab=') else a
  if value in [k for k,_,_ in re_.TABS]:return value
 return 'home'

class Editor:
 """The page's state and what each tap does (no Kodi calls: `ui` asks the questions, tests pass a fake)."""
 def __init__(self,profile,tab,ui,count_folder=None):
  self.profile=profile;self.key,self.name,self.list=re_.tab(tab);self.ui=ui;self.count_folder=count_folder
  self.rows=re_.load(profile,self.list);self.editing=False;self.current=None;self.changed=False;self.fresh=set();self.focus=None
  self.look()
 def look(self):
  # Which rows Home hides because they have nothing to show (rows_editor.empty_rows); new rows are not judged yet.
  self.empty=re_.empty_rows(self.profile,self.rows,self.count_folder,self.fresh)
 def props(self):
  out=re_.properties(self.rows,page.SLOTS,self.empty)
  out.update({'title':self.name if self.current is None else (self.rows[self.current].get('label') or t('Row')),
              'sub':out['count'] if self.current is None else t('On %s')%self.name,
              'edit_label':t('Done') if self.editing else t('Edit'),'editing':'true' if self.editing else '',
              'page':'' if self.current is None else 'row'})
  out.update(re_.row_properties(self.rows[self.current]) if self.current is not None else
             {k:'' for k in ('one.title','one.on','one.style','one.source','one.path')})
  return out
 def _set(self,rows,fresh=None):
  # Rows keep their 'fresh' mark through moves and deletes (by identity, as the list is rebuilt each time).
  marked=[self.rows[i] for i in self.fresh if i<len(self.rows)]+([fresh] if fresh else [])
  self.rows=rows;self.changed=True;re_.save(self.profile,self.list,rows)
  self.fresh={i for i,r in enumerate(rows) if any(r is m for m in marked)}
  self.look()
 def back(self):
  """True when the page should close."""
  if self.current is not None:self.current=None;return False
  if self.editing:self.editing=False;return False
  return True
 def click(self,control):
  # Slot n is the n-th row in the page's order (rows_editor.view: Home's order, then the rows Home never shows).
  order=re_.view(self.rows)
  n=lambda base:control-base if 1<=control-base<=min(page.SLOTS,len(order)) else 0
  at=lambda base:order[n(base)-1]
  if control==page.EDIT:self.editing=not self.editing
  elif n(page.ROW_BASE) and not self.editing:self.current=at(page.ROW_BASE)
  elif n(page.UP):self._set(re_.move_shown(self.rows,at(page.UP),-1))
  elif n(page.DOWN):self._set(re_.move_shown(self.rows,at(page.DOWN),1))
  elif n(page.REMOVE):
   i=at(page.REMOVE)
   if self.ui.confirm(t('Delete "%s"?')%(self.rows[i].get('label') or t('this row'))):self._set(re_.delete(self.rows,i))
  elif control==page.ADD:self.add()
  elif control==page.RESTORE:
   if self.ui.confirm(t('Put back the rows %s had before you changed them here?')%self.name) and re_.restore(self.profile,self.list):
    self.rows=re_.load(self.profile,self.list);self.changed=True
   elif not os.path.exists(os.path.join(self.profile,re_.DEFAULTS%self.list)):self.ui.notify(t('These are already the rows it came with.'))
  elif self.current is not None:
   i=self.current;row=self.rows[i]
   if control==page.SHOW:self._set(self.rows[:i]+[re_.set_on(row,not re_.is_on(row))]+self.rows[i+1:])
   elif control==page.RENAME:
    name=self.ui.text(t('Name'),row.get('label',''))
    if name:self._set(re_.rename(self.rows,i,name))
   elif control==page.STYLE:
    names=[n for _,n in re_.STYLES];pick=self.ui.select(t('Row Style'),names,names.index(re_.style_name(row)))
    if pick>=0:self._set(re_.set_style(self.rows,i,re_.STYLES[pick][0]))
   elif control==page.DELETE:
    if self.ui.confirm(t('Delete "%s"?')%(row.get('label') or t('this row'))):self.current=None;self._set(re_.delete(self.rows,i))
 def add(self):
  items=re_.CATALOGUE[self.key];names=[n for n,_ in items]+[t('From an add-on or folder…')]
  pick=self.ui.select(t('Add Row'),names,-1)
  if pick<0:return
  if pick<len(items):label,path=items[pick]
  else:
   path=self.ui.browse(t('Choose the folder that fills the row'))
   if not path:return
   label=self.ui.text(t('Name'),os.path.basename(path.rstrip('/')) or t('New Row'))
   if not label:return
  rows=re_.add(self.rows,label,path);at=next(i for i,r in enumerate(rows) if r.get('path')==path and r.get('label')==label and r not in self.rows)
  self._set(rows,fresh=rows[at]);self.focus=page.ROW_BASE+re_.slot_of(self.rows,at)
  self.ui.notify(t('Added "%s" at the bottom of %s')%(label,self.name))

class KodiUI:
 def __init__(self):
  import xbmcgui;self.d=xbmcgui.Dialog()
 def confirm(self,text):return self.d.yesno(t('Rows'),text)
 def notify(self,text):self.d.notification(t('Rows'),text,time=2500)
 def text(self,heading,default):return self.d.input(heading,default)
 def select(self,heading,names,preselect):return self.d.select(heading,names,preselect=preselect)
 def browse(self,heading):
  value=self.d.browse(0,heading,'videos')
  return value if isinstance(value,str) and value and value!='videos' else ''

def run(args):
 import xbmc,xbmcgui,xbmcvfs
 import tool_windows
 profile=xbmcvfs.translatePath('special://profile/')
 editor=Editor(profile,tab_from(args),KodiUI(),re_.folder_counter(xbmc.executeJSONRPC))

 class Rows(xbmcgui.WindowXMLDialog):
  def onInit(self):self.show_state()
  def show_state(self):
   for k,v in editor.props().items():self.setProperty(k,v)
  def onAction(self,action):
   if action.getId() in BACK_ACTIONS:self.go_back()
  def go_back(self):
   if editor.back():self.close()
   else:self.show_state();self.setFocusId(page.BACK)
  def onClick(self,control):
   if control==page.BACK:self.go_back();return
   was=editor.current;editor.click(control);self.show_state()
   if editor.focus:
    # The new row: the list scrolls to it, so it is plain to see where it went.
    target,editor.focus=editor.focus,None
    try:self.setFocusId(target)
    except Exception:pass
   elif editor.current!=was:self.setFocusId(page.BACK)
 tool_windows.show(Rows,page.NAME)
 if editor.changed:
  import importlib.util
  spec=importlib.util.spec_from_file_location('portrait_rows',os.path.join(HERE,'resources','lib','portrait.py'))
  portrait=importlib.util.module_from_spec(spec);spec.loader.exec_module(portrait)
  portrait.refresh_rows(xbmc,xbmc.executebuiltin,xbmcvfs.translatePath('special://skin/'),profile)   # build 204: only the hub files
  xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,customise_counts)')

if __name__=='__main__':run(sys.argv[1:])

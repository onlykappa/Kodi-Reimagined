"""RunScript(service.kodi.ios.bootstrap,p2p_page): the P2P page (board v1.2/settings-14-p2p-mockups.html). Windows. What each state says: resources/lib/p2p_view.py.
The home address is shown on screen only and never logged."""
import os,sys,threading
sys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))
BACK=(9,10,92,216,247,257,275)
SWITCH,PORT,ASK,BACK_BUTTON,FIRST=9801,9802,9803,9001,9811

def lock_engine():
 """P2P switched off: the engine is shut at once, not at the next start."""
 try:
  import xbmc,xbmcaddon,engine_reload
  engine=xbmcaddon.Addon('plugin.video.elementum')
  engine_reload.shut(engine.getSetting,engine.setSetting,lambda text:xbmc.log('Kodi iOS '+text,xbmc.LOGINFO))
 except Exception as error:__import__('quiet').note('p2p off',error)

def keep_downloads():
 try:
  import p2p_held
  p2p_held.save_now()
 except Exception as error:__import__('quiet').note('p2p held',error)

class Page(object):
 """The page's logic. `ops` answers: debrid() -> name or '', on(), turn(bool), read() -> vpn reading, saved() -> time, scan(), forget(), services(), waiting() -> bool, retry().
 test() -> did the gate and the data test pass, held() -> are downloads waiting for P2P, go_on() starts them.
 `paint(view)` draws."""
 def __init__(self,ops,paint,switching=False):
  self.ops,self.paint=ops,paint;self.found=None;self.show=False;self.view=None;self.port=None
  self.switching=switching      # settings-19 screen 4: first the question about switching debrid off
 def draw(self,engine=None):
  import p2p_view
  try:debrid=self.ops.debrid()
  except Exception:debrid=''
  if self.switching:
   if debrid:
    self.view=p2p_view.switch_off(debrid);self.paint(self.view);return
   self.switching=False
  try:waiting=self.ops.waiting()
  except Exception:waiting=False
  if engine is None and (self.found or {}).get('state')=='on':engine=self.engine_up()
  if engine is None:engine=True
  self.engine_shown=engine
  self.view=p2p_view.view(debrid,self.ops.on(),self.found,self.ops.saved(),self.show,waiting,engine,self.port,self.asking());self.paint(self.view)
 def asking(self):
  """Ask before streaming (p2p-ask-01)."""
  try:return self.ops.asking()
  except Exception:return True
 def engine_up(self):
  try:return self.ops.engine()
  except Exception:return True      # it could not be asked: the VPN answer stands
 def begin(self):
  """P2P is on and the VPN confirmed: the gate and the data test (they wait for the engine), then what was waiting goes on."""
  if self.ops.on() and (self.found or {}).get('state')=='on' and self.ops.test():
   self.draw();self.ops.go_on()
  self.draw()
 def go_on(self):
  """Downloads still waiting although nobody pressed the switch here: P2P was switched on from a card, or the VPN came later. They pass the same gate."""
  if self.ops.on() and (self.found or {}).get('state')=='on' and self.ops.held():self.begin();return True
  return False
 def port_now(self):
  """The Port box (settings-20): only while the VPN is confirmed. It is read from this PC only, never from the engine."""
  if (self.found or {}).get('state')!='on':return None
  try:return self.ops.port(self.found)
  except Exception:return None
 def check(self):
  """Look at the VPN again (only while P2P is on and can run: nothing is asked of anyone otherwise)."""
  self.found=None;self.port=None;self.draw()
  if self.view['props']['p.switch']!='on':return
  try:self.found=self.ops.read()
  except Exception:self.found={'state':'cannot','home':'','now':'','checks':[('Could not check',None)]}
  self.port=self.port_now();self.draw()
 def watching(self):return bool(self.view) and self.view['props']['p.switch']=='on' and 'vpn' in (self.found or {})
 def look(self,busy):
  """The watcher's turn. When PowerShell has to be asked, the adapter read takes seconds, so it happens without the lock: a press meanwhile still works. -> True when redrawn."""
  if not self.watching():return False
  try:up=self.ops.tunnel()
  except Exception:return False
  engine=self.engine_up() if (self.found or {}).get('state')=='on' else None      # asked outside the lock too: it can take 2 s
  port=self.port_now()
  if not busy.acquire(False):return False      # a press is being handled: it checks for itself
  try:
   if self.watch(up):return True
   if port!=self.port and (self.found or {}).get('state')=='on':self.port=port;self.draw(engine)      # found, gone or changed meanwhile: the focus stays where it is
   if engine is None or engine==self.engine_shown or (self.found or {}).get('state')!='on':return False
   self.draw(engine);return True      # the engine came back, or went away, while the page was open
  finally:busy.release()
 def watch(self,up=None):
  """While the page is open: did the VPN come or go since the last look? Only the PC's own adapter list is read (nothing is sent); a change checks again. -> True when it did."""
  if not self.watching():return False
  if up is None:
   try:up=self.ops.tunnel()
   except Exception:return False
  if up==bool(self.found['vpn']):return False
  self.check();self.go_on();return True
 def press(self,action):
  """-> False when the page should close."""
  if action=='switch':
   if self.view['props']['p.switch']=='grey':return True
   self.ops.turn(self.view['props']['p.switch']!='on');self.show=False;self.check()
   if self.ops.on() and (self.found or {}).get('state')=='on':self.begin()
  elif action=='switchoff':
   if self.ops.switch_off():self.switching=False;self.check();self.go_on()
  elif action=='off':self.ops.turn(False);self.show=False;self.check()
  elif action=='check':
   self.check();self.go_on()      # it was switched on while the VPN was off
  elif action=='retry':      # settings-18: the VPN is looked at again now, not trusted from what the page showed
   self.check()
   if self.ops.on() and (self.found or {}).get('state')=='on' and self.ops.waiting():
    self.ops.retry();return False
  elif action=='port':
   if self.port is None:return True
   answer=self.ops.ask_port(self.port)
   if answer:
    self.ops.save_port(answer[1] if answer[0]=='set' else None);self.port=self.port_now();self.draw(self.engine_shown)
  elif action=='ask':self.ops.set_asking(not self.asking());self.draw(self.engine_shown)
  elif action=='show':self.show=not self.show;self.draw()
  elif action=='scan':self.ops.scan();self.check()
  elif action=='forget':self.ops.forget();self.show=False;self.check()
  elif action=='services':self.ops.services();return False
  elif action=='back':return False
  return True

class Ops(object):
 def __init__(self,xbmc,profile):self.xbmc,self.profile=xbmc,profile;self.began=0
 def debrid(self):
  import p2p_switch
  return p2p_switch.debrid_name(self.profile)
 def switch_off(self):
  import debrid_choice
  self.xbmc.log('Kodi iOS P2P: debrid switched off by the person',self.xbmc.LOGINFO)
  return debrid_choice.write(debrid_choice.OFF,self.profile)
 def on(self):
  import p2p_switch
  return p2p_switch.on(self.profile)
 def turn(self,value):
  import p2p_switch
  self.began=0
  if not value:keep_downloads()      # before anything is stopped: afterwards every one looks paused
  p2p_switch.write(value,self.profile)      # engine_hold.py sees it within a second: it starts the engine, or stops all traffic and ends it
  self.xbmc.log('Kodi iOS P2P turned %s'%('on' if value else 'off'),self.xbmc.LOGINFO)
  if not value:
   import p2p_engine_rest
   p2p_engine_rest.rest()
   lock_engine()
 def read(self):
  import vpn_flow
  return vpn_flow.reading(self.profile)
 def tunnel(self):
  import vpn_check
  return vpn_check.assess('','',vpn_check.adapters(),'')['vpn']
 def engine(self):
  """True, False, or 'starting' while it is on its way (for a minute at most)."""
  import time,elementum_engine,engine_want,p2p_view
  if engine_want.off() or engine_want.starting():
   self.began=self.began or time.monotonic()
   return p2p_view.STARTING if time.monotonic()-self.began<90 else False
  self.began=0
  return elementum_engine.running()
 def saved(self):
  import vpn_check
  return vpn_check.load_home(self.profile)[1]
 def port(self,found):
  """The person's own number, else the one their VPN app forwards. later: a stream or download runs with another one."""
  import vpn_port,xbmcaddon
  number,kind=vpn_port.typed(self.profile),'yours'
  if not number:number=vpn_port.found(found.get('adapter'));kind='auto' if number else ''
  later=False
  if number:
   get=xbmcaddon.Addon('plugin.video.elementum').getSetting
   later=get('disable_dht')=='false' and not (get('listen_autodetect_port')=='false' and get('listen_port_min')==str(number))
  return {'number':number,'kind':kind,'later':later}
 def ask_port(self,port):
  import port_pad
  return port_pad.ask(port['number'],port['kind'])
 def save_port(self,number):
  import vpn_port
  vpn_port.save(self.profile,number)
  self.xbmc.log('Kodi iOS forwarded port: %s by the person'%('typed' if number else 'back to automatic'),self.xbmc.LOGINFO)      # never the number
 def asking(self):
  import p2p_ask
  return p2p_ask.asking(self.profile)
 def set_asking(self,value):
  import p2p_ask
  p2p_ask.write(value,self.profile)
  self.xbmc.log('Kodi iOS P2P: ask before streaming %s'%('on' if value else 'off'),self.xbmc.LOGINFO)
 def scan(self):
  import vpn_flow,peer_window
  vpn_flow.learn(self.profile,peer_window.info)
 def test(self):
  """Board settings-15: the first time P2P is on at this VPN address, is data getting through?"""
  try:
   import elementum_download
   elementum_download._torrent_gate(stream=True)
   return True
  except Exception as error:self.xbmc.log('Kodi iOS P2P test: %s'%type(error).__name__,self.xbmc.LOGINFO)
  return False
 def held(self):
  import p2p_held
  return any(not e.get('paused') for e in p2p_held.load(self.profile).values())
 def go_on(self):
  """Downloads that were waiting for P2P. Only right after test() said yes."""
  try:
   import p2p_held
   p2p_held.go_on(where=self.profile,log=lambda text:self.xbmc.log('Kodi iOS '+text,self.xbmc.LOGINFO))
  except Exception as error:__import__('quiet').note('p2p go on',error)
 def forget(self):
  import vpn_check
  vpn_check.forget_home(self.profile)
 def services(self):self.xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,debrid_choose_page)')
 def waiting(self):
  import p2p_waiting
  return bool(p2p_waiting.get())
 def retry(self):
  import p2p_waiting,p2p_ask
  values=p2p_waiting.get()
  if values:
   p2p_ask.again(values)      # this title was asked for already: it is not asked about once more
   __import__('p2p_leave').first(self.xbmc)
   self.xbmc.executebuiltin('PlayMedia(%s)'%p2p_waiting.url(dict(values,no_hosted='1')))      # settings-19: straight to P2P, no second hosted search

def run(argv=()):
 import xbmc,p2p_switch
 if not p2p_switch.windows():      # a phone: P2P comes in a later version, so an old link lands on the page that says so
  xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,coming_soon,p2p)');return
 import xbmcgui,xbmcaddon,xbmcvfs,p2p_view
 profile=xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
 here=xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')

 class Window(xbmcgui.WindowXMLDialog):
  def onInit(self):
   if getattr(self,'logic',None) is not None:return
   self.busy=threading.Lock();self.logic=Page(Ops(xbmc,profile),self.paint,'switchoff' in argv)
   self.logic.check();self.focus()
   self.closed=threading.Event()
   self.starting=threading.Thread(target=self.go_on,daemon=True);self.starting.start()      # beside the page: it can wait for the engine
   threading.Thread(target=self.watch,daemon=True).start()
  def go_on(self):
   with self.busy:
    try:
     if self.logic.go_on() and not self.closed.is_set():self.focus()
    except Exception as error:__import__('quiet').note('p2p go on',error)
  def watch(self):
   monitor=xbmc.Monitor()
   while not self.closed.wait(4) and not monitor.abortRequested():
    try:
     if self.logic.look(self.busy) and not self.closed.is_set():self.focus()
    except Exception as error:__import__('quiet').note('p2p watch',error)
  def paint(self,view):
   for key in p2p_view.KEYS:
    value=view['props'].get(key,'')
    if value:self.setProperty(key,value)
    else:self.clearProperty(key)
   import p2p_switch,reimagined_settings as rs      # the row under Reimagined settings changes with the page, not at its next load
   xbmcgui.Window(10000).setProperty('KodiIOS.Rv.p2p',rs.p2p_value(p2p_switch.state(profile)))
  def focus(self):
   view=self.logic.view;want=view['focus']
   target=SWITCH if want=='switch' and view['props']['p.switch']!='grey' else FIRST+view['buttons'].index(want) if want in view['buttons'] else BACK_BUTTON
   try:self.setFocusId(target)
   except Exception:pass
  def onAction(self,action):
   if action.getId() in BACK:self.close()
  def onClick(self,control):
   if control==BACK_BUTTON:self.close();return
   view=self.logic.view
   action='switch' if control==SWITCH else 'port' if control==PORT else 'ask' if control==ASK else view['buttons'][control-FIRST] if 0<=control-FIRST<len(view['buttons']) else ''
   if not action or not self.busy.acquire(False):return      # a check is still running: one thing at a time
   try:
    if self.logic.press(action):
     if action in ('switch','off','check','scan','forget','retry','switchoff'):self.focus()
     elif action in ('port','ask'):self.setFocusId(PORT if action=='port' else ASK)
    else:self.close()
   finally:self.busy.release()

 page=Window('IOSWinP2P.xml',here,'Default','1080i')
 page.doModal()
 if getattr(page,'closed',None) is not None:
  page.closed.set()
  monitor=xbmc.Monitor()
  while page.starting.is_alive() and not monitor.waitForAbort(.2):pass      # closing the page does not leave the downloads behind
 del page
 xbmc.log('Kodi iOS P2P page closed',xbmc.LOGINFO)

if __name__=='__main__':run(sys.argv[1:])

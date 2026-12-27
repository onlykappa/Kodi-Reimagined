"""Follow explicitly downloaded shows. Check release dates on app opening, never as a continuous scraper.

Registry contains TMDb show identity and source preferences only. All media still uses the existing
Elementum -> AllDebrid -> Drive queue. Future/undated entries and unsuccessful searches remain pending.
"""
from file_lock import exclusive, replace as atomic_replace
import datetime,json,os,time
from pathlib import Path

FILE='followed-shows.json'
COOLDOWN=30*60
MAX_EPISODES=8
MAX_SHOWS=25
AUTO='KodiIOS.AutoPick'
RESULT='KodiIOS.AutoPick.Result'
CANCELED='KodiIOS.AutoPick.Canceled'
BATCH='KodiIOS.SeasonBatch.Until'

def batch_active(window,now=None):
 try:return float(window.getProperty(BATCH) or 0)>(time.time() if now is None else now)
 except (ValueError,TypeError):return False

LANES=('','.1','.2')   # Build Season looks up three episodes at once, one lane each (deck_picker.LANES)

def active_request(window,now=None,lane=''):
 now=time.time() if now is None else now;raw=window.getProperty(AUTO+lane)
 try:request=json.loads(raw or '{}')
 except ValueError:request={}
 if float(request.get('until') or 0)>now:return request
 if raw and window.getProperty(AUTO+lane)==raw:window.clearProperty(AUTO+lane)
 return None

def cancel_request(window,request,now=None):
 """Late provider responses must not fall back to an interactive picker after a background search ends."""
 now=time.time() if now is None else now
 try:pending=json.loads(window.getProperty(CANCELED) or '[]')
 except ValueError:pending=[]
 pending=[p for p in pending if float(p.get('until') or 0)>now][-19:]
 window.setProperty(CANCELED,json.dumps(pending+[{'target':request['target'],'until':now+600}]))

def canceled(window,target,now=None,clear=False):
 now=time.time() if now is None else now
 try:pending=json.loads(window.getProperty(CANCELED) or '[]')
 except ValueError:return False
 matching=lambda p:all(str((p.get('target') or {}).get(k) or '')==str(target.get(k) or '') for k in ('tmdb','season','episode'))
 fresh=[p for p in pending if float(p.get('until') or 0)>now]
 found=any(matching(p) for p in fresh)
 if clear:window.setProperty(CANCELED,json.dumps([p for p in fresh if not matching(p)]))
 return found

def path(profile):return Path(profile)/'addon_data/service.kodi.ios.bootstrap'/FILE
def load(profile):
 try:
  data=json.loads(path(profile).read_text())
  return data if isinstance(data,dict) and isinstance(data.get('shows'),dict) else {'shows':{}}
 except (OSError,ValueError):return {'shows':{}}

def update(profile,change):
 target=path(profile);target.parent.mkdir(parents=True,exist_ok=True)
 with exclusive(str(target)+'.lock'):
  state=load(profile);result=change(state)
  tmp=target.with_suffix('.tmp');tmp.write_text(json.dumps(state,indent=1));atomic_replace(tmp,target)
  return result

def register(profile,tmdb,title,season,episode,preference,now=None):
 """Only a confirmed TV download with an unambiguous show ID enrolls a show; never a canceled picker."""
 try:tmdb=str(int(tmdb));season=int(season);episode=int(episode or 1)
 except (ValueError,TypeError):return False
 if int(tmdb)<1 or season<1 or episode<1 or not title:return False
 now=time.time() if now is None else now
 prefs={k:preference[k] for k in ('quality','hdr','codec','source','size','strict_quality') if k in preference}
 def change(state):
  show=state['shows'].setdefault(tmdb,{'since':now,'floor':[season,episode],'episodes':{},'last_check':0})
  show.update(tmdb=tmdb,title=str(title),preference=prefs)
  return True
 return update(profile,change)

def option(profile,tmdb,key):
 """The show's bell switches: 'alert' (tell me when an episode comes out) and 'auto' (download it as well).
 A show followed before the bell existed keeps downloading ('auto' true); alerts are only ever switched on from the bell."""
 show=load(profile)['shows'].get(str(tmdb))
 if not show:return False
 return bool(show.get(key,key=='auto'))

def set_option(profile,tmdb,title,key,value,floor=(1,1),preference=None,now=None,waiting=False):
 """Switch 'alert' or 'auto' for one show. Turning either on starts following from now (floor = the first upcoming
 episode), so nothing that already aired is alerted or downloaded behind the owner's back. With both off the show is no
 longer followed, unless a season plan still waits on it."""
 if key not in ('alert','auto'):return False
 try:tmdb=str(int(tmdb))
 except (ValueError,TypeError):return False
 now=time.time() if now is None else now
 def change(state):
  show=state['shows'].get(tmdb)
  if show is None:
   if not value:return True
   show=state['shows'].setdefault(tmdb,{'since':now,'floor':[int(floor[0]),int(floor[1])],'episodes':{},'last_check':0,
                                       'tmdb':tmdb,'title':str(title or ''),'auto':False,'alert':False,'preference':{}})
  was=bool(show.get(key,key=='auto'))
  if value and not was:
   show['since']=now;show['floor']=[int(floor[0]),int(floor[1])]
  show[key]=bool(value)
  if value and waiting:show['waiting']=int(floor[0])   # a season announced with nothing dated: Alert me also says when a date appears
  if title:show['title']=str(title)
  if key=='auto' and value and preference:show['preference']={k:preference[k] for k in ('quality','hdr','codec','source','size','strict_quality') if k in preference}
  if not show.get('alert',False) and not show.get('auto',True) and not show.get('planned'):state['shows'].pop(tmdb,None)
  return True
 return update(profile,change)

def plan_season(profile,tmdb,title,season,numbers,quality,now=None):
 """Explicit back-catalogue requests, separate from the date floor for following future releases. Owner log
 4e7b2fb2 (build 284, Naruto Shippuden): register() declined the show (it returns False rather than raising, e.g. for a
 missing title) and reading it back raised KeyError '31910' after Download All, so nothing was queued. The record is
 made here when register() did not make it."""
 now=time.time() if now is None else now
 register(profile,tmdb,title,season,min(numbers),{'quality':quality,'strict_quality':True},now)
 def change(state):
  show=state['shows'].setdefault(str(tmdb),{'since':now,'floor':[int(season),int(min(numbers))],'episodes':{},'last_check':0,
                                            'tmdb':str(tmdb),'title':str(title or ''),'preference':{'quality':quality,'strict_quality':True}})
  for n in numbers:
   show.setdefault('planned',{})['%d:%d'%(int(season),int(n))]={'quality':quality,'status':'not_found'}
 update(profile,change)

def record_planned(profile,tmdb,season,episode,queued):
 def change(state):
  show=state['shows'].get(str(tmdb),{});key='%d:%d'%(int(season),int(episode))
  if key in show.get('planned',{}):show['planned'][key]['status']='queued' if queued else 'not_found'
 update(profile,change)

def cancel_planned(profile,tmdb,season,numbers):
 def change(state):
  show=state['shows'].get(str(tmdb),{});planned=show.get('planned',{})
  for n in numbers:
   key='%d:%d'%(int(season),int(n));planned.pop(key,None)
   show.setdefault('episodes',{})[key]={'status':'canceled'}
 update(profile,change)

def selection(window,choice,now=None):
 """The picker records the show's TMDb ID (Elementum's tmdb field can be an episode ID)."""
 now=time.time() if now is None else now
 try:pick=json.loads(window.getProperty('KodiIOS.SeasonPick') or '{}')
 except (ValueError,AttributeError):return {}
 try:
  if not 0<=now-float(pick.get('time') or 0)<300:return {}
  if int(pick.get('show_tmdb') or 0)<1:return {}
 except (ValueError,TypeError):return {}
 if pick.get('selection_name')!=choice.get('name'):return {}
 return pick

def remember_selection(profile,window,choice,title,now=None):
 now=time.time() if now is None else now
 pick=selection(window,choice,now)
 return register(profile,pick.get('show_tmdb'),title,choice.get('season') or pick.get('season'),
                 choice.get('episode') or pick.get('episode') or 1,pick,now)

def library_preference(profile,title):
 """An existing show's best known downloaded resolution; no new source search or media read."""
 import drivelibrary,prepare_downloads
 state=prepare_downloads.load(profile);quality=0
 for item in (state.get('library') or {}).get('items') or []:
  media=drivelibrary.media_key(item.get('name',''),item.get('folder',''))
  if media and media[0]=='episode' and media[1]==drivelibrary.show_key(title):
   quality=max(quality,drivelibrary.quality(item.get('name','')))
 return {'quality':'4k' if quality>=2160 else '1080p' if quality>=1080 or not quality else '720p' if quality>=720 else '480p'}

def day(value):
 try:return datetime.date.fromisoformat(str(value))
 except (ValueError,TypeError):return None

def seasons(details,show,today):
 """Current and announced seasons, without refetching decades of back-catalogue."""
 since=datetime.datetime.fromtimestamp(show['since'],datetime.timezone.utc).date()
 rows=[r for r in details.get('seasons') or [] if int(r.get('season_number') or 0)>=show['floor'][0]]
 aired=[r['season_number'] for r in rows if day(r.get('air_date')) and day(r['air_date'])<=today]
 wanted={max(aired)} if aired else set()
 wanted.update(r['season_number'] for r in rows if day(r.get('air_date')) and day(r['air_date'])>=since)
 for key in ('last_episode_to_air','next_episode_to_air'):
  n=(details.get(key) or {}).get('season_number')
  if isinstance(n,int) and n>=show['floor'][0]:wanted.add(n)
 return sorted(wanted)[:4]

RETRY_DEFERRED=120        # seconds before a pass that was interrupted (a video started, the app left) is tried again
RETRY_UNRESOLVED=COOLDOWN  # seconds before an episode that aired but could not be found yet is looked for again
MAX_RETRIES=12             # unresolved retries per launch: about six hours

def interrupted(error):
 """True for what an interrupted pass raises (a video started, the app left, Drive listing stopped): the show is simply not checked yet, which is not a result."""
 name=type(error).__name__
 return name in ('Stop','Canceled') or 'deferred' in str(error).lower() or 'still being checked' in str(error).lower()

def sweep(profile,get_show,get_season,existing,download,clock=time.time,keep_going=lambda:True,log=lambda *args,**kwargs:None,notify=None,auto_allowed=True,schedule=None):
 """One bounded opening pass. Dependencies allow future release dates and restarts to be tested now."""
 now=clock();today=datetime.datetime.fromtimestamp(now,datetime.timezone.utc).date();started=now;attempted=queued=0
 sweep.last={'deferred':False,'unresolved':0,'checked':0}   # read by the runtime to decide whether to look again
 shows=sorted(load(profile)['shows'].values(),key=lambda s:s.get('last_check',0))[:MAX_SHOWS]
 for show in shows:
  if not keep_going():sweep.last['deferred']=True;break   # not checked: the app left or a video started
  if clock()-started>=180 or attempted>=MAX_EPISODES:break
  if now-show.get('last_check',0)<COOLDOWN:continue
  ident=show['tmdb'];since=datetime.datetime.fromtimestamp(show['since'],datetime.timezone.utc).date();cooldown=True
  try:
   details=get_show(ident)
   if not isinstance(details,dict) or str(details.get('id'))!=ident:raise ValueError('Show metadata unavailable')
   episodes={}
   if schedule and show.get('alert'):   # the show's dated upcoming episodes are handed to iOS as notifications for their air dates, so they alert with Kodi closed (replaced each check: a date that moved moves with it)
    try:schedule(show,details)
    except Exception as error:log('alert_schedule_failed',error=type(error).__name__)
   dated=None
   if show.get('waiting') and show.get('alert') and notify:   # the season it waited on now has a date or an episode: say so once, then follow it as usual
    dated=day((details.get('next_episode_to_air') or {}).get('air_date')) if (details.get('next_episode_to_air') or {}).get('season_number')==show['waiting'] else None
    dated=dated or next((day(r.get('air_date')) for r in details.get('seasons') or [] if r.get('season_number')==show['waiting'] and day(r.get('air_date'))),None)
    if dated:
     try:sent=notify(show,{'season_number':show['waiting'],'episode_number':1,'air_date':dated.isoformat(),'dated':True,'name':''}) is not False
     except Exception as error:sent=False;log('alert_deferred',error=type(error).__name__)
     if sent:
      def dated_set(state):
       target=state['shows'].get(ident)
       if target:target.pop('waiting',None)
      update(profile,dated_set);log('season_dated',season=show['waiting'])
   planned=show.get('planned') or {}
   pending_seasons={int(k.split(':')[0]) for k,v in planned.items() if v.get('status')!='owned'}
   for number in sorted(set(seasons(details,show,today))|pending_seasons):
    if not keep_going():return queued
    data=get_season(ident,number)
    if not isinstance(data,dict) or not isinstance(data.get('episodes'),list):raise ValueError('Season metadata unavailable')
    for row in data['episodes']:
     s,e=row.get('season_number',number),row.get('episode_number');aired=day(row.get('air_date'))
     if not isinstance(s,int) or not isinstance(e,int) or s!=number or s<1 or e<1 or not aired:continue
     explicit='%d:%d'%(s,e) in planned
     if aired>today or (not explicit and ((s,e)<tuple(show['floor']) or aired<since)):continue
     episodes[(s,e)]=dict(row,season_number=s,episode_number=e)
   for row in sorted(episodes.values(),key=lambda r:(r['season_number'],r['episode_number'])):
    if not keep_going() or attempted>=MAX_EPISODES or clock()-started>=180:break
    key='%d:%d'%(row['season_number'],row['episode_number'])
    # Queue success, rather than a selected source alone, owns the durable marker.
    prior=planned.get(key) or (show.get('episodes') or {}).get(key) or {}
    # The bell's Alert switch: one notification per episode, whether or not it is also downloaded. A failed
    # notification is tried again next time (the marker is written only after it was sent).
    if show.get('alert') and notify and not (show.get('episodes') or {}).get(key,{}).get('alerted'):
     try:sent=notify(show,row) is not False
     except Exception as error:sent=False;log('alert_deferred',error=type(error).__name__)
     if sent:
      def alerted(state,key=key):
       target=state['shows'].get(ident)
       if target:target.setdefault('episodes',{}).setdefault(key,{})['alerted']=True
      update(profile,alerted);log('episode_alerted',season=row['season_number'],episode=row['episode_number'])
    if not show.get('auto',True) or not auto_allowed:continue   # alert-only (or downloads switched off): never searches, never touches Drive
    if prior.get('status') in ('owned','canceled'):continue
    owned=existing(show,row)
    if prior.get('status')=='queued' and owned!='failed':continue
    if owned and owned!='failed':status='owned'
    else:
     attempted+=1
     wanted=dict(show,preference={'quality':prior['quality'],'strict_quality':True}) if key in planned else show
     try:status='queued' if download(wanted,row) else 'not_found'
     except Exception as error:
      if interrupted(error) and not keep_going():raise      # interrupted: the pass ends, the show is looked at again soon
      status='not_found'                                    # a download that found nothing (AllDebrid had not taken it yet) is a result for THIS episode only
      log('episode_not_taken',season=row['season_number'],episode=row['episode_number'],error=type(error).__name__)
     if status=='queued':queued+=1
     else:sweep.last['unresolved']+=1
    def record(state):
     target=state['shows'].get(ident)
     if target:
      target.setdefault('episodes',{}).setdefault(key,{}).update(status=status,checked=clock())
      if key in target.get('planned',{}):target['planned'][key].update(status=status,checked=clock())
    update(profile,record)
    log('episode_checked',status=status,season=row['season_number'],episode=row['episode_number'],title=show.get('title',''))
   sweep.last['checked']+=1
  except Exception as error:
   # A failed ownership/metadata check never becomes permission for a duplicate download.
   log('check_deferred',error=type(error).__name__,title=show.get('title',''))
   if interrupted(error):sweep.last['deferred']=True;cooldown=False   # build 698 logs: "Stop"/"Canceled" ended the pass and the 30 minute cooldown then hid the show
   else:sweep.last['unresolved']+=1
  finally:
   def checked(state):
    if ident in state['shows']:state['shows'][ident]['last_check']=clock()
   if cooldown:update(profile,checked)
 return queued

def run_open_checks(monitor,ready,foreground,busy,enabled,check,clock=time.monotonic,today=lambda:time.strftime('%Y-%m-%d')):
 """A launch/foreground transition schedules a pass, and so does a new day while the app stays open. Busy UI defers it. `check()` may return the seconds after which to look again:
 an interrupted pass (a video started) soon, an episode that aired but was not found (AllDebrid had not taken it yet) every half hour, six hours at most. Owner 2026-11-25: an
 episode of Phony came out and was never fetched or alerted; build 698's log shows the one pass of the launch ending in "Stop" / "Canceled" and nothing looking again."""
 previous=False;pending=True;retry_at=None;retries=0;day=today()
 while not monitor.waitForAbort(15):
  active=foreground()
  if active and not previous:pending=True;retries=0
  previous=active
  if today()!=day:day=today();pending=True;retries=0
  if retry_at is not None and clock()>=retry_at:pending=True;retry_at=None
  if not pending or not active or not ready() or not enabled() or busy():continue
  pending=False
  delay=check()
  if isinstance(delay,(int,float)) and delay>0:
   if delay>=RETRY_UNRESOLVED:
    retries+=1
    if retries>MAX_RETRIES:continue
   retry_at=clock()+delay

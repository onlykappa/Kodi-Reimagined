"""Accounts page (Settings › profile card): which provider add-ons are signed in, and what tapping each one does.

Setting ids come from each add-on's own settings.xml (checked 2026-11-01 against Elementum master, Umbrella 6.7.99,
script.trakt 3.9.0 and TMDb Helper 6.22.9, whose Trakt sign-in lives in an add-on of its own: setup_state.trakt_state). A login counts when its token (or user name) setting is not empty.
Google Drive keeps its sign-ins in its own account store (clouddrive.common), so accounts_page.py passes those in.
Sign-ins never leave the phone: this only reads whether they exist.
"""
import os, sys   # this file is also loaded straight from disk (another add-on, the page builders)
if os.path.dirname(os.path.abspath(__file__)) not in sys.path:
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from reimagined_words import t, thousands

DRIVE='RunScript(service.kodi.ios.bootstrap,drive_accounts_page)'   # the app's own account list (docs/design/drive-accounts-mockups.html)
SECTIONS=('Streaming','Your sources','Storage & History','Watch history')   # owner-approved mockup docs/design/live-tv-mockups.html, boards 1-2 (DEC-082); Watch history: docs/design/simkl-mockups.html, screen 1 (approved 2026-12-22)
STREAM,STORAGE,WATCH=0,2,3    # the services' sections; the middle one (Your sources) holds playlists, not services
SIMKL_SIGN_IN='RunScript(service.kodi.ios.bootstrap,simkl_signin_page)'
SIMKL_PAGE='RunScript(service.kodi.ios.bootstrap,simkl_page)'
TRAKT_PAGE='RunScript(service.kodi.ios.bootstrap,trakt_page)'      # the signed-in Trakt row opens the Trakt page (board docs/design/trakt-page-mockups.html)

# logins: (label, user-name setting, token setting); either may be '' when the add-on has no such setting.
# Elementum, Umbrella and TMDb Helper have no row any more (owner, 2026-12-04: the app uses Umbrella only to resolve streams; its sign-ins are the app's own).
SERVICES=[
 {'key':'alldebrid','name':'AllDebrid','addon':'service.kodi.ios.bootstrap','section':STREAM,'icon':'cloud-arrow-down.png','tint':'FFE8A317',
  'own':'alldebrid','sign_in':'RunScript(service.kodi.ios.bootstrap,debrid_signin_page)','manage':'RunScript(service.kodi.ios.bootstrap,debrid_signin_page,manage)'},
 {'key':'torbox','name':'TorBox','addon':'service.kodi.ios.bootstrap','section':STREAM,'icon':'box.png','tint':'FF3FB950',
  'own':'torbox','again':'RunScript(service.kodi.ios.bootstrap,torbox_signin_page,again)','sign_in':'RunScript(service.kodi.ios.bootstrap,torbox_signin_page)','manage':'RunScript(service.kodi.ios.bootstrap,torbox_signin_page,manage)'},
 {'key':'drive','name':'Google Drive','addon':'plugin.googledrive','section':STORAGE,'icon':'cloud.png','tint':'FF1A9E5C',
  'drive':True,'sign_in':DRIVE,'manage':DRIVE},
 {'key':'trakt','name':'Trakt','addon':'script.trakt','section':WATCH,'icon':'circle-check.png','tint':'FFED1C24',
  'logins':[('Trakt','user','authorization')],'bare':True,
  'sign_in':'RunScript(script.trakt,action=auth_info)','manage':TRAKT_PAGE},
 # Version 1.1 (board docs/design/premiumize-cloud-mockups.html): the Premiumize cloud shares the one Premiumize sign-in with the Debrid services row; signed in it opens the cloud page.
 {'key':'premiumize','name':'Premiumize cloud','addon':'service.kodi.ios.bootstrap','section':STORAGE,'icon':'cloud.png','tint':'FFFF375F','logo':'brand_premiumize.png',
  'pm':True,'sign_in':'RunScript(service.kodi.ios.bootstrap,more_signin_page,premiumize)','manage':'RunScript(service.kodi.ios.bootstrap,premiumize_cloud_page)'},
 # Version 1.1 (board docs/design/simkl-mockups.html, screen 1): Simkl sits next to Trakt in Watch history; both can be on at once. The tile is a light grey square with a black S ('letter').
 {'key':'simkl','name':'Simkl','addon':'service.kodi.ios.bootstrap','section':WATCH,'icon':'tv.png','tint':'FFD1D1D6','letter':'S','logo':'brand_simkl.png',
  'simkl':True,'sign_in':SIMKL_SIGN_IN,'manage':SIMKL_PAGE},
]
# Add-ons that have no Accounts row any more but whose Trakt sign-in still counts for the Settings setup card and the Home Trakt rows
# (ISSUE-612: removing the rows made setup_state raise KeyError: 'elementum' every 3 seconds on the phone).
TRAKT_HELPERS=[
 {'key':'elementum','name':'Elementum','addon':'plugin.video.elementum','logins':[('Trakt','trakt_username','trakt_token')],'none':'Trakt not linked',
  'sign_in':'RunPlugin(plugin://plugin.video.elementum/tracker/authorize?tracker=trakt)','manage':'RunScript(service.kodi.ios.bootstrap,addon_settings,plugin.video.elementum)'},
 {'key':'tmdb','name':'TMDb Helper','addon':'plugin.video.themoviedb.helper','logins':[('Trakt','','trakt_token')],'prefix':'Home rows · ',
  'sign_in':'RunScript(plugin.video.themoviedb.helper,authenticate_trakt)','manage':'RunScript(service.kodi.ios.bootstrap,addon_settings,plugin.video.themoviedb.helper)'},
]
ADD_SERVICE='RunScript(service.kodi.ios.bootstrap,debrid_choose_page)'
ADD_PLAYLIST='RunScript(service.kodi.ios.bootstrap,playlist_page)'
PLAYLISTS=3                    # playlists the page lists (more are kept, the page shows the first three)
# Extra rows under the services (ids 9611...).
LINKS=[('Where downloads go','circle-down.png','FF30B0C7','RunScript(service.kodi.ios.bootstrap,download_route_page)'),
       ('Profiles & Login Screen','user.png','FF0A84FF','RunScript(service.kodi.ios.bootstrap,profiles_page)')]

ATTENTION='RunScript(service.kodi.ios.bootstrap,drive_attention)'   # what a service that needs the person again opens: the page that says what is needed

def token_mark(refresh_token):
 """A short fingerprint of a refresh token, kept in KodiIOS.DriveSignedOut instead of the token: which saved sign-in Google refused."""
 import hashlib
 return hashlib.sha1(str(refresh_token or '').encode('utf-8')).hexdigest()[:12] if refresh_token else '1'

def refused(mark,drive_accounts):
 """True while the saved Drive sign-in is the one Google refused (mark from token_mark). Signing in again saves another token, which ends it at once."""
 if not mark:return False
 if mark=='1':return bool(drive_accounts)
 return any(token_mark(((a.get('access_tokens') or {}).get('refresh_token'))) == mark for a in drive_accounts)

def status(service,installed,get_setting,drive_accounts=(),own=None,drive_signed_out=False,own_refused=False,pm_line='',simkl_name='',simkl_again=False):
 """{'signed','text','button','action'} for one service. get_setting(id) reads the add-on's setting ('' if unset);
 drive_accounts: Google Drive's saved accounts (dicts with a 'name'); simkl_name: the Simkl account's name ('' when unknown); simkl_again: Simkl refused the saved sign-in and it could not be renewed."""
 prefix=service.get('prefix','')
 if service.get('simkl'):   # Simkl: the app's own sign-in (simkl_api, kept by more_token); signed in names the account and opens the Simkl page
  if simkl_again and bool(own and own(service['key'])):return {'signed':False,'attention':True,'text':t('Sign in again'),'button':'','action':service['sign_in']}
  if bool(own and own(service['key'])):return {'signed':True,'text':(str(simkl_name)+t(' \u00b7 syncing')) if simkl_name else t('Signed in'),'button':'','action':service['manage']}
  return {'signed':False,'text':t('Not signed in'),'button':t('Sign in'),'action':service['sign_in']}
 if service.get('pm'):   # Premiumize cloud: the one Premiumize sign-in (more_token), the line is the kept account details (premiumize_account.line)
  if bool(own and own(service['key'])):return {'signed':True,'text':pm_line or t('Signed in'),'button':'','action':service['manage']}
  return {'signed':False,'text':t('Not signed in'),'button':t('Sign in'),'action':service['sign_in']}
 if not installed:
  return {'signed':False,'text':t('Not installed'),'button':t('Install'),'action':'InstallAddon(%s)'%service['addon']}
 if service.get('own'):   # the app's own sign-in (debrid_token): not an add-on setting
  signed=bool(own and own(service['own']))
  if signed and own_refused:   # AllDebrid refused the saved key (blocked network, bad key): signed in on paper only, like Drive when Google refuses (ISSUE-531)
   return {'signed':False,'attention':True,'text':t('Sign in required'),'button':'','action':service.get('again','RunScript(service.kodi.ios.bootstrap,debrid_signin_page,again)')}
  if signed:return {'signed':True,'text':t('Signed in'),'button':'','action':service['manage']}
  return {'signed':False,'text':t('Not signed in'),'button':t('Sign in'),'action':service['sign_in']}
 if service.get('drive'):
  names=[str(a.get('name') or '').strip() for a in drive_accounts]
  if drive_accounts and drive_signed_out:   # Google refused the saved sign-in (invalid_grant): signed in on paper, no use in practice
   return {'signed':False,'attention':True,'text':t('Sign in required'),'button':'','action':ATTENTION}
  if drive_accounts:
   shown=', '.join(n for n in names if n) or t('Signed in')
   return {'signed':True,'text':shown,'button':'','action':service['manage']}
  return {'signed':False,'text':t('Not signed in'),'button':t('Sign in'),'action':service['sign_in']}
 linked=[]
 for label,user_id,token_id in service['logins']:
  user=(get_setting(user_id) or '').strip() if user_id else ''
  token=(get_setting(token_id) or '').strip() if token_id else ''
  if user or token:linked.append((label,user))
 if not linked:
  return {'signed':False,'text':prefix+t(service.get('none','Not signed in')),'button':t('Sign in'),'action':service['sign_in']}
 if len(service['logins'])==1:
  user=linked[0][1];text=(user or t('Signed in')) if service.get('bare') else (t('Signed in as %s')%user if user else t('Signed in'))
 else:text=t('Signed in · ')+', '.join(label for label,_ in linked)
 return {'signed':True,'text':prefix+text,'button':'','action':service['manage']}

def initials(name):
 words=[w for w in str(name or '').replace('_',' ').split() if w[:1].isalnum()]
 return ''.join(w[0] for w in words[:2]).upper() or '?'

def summary(states,debrid=None):
 """'3 of 4 services signed in'. The Accounts page lists four services: Debrid services (AllDebrid, TorBox, Real-Debrid and Premiumize are ONE row, signed in when any of them is; `debrid`
 says so, else AllDebrid or TorBox signed in), Google Drive, Premiumize cloud and Trakt. Services that are not installed do not count."""
 rows=[];streamed=False;stream_in=False
 for service,state in zip(SERVICES,states):
  if state['button']==t('Install'):continue
  if service['section']==STREAM:streamed=True;stream_in=stream_in or bool(state['signed'])
  else:rows.append(bool(state['signed']))
 if streamed:rows.insert(0,stream_in if debrid is None else bool(debrid))
 if not rows:return t('No account add-ons installed')
 return t('%d of %d service signed in' if len(rows)==1 else '%d of %d services signed in')%(sum(rows),len(rows))

def _positions(keys):
 """'only' | 'first' | 'mid' | 'last' for each visible row of one rounded group."""
 n=len(keys);return {k:('only' if n==1 else 'first' if i==0 else 'last' if i==n-1 else 'mid') for i,k in enumerate(keys)}

def stream_names(states):
 """['debrid', 'torbox'] (debrid_choice's names) for the streaming services that are signed in, in row order."""
 import debrid_choice
 name={'alldebrid':debrid_choice.ALLDEBRID,'torbox':debrid_choice.TORBOX}
 return [name[svc['key']] for svc,st in zip(SERVICES,states) if svc['section']==STREAM and st['signed'] and svc['key'] in name]

def layout(states,playlists,choice=''):
 """Window properties for the Streaming and Your sources groups. Version 1.1 (board docs/design/debrid-services-mockups.html, approved 2026-12-22): the Streaming group is ONE
 row, Debrid services, which opens the menu of the four services; the per-service rows and pill switches are gone from this page (the menu's IN USE / Use replace them).
 The row's right side says which service Kodi uses (debrid.status). Rows: pos.<key> is the rounded-group position."""
 import debrid_choice,debrid_services
 props={}
 streams=[(n,st) for n,(svc,st) in enumerate(zip(SERVICES,states),1) if svc['section']==STREAM]
 props.update({'pos.'+k:v for k,v in _positions(['add']).items()})
 props['stream.add']='true'
 for n,st in streams:   # no per-service rows here any more
  props['acct.%d.pill'%n]='';props['acct.%d.sub'%n]='';props['acct.%d.dim'%n]=''
 signed={'alldebrid':False,'torbox':False,'realdebrid':False,'premiumize':False}
 for (svc,st) in zip(SERVICES,states):
  if svc['section']==STREAM and svc['key'] in signed:signed[svc['key']]=bool(st['signed'])
 try:
  import more_token
  for key in (k for k in more_token.KEYS if k!='simkl'):signed[key]=more_token.has(key)
 except Exception:pass
 props['stream.note.ok']='';props['stream.note']=''      # the row itself says which service is in use now (debrid.status)
 props.update(debrid_services.accounts_props(signed,choice or debrid_choice.read() or debrid_choice.DEFAULT))
 shown=list(playlists)[:PLAYLISTS]
 keys=['src.%d'%i for i in range(1,len(shown)+1)]+['srcadd']
 props.update({'pos.'+k:v for k,v in _positions(keys).items()})
 for i in range(1,PLAYLISTS+1):
  pl=shown[i-1] if i<=len(shown) else None
  props['src.%d.name'%i]=(pl.get('name') or t('My IPTV')) if pl else ''
  props['src.%d.sub'%i]=(t('%s channels') % thousands(int(pl.get('channels') or 0)) if pl and pl.get('channels') else t('Playlist')) if pl else ''
 return props

def watch_use(states,use):
 """{key: {'pill','sub'}} for the signed-in Watch history services (watch_history_choice.rows): one at a time, the other is paused."""
 import watch_history_choice as wc
 signed={svc['key']:bool(st['signed']) for svc,st in zip(SERVICES,states) if svc['section']==WATCH}
 return wc.rows(signed,use)

def properties(states,profile_name,thumb='',playlists=(),choice='',debrid=None,use=None):
 """Window properties for portrait/IOSAccounts.xml: acct.<n>.* for service n (1-based, SERVICES order)."""
 # Kodi's stock profile picture (DefaultUser.png) is not a picture of anyone: show the initials instead.
 thumb='' if not thumb or 'DefaultUser' in thumb else thumb
 props={'name':profile_name or t('Master user'),'initials':initials(profile_name or t('Master user')),'thumb':thumb,
        'summary':summary(states,debrid)}
 for n,(service,state) in enumerate(zip(SERVICES,states),1):
  props.update({'acct.%d.name'%n:service['name'],'acct.%d.icon'%n:service['icon'],'acct.%d.tint'%n:service['tint'],
                'acct.%d.text'%n:state['text'],'acct.%d.signed'%n:'true' if state['signed'] else '',
                'acct.%d.button'%n:state['button'],'acct.%d.attention'%n:'true' if state.get('attention') else ''})
 props.update(layout(states,playlists,choice))
 for n,service in enumerate(SERVICES,1):
  props['acct.%d.pill'%n]=''
 if use is not None:      # Watch history is one at a time (owner rule 2026-12-22): a switch and "In use" on each signed-in service, "Paused · Trakt is in use" on the other
  for n,(service,state) in enumerate(zip(SERVICES,states),1):
   row=watch_use(states,use).get(service['key']) if service['section']==WATCH else None
   if row:
    name=str(state['text']).replace(t(' \u00b7 syncing'),'')
    props['acct.%d.pill'%n]=row['pill']
    props['acct.%d.text'%n]=row['sub'] if row['pill']!='on' or name in ('',t('Signed in')) else name+t(' \u00b7 In use')
 for n,service in enumerate(SERVICES,1):
  if service['section']==STREAM:props['acct.%d.signed'%n]='';props['acct.%d.attention'%n]=''   # the Streaming group is one Debrid services row now (layout)
 return props

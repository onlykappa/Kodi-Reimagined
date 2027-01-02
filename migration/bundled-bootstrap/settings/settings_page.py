"""Portrait Settings (owner-approved mockups, design/settings-mockups): an iOS 27 Settings-style grouped list in place
of Fuse's landscape Settings window shrunk into the middle of the screen, plus the Accounts page.

- portrait/Settings.xml: the Settings home (profile card -> Accounts, add-on updates banner, every Kodi category as a
  row with a black icon tile and coloured glyph) and, in the same window, the Customisation page (Fuse's own
  customisation entries). Window(10004).Property(Settings.Page) picks the page.
- portrait/IOSAccounts.xml: provider sign-ins, filled by accounts_page.py (accounts.py).

Leaf pages (Kodi's own categories, add-on settings) still open their windows. portrait.py passes its helpers in `p`.
"""
import os, sys   # this file is also loaded straight from disk (another add-on, the page builders)
if os.path.dirname(os.path.abspath(__file__)) not in sys.path:
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import os,re,importlib.util as _iu
from reimagined_words import t
_spec=_iu.spec_from_file_location('accounts',os.path.join(os.path.dirname(os.path.abspath(__file__)),'accounts.py'))
accounts=_iu.module_from_spec(_spec);_spec.loader.exec_module(accounts)

BOOT='special://xbmc/addons/service.kodi.ios.bootstrap/'
ACCOUNTS='RunScript(service.kodi.ios.bootstrap,accounts_page)'
SEARCH='RunScript(service.kodi.ios.bootstrap,settings_search)'
ADDON_UPDATES='RunScript(service.kodi.ios.bootstrap,addon_updates)'
WINDOW='10004'
PAGE='Window(%s).Property(Settings.Page)'%WINDOW
ON_ROOT='String.IsEmpty(%s)'%PAGE
ON_CUSTOM='String.IsEqual(%s,custom)'%PAGE
ON_LIBRARY='String.IsEqual(%s,library)'%PAGE
ON_REIMAGINED='String.IsEqual(%s,reimagined)'%PAGE
ON_BADGES='String.IsEqual(%s,badges)'%PAGE
ON_OSD='String.IsEqual(%s,osd)'%PAGE
ON_TABS='String.IsEqual(%s,tabs)'%PAGE
ON_INFO='String.IsEqual(%s,info)'%PAGE
ON_VIEWS='String.IsEqual(%s,views)'%PAGE
ON_STREAM='String.IsEqual(%s,streaming)'%PAGE
# Customisation's own pages: (page, condition, first row, the Customisation row it came from, title).
SUBPAGES=(('badges',ON_BADGES,9501,9414,'Poster Badges'),('osd',ON_OSD,9531,9411,'Video Controls'),('tabs',ON_TABS,9551,9401,'Tabs'),
          ('info',ON_INFO,9561,9412,'Info Page'),('views',ON_VIEWS,9581,9413,'View Types'),('streaming',ON_STREAM,9601,9702,'Streaming'))   # Streaming is the Reimagined settings row 9702; Back returns there. Not in Customisation
ON_SUBPAGE=' | '.join('[%s]'%c for _,c,_,_,_ in SUBPAGES)
ON_CUSTOMSUB=' | '.join('[%s]'%c for n,c,_,_,_ in SUBPAGES if n!='streaming')   # the pages that go back to Customisation
HOME_SUBPAGES=('streaming',)                                              # the pages that go back to the Settings home
COUNTS='RunScript(service.kodi.ios.bootstrap,customise_counts)'
import addon_outdated
UPDATES=addon_outdated.ANY      # only add-ons the person put in
import xml.etree.ElementTree as ET
FUSE='skin.arctic.fuse.3'

# iOS metrics at 2.687 units/pt: 52pt rows, 26pt group corners, 31pt icon tiles, 34pt between groups.
ROW=140;ROW2=170;RADIUS=70;TILE=84;GLYPH=66;GAP=90;PAD=43;TEXT_X=PAD+TILE+38
TILE_BG='FF161618';RED='FFFF453A';BLUE='FF0A84FF';GREEN='FF30D158';YELLOW='FFFFD60A'
PURPLE='FFBF5AF2';ORANGE='FFFF9F0A';TEAL='FF64D2FF';PINK='FFFF6AB0';SILVER='FFAEAEB2'

def toggle(p,on):
 """iOS 26 switch (63x28 pt): green or grey capsule with the elongated white knob."""
 w,h=170,76;kw,kh=104,64;kx=w-kw-6 if on else 6;ky=6;track=(48,209,88) if on else (57,57,61)
 def pixel(x,y):
  a=p.coverage(x,y,w,h,h/2);k=p.coverage(x-kx,y-ky,kw,kh,kh/2) if kx<=x<kx+kw and ky<=y<ky+kh else 0
  r,g,b=(int(t+(255-t)*k) for t in track);return (r,g,b,int(255*max(a,k)))
 return p.png(w,h,pixel)

def hl(p):
 """Focus highlight: rounded rectangle inset 10 units from every edge of the row (9-slice border 44)."""
 n=120;return p.png(n,n,lambda x,y:(255,255,255,int(255*p.coverage(x-10,y-10,n-20,n-20,34)) if 10<=x<n-10 and 10<=y<n-10 else 0))

def textures(p):
 return {'group.png':p.rounded(160,160,RADIUS),'card43.png':p.rounded(128,128,43),'card23.png':p.rounded(64,64,23),'circle72.png':p.rounded(144,144,72),   # the phone's Providers, person and trailer cards: each drawn with its own radius as border
         'tile84.png':p.rounded(TILE,TILE,24),'tile100.png':p.rounded(100,100,28),
         'avatar.png':p.rounded(300,300,150),'avatar_s.png':p.rounded(160,160,80),
         'hl.png':hl(p),'toggle_on.png':toggle(p,True),'toggle_off.png':toggle(p,False)}

# Rows: (id, label, actions joined by \x00, glyph, tint, value, badge condition)
def R(id,text,actions,glyph='',tint=SILVER,value='',badge=''):return (id,text,actions,glyph,tint,value,badge)
CUSTOM_PAGE='SetProperty(Settings.Page,custom,%s)\x00SetFocus(9401)\x00RunScript(service.kodi.ios.bootstrap,customise_counts)\x00RunScript(service.kodi.ios.bootstrap,tabs_sync)'%WINDOW   # tabs_sync: the Live row's playlist name and the bar's tab count
LIBRARY_PAGE='SetProperty(Settings.Page,library,%s)\x00SetFocus(9453)'%WINDOW
LIBRARY_SCAN='RunScript(service.kodi.ios.bootstrap,library_scan)'
LIBRARY_STATUS='RunScript(service.kodi.ios.bootstrap,library_status)'
LIBRARY_REFRESH='RunPlugin(plugin://plugin.video.kodi.ios.watch/?action=library_refresh&all=1)'
REIMAGINED_PAGE='SetProperty(Settings.Page,reimagined,%s)\x00SetFocus(9701)\x00RunScript(service.kodi.ios.bootstrap,reimagined_values)'%WINDOW
# Settings home (Version 1.1, owner-approved board reimagined-settings-mockups.html, Option A): the Reimagined settings card where the Tools and help rows were, then Kodi's own pages.
# Everything else moved onto the Reimagined settings page (reimagined_settings.GROUPS); nothing was dropped (reimagined_settings.MOVES).
ROOT=[
 [R(9119,'Reimagined settings',REIMAGINED_PAGE,'wand-magic-sparkles.png',PURPLE,'',badge=('NEW',BLUE))],
 [R(9111,'Skin','RunScript(service.kodi.ios.bootstrap,skin_settings_page)','paintbrush.png',PURPLE),
  R(9112,'Interface','RunScript(service.kodi.ios.bootstrap,section_page,interface)','palette.png',BLUE),
  R(9113,'Customisation',CUSTOM_PAGE,'sliders.png','FFD1D1D6'),
  R(9114,'Player','RunScript(service.kodi.ios.bootstrap,section_page,player)','circle-play.png',GREEN),
  R(9115,'Media','RunScript(service.kodi.ios.bootstrap,section_page,media)','film.png',ORANGE),
  R(9131,'System','RunScript(service.kodi.ios.bootstrap,section_page,system)','gear.png',SILVER),
  R(9132,'Services','RunScript(service.kodi.ios.bootstrap,section_page,services)','sitemap.png',TEAL),
  R(9133,'Profiles','RunScript(service.kodi.ios.bootstrap,profiles_page)','user.png',BLUE),
  R(9141,'Add-ons','ActivateWindow(addonbrowser)','puzzle-piece.png',ORANGE,badge=UPDATES)],
]
ROOT_HEADINGS={1:'Kodi'}      # the heading over a ROOT group
# Fuse's Customisation list (1080i/Settings.xml), same actions.
def fuse_dialog(items,title):
 return 'SetProperty(CustomDialogSettingsItems,%s,Home)\x00SetProperty(CustomDialogSettingsTitle,%s,Home)\x00ActivateWindow(1118)'%(items,title)
def subpage(name):
 first=[f for n,_,f,_,_ in SUBPAGES if n==name][0]
 return 'SetProperty(Settings.Page,%s,%s)\x00SetFocus(%d)'%(name,WINDOW,first)+('\x00SetFocus(%d)'%(first+40) if name=='tabs' else '')   # the Tabs page has a variant without Live, whose ids sit 40 higher
BADGES_PAGE,OSD_PAGE,TABS_PAGE,INFO_PAGE,VIEWS_PAGE,STREAM_PAGE=(subpage(n) for n in ('badges','osd','tabs','info','views','streaming'))
# The phone's action of each Reimagined settings row (key: reimagined_settings.ITEMS), and the id of its row on the page.
BOOT='RunScript(service.kodi.ios.bootstrap,%s)'
REIMAGINED_ACTION={
 'debrid':BOOT%'debrid_choose_page','streaming':STREAM_PAGE, 'providers':BOOT%'providers_page','p2p':BOOT%'coming_soon,p2p','upscale':BOOT%'coming_soon,upscale','library_status':LIBRARY_STATUS,
 'where':BOOT%'download_route_page','drive':BOOT%'drive_accounts_page','premiumize':BOOT%'reimagined_values,premiumize','library':LIBRARY_PAGE,
 'favourites':BOOT%'favourites_manager','notifications':BOOT%'notify_test','updates':BOOT%'check_updates','how':BOOT%'how_it_works_page',
 'report':BOOT%'report_page','export':BOOT%'export_logs','files':BOOT%'tools_phone,files','events':BOOT%'tools_phone,events','info':BOOT%'tools_phone,info',   # board v1.5/mobile-24
 'preintegrated':BOOT%'addons_page,kept','recovery':BOOT%'navigation_menu','activity':'Addon.OpenSettings(service.kodi.ios.bootstrap)'}
COUNT=lambda key:'$INFO[Window(%s).Property(custom.%s)]'%(WINDOW,key)
CUSTOM=[
 ('Home Screen',[R(9401,'Tabs',TABS_PAGE,'table-cells-large.png',BLUE,COUNT('rows'))],
  'Switch Movies, Live and TV on or off, and choose the rows on each tab.'),
 ('Pages',[R(9411,'Video Controls',OSD_PAGE,'circle-play.png',GREEN,COUNT('osd')),
  R(9412,'Info Page',INFO_PAGE,'circle-info.png',SILVER,COUNT('info')),
  R(9413,'View Types',VIEWS_PAGE,'grip.png',PURPLE,COUNT('views')),
  R(9414,'Poster Badges',BADGES_PAGE,'circle-check.png',ORANGE,COUNT('badges'))],''),
 ('',[R(9421,'Skin Settings','RunScript(service.kodi.ios.bootstrap,skin_settings_page)','paintbrush.png',PURPLE),
  R(9422,'TMDb Helper','Addon.OpenSettings(plugin.video.themoviedb.helper)','film.png','FF01B4E4')],
  'TMDb Helper fills the Home rows. Sign in to Trakt from Accounts.'),
]
LIBRARY=[
 # ISSUE-329 (owner, 2026-11-15): Scan iPhone files, Refresh Library, Check Drive for problems and Download problems
 # went: the service scans Kodi Downloads by itself, Library status and the Movies/TV pages have Refresh, and problems
 # reach Notifications (Download problems from its help, Drive problems as their own message).
 ('Library',[R(9453,'Movies','RunScript(service.kodi.ios.bootstrap,library_manager,movie)','film.png',ORANGE),
  R(9454,'TV Shows','RunScript(service.kodi.ios.bootstrap,library_manager,tv)','tv.png',PURPLE)],
  'Includes completed downloads on this iPhone and in Google Drive.'),
 ('Kodi and AirPlay',[R(9457,'Library status',LIBRARY_STATUS,'file-waveform.png',PURPLE)],
  'Every movie and show in Google Drive › Kodi Downloads is prepared once, so seeking on Kodi and AirPlay never waits. Check now to see what is ready, waiting or paused.'),
 ('Google Drive',[R(9455,'Google Drive settings','Addon.OpenSettings(plugin.googledrive)','cloud.png',BLUE)],   # Transfer settings (Kodi's old page of the add-on) went: only the search still led there (2026-12-31)
  'Kodi can scan its own files and folders made available to the app.'),
]

# Native switch pages (round-4 mockups 08 and 10). Each switch writes the same skin setting as Fuse's box did:
# S(id, label, setting, on when the setting is absent, needs this condition to be changeable).
def S(id,text,setting,inverted=False,enable='',then='',sub=''):return {'id':id,'text':text,'setting':setting,'inverted':inverted,'enable':enable,'then':then,'sub':sub}
def on_condition(sw):return ('!' if sw['inverted'] else '')+'Skin.HasSetting(%s)'%sw['setting']
BADGES=[
 ('On Posters',[S(9501,'Watched','Indicator.DisableWatched',True),S(9502,'In Your Library','Indicator.DisableLibrary',True),
  S(9503,'Part of a Collection','Indicator.DisableCollection',True),S(9504,'Progress Bar','Indicator.DisableProgress',True),
  S(9505,'Video Versions','Indicator.MovieVersionBanner')],'Shown on the posters in Home, Movies, TV and the Library.'),
 ('Episodes & TV',[S(9511,'Episodes Left','Indicator.DisableEpisodes',True),
  S(9512,'Also on Shows Not Started','Indicator.EnableUnwatchedCount',False,'!Skin.HasSetting(Indicator.DisableEpisodes)'),
  S(9513,'Premiere / Finale','Indicator.EpisodeTypeBanner')],   # no Live TV: its Catch-up indicator is gone
  'Episodes Left counts the episodes you have not watched yet, on shows you have started.'),
 ('Trakt (TMDb Helper)',[S(9521,'On Your Watchlist','Indicator.TraktWatchlist'),S(9522,'In Your Favourites','Indicator.TraktFavourites')],
  'Shown when you are signed in to Trakt in TMDb Helper.'),
]
# Streaming (DEC-096, owner-approved docs/design/stream-quality-mockups.html board 3): the quality question. Keep my quality is stored inverted (Stream.NoSeasonKeep), so it is on until switched off.
STREAM=[
 ('Quality',[S(9601,'Auto select quality','Stream.AutoQuality',sub='Plays the best match, no question')],
  'Off: you choose a quality each time. On: Best match plays by itself.'),
 ('Seasons',[S(9602,'Keep my quality for a season','Stream.NoSeasonKeep',True,sub='Next episodes use the quality you chose')],
  'Turn this on and you pick once per season. A new season asks again, or follows Auto select.'),
 ('Downloads (testing)',[S(9604,'Download with the app itself','Stream.OwnDownloads',sub='Tap a quality, it goes to Drive')],
  'Off: Elementum finds the download as before. On: the app searches and shows the quality card. Peers still use Elementum.'),
 ('Next episode',[S(9603,'Auto-play next episode','Stream.NoAutoNext',True,sub='Starts the next one when an episode ends')],
  'Stopping an episode yourself never starts the next one. The Next Episode button in the video controls works either way.'),
]
try:
 import skip_intro_phone      # the phones' own button: without it the switch would do nothing
 STREAM[-1][1].append(S(9605,'Skip intro button','Stream.NoSkipIntro',True,sub='One press goes to the end of the opening'))
 if not __import__('p2p_switch').windows():      # the PC's page holds two lines, and its row has its own help (set_specs)
  STREAM[-1]=STREAM[-1][:2]+(STREAM[-1][2]+' Skip intro button: shows a button while an opening plays. Nothing skips by itself.',)
except ImportError:pass
if not __import__('p2p_switch').windows():
 STREAM=[group for group in STREAM if group[0]!='Downloads (testing)']      # a phone downloads with the app itself, always
 STREAM[0][1][0]['then']='RunScript(service.kodi.ios.bootstrap,reimagined_values)'      # the Streaming row says Best fit or You choose at once
OSD_TIMEOUT='Skin.String(OSD_Timeout)'
OSD=[
 ('Controls',[('value',R(9531,'Hide Controls After','Skin.SetNumeric(OSD_Timeout)',value='$INFO[%s,, s]'%OSD_TIMEOUT))],
  'Leave it empty to keep the controls until you tap the video.'),
 ('Info Over the Video',[S(9541,'Landscape Artwork','OSD.InfoOverlay.DisableLandscapeOnInfo',True),
  S(9542,'Plot & Ratings','OSD.InfoOverlay.DisablePlotRatingsOnInfo',True)],'Shown when a video starts and when you pause it.'),
]
ROWS_SCRIPT='RunScript(service.kodi.ios.bootstrap,customise_rows,tab=%s)'
ROWS_SCRIPT='RunScript(service.kodi.ios.bootstrap,customise_rows,tab=%s)'
TABS_SYNC='RunScript(service.kodi.ios.bootstrap,tabs_sync)'
HAS_LIVE='Skin.HasSetting(Portrait.HasLive)'
def tab_switch(id,text,key,**more):return S(id,text,'Portrait.TabOff.'+key,True,then=TABS_SYNC,**more)
def tab_page(live,sports=False):
 """Settings › Tabs (mockup board 8 of live-tv-mockups.html): a switch per tab, Library always on, Live whenever it has channels (free ones or a playlist). Two variants swap on the
 playlist flag; the one without Live has its own ids (40 and 6 higher) so every id on the page stays unique. `sports`: the Windows app's own Sports tab (the phone has none)."""
 a=0 if live else 40;b=0 if live else 6
 rows=[('value',R(9551+a,'Home','','','','Always on')),tab_switch(9552+a,'Movies','movies')]
 if live:rows.append(tab_switch(9553,'Live','live',sub='$INFO[Window(Home).Property(KodiIOS.LiveName)]'))
 if sports:rows.append(tab_switch(9557+a,'Sports','sports'))
 rows+=[tab_switch(9554+a,'TV Shows','tv'),('value',R(9555+a,'Library','','','','Always on')),('value',R(9556+a,'Search','','','','Always on'))]
 return [('Tab Bar',rows,('Home, Library and Search are always there. Movies, Live, Sports and TV can be switched off.' if sports else 'Home, Library and Search are always there. Movies, Live and TV can be switched off.')+
   ' Live shows free channels and any playlist you add in Accounts.'),
  ('Rows',[('value',R(9571+b,'Home Rows',ROWS_SCRIPT%'home','house.png',BLUE,COUNT('rows.home'))),
   ('value',R(9572+b,'Movies Rows',ROWS_SCRIPT%'movies','film.png',ORANGE,COUNT('rows.movies'))),
   ('value',R(9573+b,'TV Shows Rows',ROWS_SCRIPT%'tv','tv.png',PURPLE,COUNT('rows.tv')))],
   'Tap one to choose its rows. Library and Search are fixed pages.')]
TABS_PAGE_ROWS=tab_page(True)
TABS_PAGE_NO_LIVE=tab_page(False)
def when(body,condition):
 """`body` (a list's controls) shown only while `condition` holds: every top-level control gets the same <visible>."""
 root=ET.fromstring('<r>%s</r>'%body)
 for child in root:
  v=ET.Element('visible');v.text=condition;child.insert(0,v)
 return ''.join(ET.tostring(c,encoding='unicode') for c in root)
# Our info page (portrait.video_info) draws these rows under the plot, from TMDb Helper.
INFO=[
 ('Sections',[S(9561,'Starring','KodiIOS.Info.NoStarring',True),S(9562,'Crew','KodiIOS.Info.NoCrew',True),
  S(9565,'More Like This','KodiIOS.Info.Recommendations'),S(9566,'Videos & Trailers','KodiIOS.Info.NoVideos',True)],
  'The rows on a movie or show page, from TMDb Helper. More Like This is off until you turn it on. Seasons and Collection always show.'),
]
# The Windows Info page: there every row is on until switched off (ui/title.py and ui/show.py read the Disable switches).
INFO_PC=[
 ('Sections',[S(9561,'Starring','VideoInfo.Widgets.DisableStarring',True),S(9562,'Crew','VideoInfo.Widgets.DisableCrew',True),
  S(9563,'Seasons','VideoInfo.Widgets.DisableSeasons',True),S(9564,'Collection','VideoInfo.Widgets.DisableCollection',True),
  S(9565,'Recommendations','VideoInfo.Widgets.DisableRecommendations',True),S(9566,'Videos & Trailers','VideoInfo.Widgets.DisableVideos',True)],
  'The rows under the plot on a movie or show page, from TMDb Helper. Seasons shows on shows, Collection on movies.'),
]
GRID='Skin.String(Portrait.Grid)'
VIEWS=[
 ('Movies & TV Shows',[('radio',R(9581,'Poster Grid · 3 across','Skin.Reset(Portrait.Grid)'),'String.IsEmpty(%s)'%GRID),
  ('radio',R(9582,'Large Posters · 2 across','Skin.SetString(Portrait.Grid,large)'),'String.IsEqual(%s,large)'%GRID)],
  'How the Library, categories and search results show movies and shows.'),
]
def view_name(visible):return 'Large Posters' if visible('String.IsEqual(%s,large)'%GRID) else 'Poster Grid'

def switches(page):return [r for _,rows,_ in page for r in rows if isinstance(r,dict)]
def count_rules():
 """{property: [conditions]} for customise_counts.py: how many of a page's switches are on."""
 return {'badges':[on_condition(sw) for sw in switches(BADGES)],'osd':[on_condition(sw) for sw in switches(OSD)],
         'info':[on_condition(sw) for sw in switches(INFO)]}

def clicks(p,actions):return ''.join('<onclick>%s</onclick>'%p.e(a) for a in actions.split('\x00') if a)

def nav(ids):
 """onup/ondown between consecutive focusable rows. ids: [(id, visible condition or '')] in screen order; a row with
 a condition is skipped when hidden (exclusive conditions, so only one navigation runs)."""
 out={}
 def step(seq):
  tags=[];hide=[]
  for target,cond in seq:
   if cond:
    tags.append((' + '.join(hide+[cond]),target));hide.append('![%s]'%cond)   # Kodi groups with [ ], not ( )
   else:
    tags.append((' + '.join(hide),target));break
  return tags
 for i,(rid,_) in enumerate(ids):
  out[rid]=(step(list(reversed(ids[:i]))),step(ids[i+1:]))
 return out

def nav_xml(p,moves):
 up,down=moves;xml=''
 for tag,items in (('onup',up),('ondown',down)):
  for cond,target in items:xml+='<%s%s>%s</%s>'%(tag,' condition="%s"'%p.e(cond) if cond else '',target,tag)
 return xml

def highlight(p,w,h):
 # iOS 26 press state: a rounded inset highlight, so it never pokes out of the group's rounded corners.
 return ('<texturefocus border="44" colordiffuse="1FFFFFFF">%shl.png</texturefocus><texturenofocus />'%p.MEDIA)

VALUE_ROOM=400
# A row with a grey line gives its name and line the whole width up to the chevron: the boxes lie over each other, the words never do (a fixed column cut "Where downloads go" beside a short
# "This iPhone"). test_phone_settings_values measures name, line and longest value of every row in the six languages.
def row_xml(p,r,y,first,moves,w,height=ROW,check='',line=''):
 rid,text,actions,glyph,tint,value,badge=r;x=TEXT_X if glyph else PAD
 taken=PAD+34+20
 xml=('<control type="button" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height><label></label>%s%s%s</control>'
      %(rid,y,w,height,highlight(p,w,height),clicks(p,actions),nav_xml(p,moves)))
 if not first:xml+=p.image(x,y,w-x,2,p.MEDIA+'white.png',p.SEP)
 if glyph:
  xml+=p.surface(PAD,y+(height-TILE)//2,TILE,TILE,'tile84.png',TILE_BG,24)+p.icon(PAD+(TILE-GLYPH)//2,y+(height-GLYPH)//2,GLYPH,glyph,tint)
 if line:      # a grey line under the name (Reimagined settings, board mobile-11)
  xml+=p.label(x,y+24,w-x-taken,70,text,'p_body')+p.label(x,y+94,w-x-taken,52,line,'p_cap',p.GREY)
 else:xml+=p.label(x,y,w-x-300,height,text,'p_body')
 right=w-PAD-34
 if value:xml+=p.label(right-VALUE_ROOM-20+(0 if actions else 34),y,VALUE_ROOM,height,value,'p_body',p.GREY,'right')
 if isinstance(badge,tuple):      # a word on a coloured pill (the NEW of the Reimagined settings card)
  xml+=('<control type="group"><left>%d</left><top>%d</top>'%(right-190,y+(height-60)//2)+p.surface(0,0,150,60,'badge6.png','330A84FF',6)+
        p.label(0,0,150,60,'[B]%s[/B]'%badge[0],'p_foot_b','FF64B5FF','center')+'</control>')
 elif badge:
  xml+=('<control type="group"><left>%d</left><top>%d</top><visible>%s</visible>'%(right-100,y+(height-60)//2,badge)+
        p.surface(0,0,80,60,'pill_56.png',RED,28)+p.label(0,0,80,60,addon_outdated.NUMBER,'p_foot_b',p.WHITE,'center')+'</control>')
 if check:xml+=p.icon(right-10,y+(height-50)//2,50,'check.png',BLUE,'<visible>%s</visible>'%check)
 elif actions:xml+=p.icon(right,y+(height-34)//2,34,'chevron-right.png',p.GREY)   # a row with no action (Library: Always on) has no chevron
 return xml

def card(p,rows,moves,visible='',height=ROW,lines={}):
 """One rounded group of rows (inset 20 pt, like iOS)."""
 w=p.WIDTH-2*p.SIDE;h=height*len(rows)
 inner=''.join(row_xml(p,r,i*height,i==0,moves[r[0]],w,height,line=lines.get(r[0],'')) for i,r in enumerate(rows))
 return ('<control type="group"><width>%d</width><height>%d</height>%s'%(p.WIDTH,h,'<visible>%s</visible>'%visible if visible else '')+
         p.surface(p.SIDE,0,w,h,'group.png',p.SURFACE,RADIUS)+'<control type="group"><left>%d</left>%s</control></control>'%(p.SIDE,inner))

def spacer(h,visible=''):
 return '<control type="image"><height>%d</height>%s<texture /></control>'%(h,'<visible>%s</visible>'%visible if visible else '')

def footer(p,text,h=110):
 # Grows with its text (build 224 rig audit: Accounts' and Library's last footer lines were cut off): p_foot fits
 # about 46 characters per line across the page, 44 units a line.
 import math
 h=max(h,30+44*math.ceil(len(str(text))/46.0))
 return ('<control type="group"><width>%d</width><height>%d</height>'%(p.WIDTH,h)+
         p.label(p.SIDE+PAD,10,p.WIDTH-2*(p.SIDE+PAD),h-20,text,'p_foot',p.GREY,'left','<aligny>top</aligny><wrapmultiline>true</wrapmultiline>')+'</control>')

def section(p,text):
 return ('<control type="group"><width>%d</width><height>80</height>'%p.WIDTH+
         p.label(p.SIDE+PAD,0,p.WIDTH-2*(p.SIDE+PAD),70,text,'p_h3',p.GREY)+'</control>')

def profile_card(p,moves):
 """Apple Account-style card: profile picture (or a person glyph), profile name, the services on the Accounts page."""
 w=p.WIDTH-2*p.SIDE;h=220;a=160;ay=(h-a)//2
 thumb='!String.IsEmpty(System.ProfileThumb) + !String.Contains(System.ProfileThumb,DefaultUser)'
 return ('<control type="group"><width>%d</width><height>%d</height>'%(p.WIDTH,h)+p.surface(p.SIDE,0,w,h,'group.png',p.SURFACE,RADIUS)+
  '<control type="group"><left>%d</left>'%p.SIDE+
  '<control type="button" id="9101"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>%s%s%s</control>'
   %(w,h,highlight(p,w,h),clicks(p,ACCOUNTS),nav_xml(p,moves))+
  p.surface(PAD,ay,a,a,'avatar_s.png','FF7B88C4')+p.icon(PAD+(a-80)//2,ay+(a-80)//2,80,'user.png',p.WHITE,'<visible>![%s]</visible>'%thumb)+
  p.image(PAD,ay,a,a,'$INFO[System.ProfileThumb]',p.WHITE,'<visible>%s</visible>'%thumb,'',p.MEDIA+'avatar_s.png')+
  p.label(PAD+a+40,40,w-PAD-a-140,70,'Accounts','p_h3')+
  p.label(PAD+a+40,108,w-PAD-a-140,60,'Debrid services & more','p_foot',p.GREY)+
  p.icon(w-PAD-34,(h-34)//2,34,'chevron-right.png',p.GREY)+'</control></control>')

def updates_banner(p,moves):
 return card(p,[R(9102,'Add-on Updates Available',ADDON_UPDATES,badge=UPDATES)],moves,UPDATES)

def search_field(p,moves):
 """iOS Settings search field at the top of the list: opens Kodi's keyboard and lists the matching settings."""
 w=p.WIDTH-2*p.SIDE;h=124
 return ('<control type="group"><width>%d</width><height>%d</height><control type="group"><left>%d</left>'%(p.WIDTH,h,p.SIDE)+
  '<control type="button" id="9100"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>'
  '<texturefocus border="54" colordiffuse="FF3A3A3C">%spill_108.png</texturefocus><texturenofocus border="54" colordiffuse="%s">%spill_108.png</texturenofocus>'
  '%s%s</control>'%(w,h,p.MEDIA,p.SURFACE,p.MEDIA,clicks(p,SEARCH),nav_xml(p,moves))+
  p.icon(36,(h-44)//2,44,'magnifying-glass.png',p.GREY)+p.label(100,0,w-140,h,'Search','p_body',p.GREY)+'</control></control>')

def switch_row(p,sw,y,first,moves,w):
 on=on_condition(sw);tx,ty=w-PAD-130,y+(ROW-58)//2
 xml=('<control type="button" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height><label></label>%s%s%s%s</control>'
      %(sw['id'],y,w,ROW,highlight(p,w,ROW),'<enable>%s</enable>'%sw['enable'] if sw['enable'] else '',
        '<onclick>Skin.ToggleSetting(%s)</onclick>%s'%(sw['setting'],'<onclick>%s</onclick>'%p.e(sw['then']) if sw.get('then') else ''),nav_xml(p,moves)))
 if not first:xml+=p.image(PAD,y,w-PAD,2,p.MEDIA+'white.png',p.SEP)
 dim='<animation effect="fade" start="100" end="40" time="0" condition="![%s]">Conditional</animation>'%sw['enable'] if sw['enable'] else ''
 return xml+('<control type="group">%s'%dim+(p.label(PAD,y+12,w-PAD-200,70,sw['text'],'p_body')+p.label(PAD,y+78,w-PAD-200,44,sw['sub'],'p_foot',p.GREY,'left') if sw.get('sub') else p.label(PAD,y,w-PAD-200,ROW,sw['text'],'p_body'))+
  p.image(tx,ty,130,58,p.MEDIA+'toggle_on.png',p.WHITE,'<visible>%s</visible>'%on)+
  p.image(tx,ty,130,58,p.MEDIA+'toggle_off.png',p.WHITE,'<visible>![%s]</visible>'%on)+'</control>')

def unwrap(item):
 """A page's item: a switch (dict), ('value', R) or ('radio', R, condition that it is the chosen one)."""
 if isinstance(item,dict):return 'switch',item,''
 if item[0]=='radio':return 'radio',item[1],item[2]
 return 'value',item[1],''
def page_rows(page):return [unwrap(r)[1] for _,rows,_ in page for r in rows]
def row_id(r):return r['id'] if isinstance(r,dict) else r[0]

def switch_list(p,page,first_up=9001,top=''):
 """A page of grouped switches, value rows (Hide Controls After) and choices (View Types)."""
 ids=[(row_id(r),'') for r in page_rows(page)];moves=nav(ids)
 moves[ids[0][0]]=([('',first_up)],moves[ids[0][0]][1])
 w=p.WIDTH-2*p.SIDE;body=top
 for title,rows,note in page:
  inner=''
  for i,item in enumerate(rows):
   kind,r,cond=unwrap(item)
   if kind=='switch':inner+=switch_row(p,r,i*ROW,i==0,moves[r['id']],w)
   else:
    inner+=row_xml(p,r,i*ROW,i==0,moves[r[0]],w,check=cond)
    if r[0]==9531:inner+=p.label(w-PAD-34-420,i*ROW,400,ROW,'Never','p_body',p.GREY,'right','<visible>String.IsEmpty(%s)</visible>'%OSD_TIMEOUT)
  h=ROW*len(rows)
  body+=((section(p,title) if title else spacer(20))+'<control type="group"><width>%d</width><height>%d</height>'%(p.WIDTH,h)+
         p.surface(p.SIDE,0,w,h,'group.png',p.SURFACE,RADIUS)+'<control type="group"><left>%d</left>%s</control></control>'%(p.SIDE,inner)+
         (footer(p,note,130) if note else spacer(20))+spacer(GAP-30))
 return body+spacer(160)

def badges_preview(p):
 """Mockup 08: three posters showing the badges that are on (a watched film, a show part-way through, one in progress)."""
 w,h=220,330;gap=40;left=(p.WIDTH-3*w-2*gap)//2;xml=''
 for n,(badge,glyph,color) in enumerate((('Indicator.DisableWatched','circle-check.png',p.GREEN if hasattr(p,'GREEN') else GREEN),
                                        ('Indicator.DisableEpisodes','',''),('Indicator.DisableProgress','',''))):
  x=left+n*(w+gap);xml+=p.surface(x,0,w,h,'tile100.png','FF2C2C2E',28)
  on='!Skin.HasSetting(%s)'%badge
  if glyph:xml+=('<control type="group"><left>%d</left><top>12</top><visible>%s</visible>'%(x+w-62,on)+
                 p.image(0,0,50,50,p.MEDIA+'avatar_s.png','B3000000')+p.icon(9,9,32,glyph,color)+'</control>')
  elif n==1:xml+=('<control type="group"><left>%d</left><top>12</top><visible>%s</visible>'%(x+12,on)+
                  p.image(0,0,66,50,p.MEDIA+'pill_56.png','E60A84FF','',border=25)+p.label(0,0,66,50,'4','p_foot_b',p.WHITE,'center')+'</control>')
  else:xml+=(p.image(x+18,h-34,w-36,10,p.MEDIA+'pill_96.png','59FFFFFF','<visible>%s</visible>'%on,border=5)+
             p.image(x+18,h-34,(w-36)*3//5,10,p.MEDIA+'pill_96.png',p.WHITE,'<visible>%s</visible>'%on,border=5))
 return ('<control type="group"><width>%d</width><height>%d</height>%s</control>'%(p.WIDTH,h+30,xml)+
         footer(p,'A preview of the badges you have on.',90)+spacer(30))

# --- Setup card (owner-approved docs/design/setup-items-in-settings-mockups.html): what the phone still needs, under Master user ---
SETUP_V='Window(Home).Property(KodiIOS.SetupV)'
SETUP_NONE='String.IsEmpty(%s)'%SETUP_V
SETUP_VARIANTS=[(n,note) for n in range(1,5) for note in (False,True)]
SETUP_HEAD=100;SETUP_ROW=170;SETUP_NOTE=80
SETUP_KINDS=(('red',RED,'26FF453A',196),('yellow',YELLOW,'26FFD60A',270),('grey','FF8E8E93','1FEBEBF5',196),('green',GREEN,'2630D158',160))   # snug around the tag text, so the line beside it has room
def setup_id(v,k):return 9810+v*10+k
def setup_cond(v):
 n,note=SETUP_VARIANTS[v];return 'String.IsEqual(%s,%d%s)'%(SETUP_V,n,'n' if note else '')
def setup_card(p,v):
 """One setup card (count and DONE note fixed by the variant); every text comes from the KodiIOS.Setup.* window properties."""
 n,note=SETUP_VARIANTS[v];w=p.WIDTH-2*p.SIDE;h=SETUP_HEAD+SETUP_ROW*n+(SETUP_NOTE if note else 0)
 P=lambda k,key='':'$INFO[Window(Home).Property(KodiIOS.Setup%s)]'%(('.%d.%s'%(key,k)) if key else k)
 outline={'red':'59FF453A','yellow':'66FFD60A','green':'5930D158'}
 xml=''.join(p.surface(p.SIDE-3,-3,w+6,h+6,'group.png',color,RADIUS+3,'<visible>String.IsEqual(Window(Home).Property(KodiIOS.SetupKind),%s)</visible>'%kind) for kind,color in outline.items())
 xml+=p.surface(p.SIDE,0,w,h,'group.png',p.SURFACE,RADIUS)
 xml+=p.label(p.SIDE+PAD,18,w-2*PAD-300,64,P('Head'),'p_foot_b',p.WHITE)+p.label(p.SIDE+w-PAD-400,18,400,64,P('Left'),'p_foot',p.GREY,'right')
 rows=''
 for k in range(1,n+1):
  y=SETUP_HEAD+(k-1)*SETUP_ROW;rid=setup_id(v,k);x=TEXT_X
  rows+=('<control type="button" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height><label></label>%s%s%s</control>'
         %(rid,y,w,SETUP_ROW,highlight(p,w,SETUP_ROW),clicks(p,'RunScript(service.kodi.ios.bootstrap,setup_open,%d)'%k),'@NAV%d@'%rid))
  rows+=p.image(PAD,y,w-PAD,2,p.MEDIA+'white.png',p.SEP)
  brand='String.StartsWith(Window(Home).Property(KodiIOS.Setup.%d.icon),brand_)'%k
  ty=y+(SETUP_ROW-TILE)//2
  rows+=p.image(PAD,ty,TILE,TILE,p.MEDIA+P('icon',k),'FFFFFFFF','<visible>%s</visible>'%brand)   # Drive and Trakt: a full-colour logo tile
  rows+=p.surface(PAD,ty,TILE,TILE,'tile84.png',P('tint',k),24,'<visible>!%s</visible>'%brand)+p.icon(PAD+(TILE-GLYPH)//2,ty+(TILE-GLYPH)//2,GLYPH,p.ICONS+P('icon',k),p.WHITE,'<visible>!%s</visible>'%brand)
  rows+=p.label(x,y+26,w-x-340,56,P('name',k),'p_body')
  rows+=p.label(x,y+84,w-x-340,50,P('sub',k),'p_cap',p.GREY,'left')
  rows+=p.label(w-PAD-60,y+(SETUP_ROW-60)//2,60,60,'›','p_body',p.GREY,'right','<visible>String.IsEqual(Window(Home).Property(KodiIOS.Setup.%d.kind),grey)</visible>'%k)   # a plain row: just the arrow, no OPTIONAL pill
  for kind,fg,bg,pw in SETUP_KINDS:
   if kind=='grey':continue
   rows+=('<control type="group"><left>%d</left><top>%d</top><visible>String.IsEqual(Window(Home).Property(KodiIOS.Setup.%d.kind),%s)</visible>'%(w-PAD-pw,y+(SETUP_ROW-56)//2,k,kind)+
          p.surface(0,0,pw,56,'pill_56.png',bg,28)+p.label(0,0,pw,56,P('tag',k),'p_cap',fg,'center')+'</control>')
 if note:rows+=p.label(PAD,SETUP_HEAD+SETUP_ROW*n+8,w-2*PAD,60,'Done. This card hides itself in 5 seconds.','p_foot',p.GREY,'left')
 return ('<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>'%(p.WIDTH,h,setup_cond(v))+xml+
         '<control type="group"><left>%d</left>%s</control></control>'%(p.SIDE,rows))

def setup_moves(moves):
 """Navigation around the setup cards: 9101 goes down into the visible card, the row after the card goes up into its last row."""
 first=lambda v:setup_id(v,1);last=lambda v:setup_id(v,SETUP_VARIANTS[v][0])
 def only_none(entries):return [(' + '.join(c for c in (cond,SETUP_NONE) if c),t) for cond,t in entries]
 moves[9101]=(moves[9101][0],[(setup_cond(v),first(v)) for v in range(len(SETUP_VARIANTS))]+only_none(moves[9101][1]))
 moves[9102]=([(setup_cond(v),last(v)) for v in range(len(SETUP_VARIANTS))]+only_none(moves[9102][0]),moves[9102][1])
 moves[9111]=([(UPDATES,9102)]+[('![%s] + %s'%(UPDATES,setup_cond(v)),last(v)) for v in range(len(SETUP_VARIANTS))]+[('![%s] + %s'%(UPDATES,SETUP_NONE),9101)],moves[9111][1])
 for v in range(len(SETUP_VARIANTS)):
  n=SETUP_VARIANTS[v][0]
  for k in range(1,n+1):
   moves[setup_id(v,k)]=([('',setup_id(v,k-1) if k>1 else 9101)],[('',setup_id(v,k+1))] if k<n else [(UPDATES,9102),('![%s]'%UPDATES,9111)])
 return moves

def setup_cards(p,moves):
 """All the variants, followed by the gap they need (only the visible one takes room)."""
 out=''
 for v in range(len(SETUP_VARIANTS)):
  xml=setup_card(p,v)
  n=SETUP_VARIANTS[v][0]
  for k in range(1,n+1):
   rid=setup_id(v,k);up,down=moves[rid]
   xml=xml.replace('@NAV%d@'%rid,nav_xml(p,(up,down)))
  out+=spacer(40,setup_cond(v))+xml
 return out

def root_ids():
 ids=[(9100,''),(9101,''),(9102,UPDATES)]
 for group in ROOT:ids+=[(r[0],'') for r in group]
 return ids

def custom_ids():
 return [(r[0],'') for _,rows,_ in CUSTOM for r in rows]

def root_list(p):
 moves=setup_moves(nav(root_ids()))
 body=search_field(p,moves[9100])+spacer(40)+profile_card(p,moves[9101])+setup_cards(p,moves)+spacer(40,UPDATES)+updates_banner(p,moves)+spacer(GAP)
 for n,group in enumerate(ROOT):body+=(section(p,ROOT_HEADINGS[n]) if n in ROOT_HEADINGS else '')+card(p,group,moves)+spacer(GAP)
 body+=('<control type="group"><width>%d</width><height>120</height>'%p.WIDTH+
        p.label(p.SIDE,0,p.WIDTH-2*p.SIDE,60,'Kodi $INFO[System.BuildVersionShort]$INFO[Window(Home).Property(KodiIOS.Build), (build ,)]'
                '  ·  $INFO[System.AddonTitle(%s)] $INFO[System.AddonVersion(%s)]'%(FUSE,FUSE),
                'p_foot',p.GREY,'center')+'</control>')
 return body+spacer(160)

def custom_list(p):
 moves=nav(custom_ids());body=''
 for title,rows,note in CUSTOM:
  body+=(section(p,title) if title else '')+card(p,rows,moves)+(footer(p,note) if note else spacer(20))+spacer(GAP-30)
 return body+spacer(160)

REIMAGINED_FIRST=9701
def reimagined_groups(windows=False):
 """Settings rows; keep existing control IDs stable for their Back targets."""
 import reimagined_settings as rs
 out=[];n=REIMAGINED_FIRST
 for heading,keys in rs.rows('win' if windows else 'phone'):
  items=[]
  for key in keys:
   items.append((n,key));n+=1
  out.append((heading,items))
 return out

def reimagined_rows_of(items):
 import reimagined_settings as rs
 return [R(n,t(rs.label(key)),REIMAGINED_ACTION[key],rs.ITEMS[key][2],rs.ITEMS[key][3],t('Coming soon') if key in rs.PHONE_SOON else rs.VALUE%key if key in rs.PHONE_VALUE_KEYS else t(rs.VALUE_LABEL.get(key,''))) for n,key in items]

def reimagined_list(p):
 """Reimagined settings (board reimagined-settings-mockups.html, Option A): Watching, Library & storage, App, Help; values on the right are live (reimagined_values.py)."""
 groups=reimagined_groups();moves=nav([(n,'') for _,items in groups for n,_ in items]);body=''
 import reimagined_settings as rs
 for heading,items in groups:
  lines={n:t(rs.PHONE_LINES.get(key,rs.ITEMS[key][1])) for n,key in items}
  body+=section(p,t(heading))+card(p,reimagined_rows_of(items),moves,height=ROW2,lines=lines)+spacer(GAP-30)
 return body+spacer(160)

def reimagined_entries(windows=False):
 """[(label, 'Reimagined settings › group', action)] for the search: every row of the page in its new place."""
 import reimagined_settings as rs,settings_find
 out=[]
 for heading,keys in rs.rows('win' if windows else 'phone'):
  for key in keys:
   where,action=settings_find.crumb(t(rs.TITLE),t(heading)),rs.WINDOWS_ACTION[key] if windows else REIMAGINED_ACTION[key]
   out.append((t(rs.label(key,'win' if windows else 'phone')),where,action))
   if windows:out+=[(t(name),where,action) for name in rs.FOUND_AS.get(key,())]   # Windows 1.2 board 12: 'Import favourites list' is found as Favourites too
 return out

def library_list(p):
 moves=nav([(r[0],'') for _,rows,_ in LIBRARY for r in rows]);body=''
 moves[9453]=([('',9001)],moves[9453][1])   # ISSUE-329: Movies is the first row
 for title,rows,note in LIBRARY:
  body+=section(p,title)+card(p,rows,moves)+footer(p,note,130)+spacer(GAP-30)
 return body+spacer(160)

# Settings home: the header sits lower so the back circle and title clear the status bar like Search's band
# (SEARCH_BAND, 60 pt) and the large titles of Library and Search (top 40-46); the list starts under it.
SETTINGS_Y=76;SETTINGS_TOP=340
def header(p,back_actions,titles,y=36,down='<ondown>9300</ondown>'):
 """Glass back button and centred title over a black bar (the page scrolls under it)."""
 bar=p.image(0,0,p.WIDTH,y+154,p.MEDIA+'white.png',p.BG)+p.image(0,y+154,p.WIDTH,60,p.MEDIA+'fade_down.png')
 back=p.nav_button(9001,p.SIDE,y,'chevron-left.png',back_actions,down)
 names=''.join(p.label(260,y,p.WIDTH-520,108,t,'p_h3',p.WHITE,'center','<visible>%s</visible>'%c if c else '') for t,c in titles)
 root=next((cond for text,cond in titles if text=='Settings'),None)
 if root is not None:
  regular=' + '.join('![%s]'%root for _ in [0])
  large=p.image(0,0,p.WIDTH,320,p.MEDIA+'white.png',p.BG)+p.label(p.SIDE,200,p.WIDTH-2*p.SIDE,140,'Settings','p_title')
  return '<control type="group"><visible>%s</visible>%s</control><control type="group"><visible>%s</visible>%s</control>'%(root,large,regular,bar+names)+back
 return bar+names+back

BACK_KEY=9003   # a button nobody sees: the Back key gives it the focus, and it does what the arrow does
def back_key(p,back):
 """(what every row and the arrow get, the button) - a phone's Back key goes one page up, as the arrow. '' on the PC.
 Kodi takes Back as handled only when the focus goes to another control. With commands alone it runs them, asks the list around, runs them again and leaves Settings as well.
 Kodi asks only the control with the focus: a list or a group never answers Back, so each row has it (a first-page row too: it keeps the focus while the page it opened comes in).
 So <onback> names a button, and that button's <onfocus> has the arrow's commands. The first page names none: Kodi leaves Settings, as before.
 The animation shows nothing; with one, Kodi runs <onfocus> a picture later. Without it, the commands' own SetFocus comes too early and the focus stays on this button.
 A second Back inside that one picture finds this button with the focus: it goes up one page then, and to the arrow, so two presses at once never leave Settings."""
 if p.ON_PC:return '',''
 from xml.sax.saxutils import escape
 does=''.join('<%s condition="%s">%s</%s>'%(tag,escape(c,{'"':'&quot;'}),escape(a),tag) for tag in ('onfocus','onback') for c,a in back if c!=ON_ROOT)+'<onback>9001</onback>'
 return ('<onback condition="!%s">%d</onback>'%(ON_ROOT,BACK_KEY),
  '<control type="button" id="%d"><left>-10</left><top>-10</top><width>1</width><height>1</height><texturefocus /><texturenofocus /><label></label>'
  '<animation effect="fade" start="100" end="100" time="0">Focus</animation>%s</control>'%(BACK_KEY,does))

def settings_window(p,original):
 """portrait/Settings.xml. Keeps Fuse's window attributes and onload helpers; opens on the home page when entered
 from Home (coming back from a category keeps the page you left)."""
 lst=lambda id,cond,body,top:('<control type="grouplist" id="%d"><left>0</left><top>%d</top><width>%d</width><bottom>0</bottom>'
  '<orientation>vertical</orientation><itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords><visible>%s</visible>%s</control>')%(id,top,p.WIDTH,cond,rows(body))
 back=[(ON_CUSTOM,'ClearProperty(Settings.Page,%s)'%WINDOW),(ON_CUSTOM,'SetFocus(9113)'),
       (ON_REIMAGINED,'ClearProperty(Settings.Page,%s)'%WINDOW),(ON_REIMAGINED,'SetFocus(9119)'),
       (ON_LIBRARY,'SetProperty(Settings.Page,reimagined,%s)'%WINDOW),(ON_LIBRARY,'SetFocus(9709)'),
       # A Customisation page goes back to Customisation (its rows' values counted again).
       # Kodi checks every condition first and then runs the actions in order, so the page changes before the focus.
       (ON_CUSTOMSUB,'SetProperty(Settings.Page,custom,%s)'%WINDOW),(ON_STREAM,'SetProperty(Settings.Page,reimagined,%s)'%WINDOW)]+[(c,'SetFocus(%d)'%row) for _,c,_,row,_ in SUBPAGES]+[
       (ON_CUSTOMSUB,COUNTS),(ON_ROOT,'Action(Back)')]
 key,key_button=back_key(p,back)
 rows=lambda body:re.sub(r'<control type="(?:button|togglebutton|radiobutton)"[^>]*>',lambda m:m.group(0)+key,body)
 body=('<controls>'+p.backdrop()+lst(9300,ON_ROOT,root_list(p),SETTINGS_TOP)+lst(9310,ON_CUSTOM,custom_list(p),SETTINGS_TOP)+
       lst(9320,ON_LIBRARY,library_list(p),SETTINGS_TOP)+lst(9390,ON_REIMAGINED,reimagined_list(p),SETTINGS_TOP)+
       lst(9330,ON_BADGES,switch_list(p,BADGES,top=badges_preview(p)),SETTINGS_TOP)+lst(9340,ON_OSD,switch_list(p,OSD),SETTINGS_TOP)+
       lst(9350,ON_TABS,when(switch_list(p,tab_page(True,p.SPORTS_TAB)),HAS_LIVE)+when(switch_list(p,tab_page(False,p.SPORTS_TAB)),'!'+HAS_LIVE),SETTINGS_TOP)+lst(9360,ON_INFO,switch_list(p,INFO),SETTINGS_TOP)+
       lst(9370,ON_VIEWS,switch_list(p,VIEWS),SETTINGS_TOP)+lst(9380,ON_STREAM,switch_list(p,STREAM),SETTINGS_TOP)+
       header(p,back,[('Settings',ON_ROOT),('Customisation',ON_CUSTOM),('Library',ON_LIBRARY),('Reimagined settings',ON_REIMAGINED)]+[(t,c) for _,c,_,_,t in SUBPAGES],SETTINGS_Y,
              '<ondown condition="%s">9300</ondown><ondown condition="%s">9401</ondown><ondown condition="%s">9453</ondown><ondown condition="%s">9701</ondown>'%(ON_ROOT,ON_CUSTOM,ON_LIBRARY,ON_REIMAGINED)+
              ''.join('<ondown condition="%s">%d</ondown>'%(c,f) for _,c,f,_,_ in SUBPAGES)+key)+key_button+'</controls>')
 extra=('<onload condition="Window.Previous(home)">ClearProperty(Settings.Page,%s)</onload>'%WINDOW+
        '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation>')
 # Back from a category opened on the Customisation page: the home rows are hidden, so focus that page instead.
 extra+='<onload condition="%s">SetFocus(9401)</onload>'%ON_CUSTOM
 extra+='<onload condition="%s">SetFocus(9453)</onload>'%ON_LIBRARY
 extra+='<onload condition="%s">SetFocus(9701)</onload>'%ON_REIMAGINED
 extra+='<onload>RunScript(service.kodi.ios.bootstrap,reimagined_values)</onload>'
 extra+='<onload condition="%s">%s</onload>'%(ON_CUSTOM,COUNTS)
 extra+=''.join('<onload condition="%s">SetFocus(%d)</onload>'%(c,f) for _,c,f,_,_ in SUBPAGES)
 extra+='<onload condition="%s">%s</onload>'%(ON_TABS,COUNTS)   # back from a tab's rows: its count again
 return p.window(original,body,'9101',extra)

# --- Search Settings (owner-approved mockup, docs/design/settings-pages-mockups.html, board 11) ---
SEARCH_FIELD=9161;SEARCH_LIST=9160;SEARCH_CARD=8   # property rows: 1..7 draw a card that size; 8 means eight or more
def search_window(p):
 """portrait/IOSSettingsSearch.xml for settings_search.py: Back (9001) and the title, the field (9161, a Kodi edit control
 so iOS opens its keyboard), the matches as a grouped list (9160) on a card that grows with them, and "No settings match"
 (property empty). The page's properties: rows (how many matches the card shows) and empty ('1' when nothing matches)."""
 # field_y: the iPhone's own search field (glassbar kodi_search_context, 116.5-182.5 pt under the safe area) sits here;
 # the Kodi edit control below is only drawn without it (property native empty).
 w=p.WIDTH-2*p.SIDE;field_y=340;field_h=124;list_y=field_y+field_h+40;room=p.HEIGHT-list_y
 kodi_field='<visible>String.IsEmpty(Window().Property(native))</visible>'
 field=('<control type="edit" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>'
        '<font>p_body</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><hinttext>Search</hinttext><label></label>'
        '<align>left</align><aligny>center</aligny><textoffsetx>100</textoffsetx>'
        '<texturefocus border="62" colordiffuse="FF3A3A3C">%spill_124.png</texturefocus>'
        '<texturenofocus border="62" colordiffuse="%s">%spill_124.png</texturenofocus>'
        '<onup>9001</onup><ondown>%d</ondown>'+kodi_field+'</control>')%(SEARCH_FIELD,p.SIDE,field_y,w,field_h,p.WHITE,p.WHITE,p.MEDIA,p.SURFACE,p.MEDIA,SEARCH_LIST)
 card=''.join('<control type="group"><visible>String.IsEqual(Window().Property(rows),%d)</visible>%s</control>'
              %(k,p.surface(p.SIDE,0,w,k*ROW2,'group.png',p.SURFACE,RADIUS)) for k in range(1,SEARCH_CARD))
 card+=('<control type="group"><visible>String.IsEqual(Window().Property(rows),%d)</visible>%s</control>'
        %(SEARCH_CARD,p.surface(p.SIDE,0,w,room,'group.png',p.SURFACE,RADIUS)))
 def item(focus):
  # Label and breadcrumb come from ListItem: the label carries [B] around the typed part.
  tag='focusedlayout' if focus else 'itemlayout'
  return ('<%s width="%d" height="%d">'%(tag,w,ROW2)+(p.image(0,0,w,ROW2,p.MEDIA+'white.png','18FFFFFF') if focus else '')+
          p.image(PAD,0,w-PAD,2,p.MEDIA+'white.png',p.SEP,'<visible>!String.IsEqual(ListItem.Property(first),1)</visible>')+
          p.label(PAD,22,w-2*PAD-110,90,'$INFO[ListItem.Label]','p_body',p.WHITE,'left','<scroll>false</scroll>')+
          p.label(PAD,94,w-2*PAD-110,60,'$INFO[ListItem.Label2]','p_foot',p.GREY,'left','<scroll>false</scroll>')+
          p.icon(w-PAD-34,(ROW2-34)//2,34,'chevron-right.png',p.GREY)+'</%s>'%tag)
 results=('<control type="list" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>'
          '<orientation>vertical</orientation><itemgap>0</itemgap><onup condition="!String.IsEmpty(Window().Property(native))">9001</onup>'
          '<onup>%d</onup>'
          '<scrolltime tween="cubic" easing="out">160</scrolltime>%s%s</control>')%(SEARCH_LIST,p.SIDE,list_y,w,room,SEARCH_FIELD,item(False),item(True))
 empty=('<control type="group"><visible>!String.IsEmpty(Window().Property(empty))</visible>'+
        p.label(p.SIDE,list_y+60,w,110,'No settings match','p_h3',p.WHITE,'center')+
        p.label(p.SIDE+PAD,list_y+180,w-2*PAD,120,'Try a shorter word or check the spelling.','p_foot',p.GREY,'center',
                '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>')+'</control>')
 body=('<controls>'+p.backdrop()+
       '<control type="group"><left>0</left><top>%d</top><width>%d</width><height>%d</height>%s</control>'%(list_y,p.WIDTH,room,card)+
       results+empty+field+
       p.icon(p.SIDE+36,field_y+(field_h-44)//2,44,'magnifying-glass.png',p.GREY,kodi_field)+
       header(p,[('','Close')],[('Search Settings','')],36,'<ondown condition="!String.IsEmpty(Window().Property(native))">%d</ondown><ondown>%d</ondown>'%(SEARCH_LIST,SEARCH_FIELD))+'</controls>')
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
         '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation>%s</window>\n')%(p.MARKER,SEARCH_FIELD,body)

def account_row(p,n,y,first,moves,w):
 P=lambda k:'$INFO[Window().Property(acct.%d.%s)]'%(n,k)
 signed='!String.IsEmpty(Window().Property(acct.%d.signed))'%n
 attention='!String.IsEmpty(Window().Property(acct.%d.attention))'%n   # signed in once, but needs the person again (Google Drive after Google refused the saved sign-in): yellow
 button='!String.IsEmpty(Window().Property(acct.%d.button))'%n
 h=ROW2;tile=100;right=w-PAD
 watch=accounts.SERVICES[n-1]['section']==accounts.WATCH      # Watch history is one at a time: a switch on each signed-in service (acct.N.pill 'on' | 'off', '' when not signed in)
 pill='!String.IsEmpty(Window().Property(acct.%d.pill))'%n;nopill='String.IsEmpty(Window().Property(acct.%d.pill))'%n
 xml=('<control type="button" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height><label></label>%s%s%s</control>'
      %(9600+n,y,w,h,highlight(p,w,h),nav_xml(p,moves),'<onright condition="%s">%d</onright>'%(pill,PILL_BASE+n) if watch else ''))
 if not first:xml+=p.image(PAD+tile+38,y,w-PAD-tile-38,2,p.MEDIA+'white.png',p.SEP)
 x=PAD+tile+38
 letter=accounts.SERVICES[n-1].get('letter','')
 mark=(p.label(PAD,y+(h-tile)//2,tile,tile,'[B]%s[/B]'%letter,'p_h3','FF000000','center','<scroll>false</scroll>') if letter else p.icon(PAD+15,y+(h-70)//2,70,icon_path(p,P('icon')),p.WHITE))
 logo=accounts.SERVICES[n-1].get('logo','')
 xml+=((p.image(PAD,y+(h-tile)//2,tile,tile,p.MEDIA+logo) if logo else p.surface(PAD,y+(h-tile)//2,tile,tile,'tile100.png',P('tint'),28)+mark)+
       p.label(x,y+24,w-x-300,64,P('name'),'p_body')+
       p.image(x,y+106,22,22,p.MEDIA+'dot.png',GREEN,'<visible>%s</visible>'%signed)+
       p.label(x+34,y+88,w-x-334,56,P('text'),'p_foot',GREEN,'left','<visible>%s</visible>'%signed)+
       p.image(x,y+106,22,22,p.MEDIA+'dot.png',YELLOW,'<visible>%s</visible>'%attention)+
       p.label(x+34,y+88,w-x-334,56,P('text'),'p_foot',YELLOW,'left','<visible>%s</visible>'%attention)+
       p.label(x,y+88,w-x-300,56,P('text'),'p_foot',p.GREY,'left','<visible>![%s | %s]</visible>'%(signed,attention))+
       p.icon(right-34,y+(h-34)//2,34,'chevron-right.png',p.DIM,'<visible>[%s | %s]%s</visible>'%(signed,attention,' + '+nopill if watch else ''))+
       '<control type="group"><left>%d</left><top>%d</top><visible>%s</visible>'%(right-230,y+(h-72)//2,button)+
       p.surface(0,0,230,72,'pill_72.png',BLUE,36)+p.label(0,0,230,72,P('button'),'p_foot_b',p.WHITE,'center')+'</control>')
 if watch:
  is_=lambda v:'String.IsEqual(Window().Property(acct.%d.pill),%s)'%(n,v)
  xml+=(p.image(right-130,y+(h-58)//2,130,58,p.MEDIA+'toggle_on.png',p.WHITE,'<visible>%s</visible>'%is_('on'))+
        p.image(right-130,y+(h-58)//2,130,58,p.MEDIA+'toggle_off.png',p.WHITE,'<visible>%s</visible>'%is_('off'))+
        '<control type="button" id="%d"><left>%d</left><top>%d</top><width>240</width><height>%d</height><label></label><visible>%s</visible>%s'
        '<texturefocus border="44" colordiffuse="1FFFFFFF">%shl.png</texturefocus><texturenofocus /><onleft>%d</onleft></control>'
        %(PILL_BASE+n,w-240,y,h,pill,nav_xml(p,moves),p.MEDIA,9600+n))
 return xml

def icon_path(p,prop):return p.ICONS+prop

PILL_BASE=9640      # a streaming service's pill switch is button 9640+n (debrid_choice)
ADD_SERVICE_ID,ADD_PLAYLIST_ID,PLAYLIST_BASE=9620,9630,9630      # Add a service, Add a playlist, playlist n is button 9630+n (1-3)
POS_TEXTURES=(('only','row_only.png'),('first','row_first.png'),('mid','white.png'),('last','row_last.png'))

def pos_back(p,w,key):
 """A row's background in a group whose visible rows change: rounded ends only for the first and last visible row (property pos.<key>), a hairline above the others."""
 S,M=p.SIDE,p.MEDIA;cond=lambda v:'String.IsEqual(Window().Property(pos.%s),%s)'%(key,v)
 out=''.join(p.image(S,0,w,ROW2,M+tex,p.SURFACE,'<visible>%s</visible>'%cond(v),border=43 if v!='mid' else '') for v,tex in POS_TEXTURES)
 return out+p.image(S+PAD+TILE+38,0,w-PAD-TILE-38,2,M+'white.png',p.SEP,'<visible>%s | %s</visible>'%(cond('mid'),cond('last')))

def action_row(p,button,w,key,title,moves,cond,tint='FF2C2C2E'):
 """"Add a service" / "Add a playlist": a grey tile with a plus, a blue title and a chevron (mockup boards 1-2)."""
 x=PAD+TILE+38;tile=100
 inner=(pos_back(p,w,key)+'<control type="group"><left>%d</left>'%p.SIDE+
        '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>%s%s</control>'%(button,w,ROW2,highlight(p,w,ROW2),nav_xml(p,moves))+
        p.surface(PAD,(ROW2-tile)//2,tile,tile,'tile100.png',tint,28)+p.icon(PAD+15,(ROW2-70)//2,70,'plus.png',p.ACCENT)+
        p.label(x,0,w-x-90,ROW2,title,'p_body',p.ACCENT)+p.icon(w-PAD-34,(ROW2-34)//2,34,'chevron-right.png',p.DIM)+'</control>')
 return '<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>%s</control>'%(p.WIDTH,ROW2,cond,inner)

def playlist_row(p,n,w,moves):
 x=PAD+TILE+38;tile=100;P=lambda k:'$INFO[Window().Property(src.%d.%s)]'%(n,k)
 key='src.%d'%n
 inner=(pos_back(p,w,key)+'<control type="group"><left>%d</left>'%p.SIDE+
        '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>%s%s</control>'%(PLAYLIST_BASE+n,w,ROW2,highlight(p,w,ROW2),nav_xml(p,moves))+
        p.surface(PAD,(ROW2-tile)//2,tile,tile,'tile100.png','FF8E5BE8',28)+p.icon(PAD+15,(ROW2-70)//2,70,'tower-broadcast.png',p.WHITE)+
        p.label(x,24,w-x-300,64,P('name'),'p_body')+p.label(x,88,w-x-300,56,P('sub'),'p_foot',p.GREY)+
        p.label(w-PAD-330,0,260,ROW2,'Ready','p_foot',GREEN,'right')+p.icon(w-PAD-34,(ROW2-34)//2,34,'chevron-right.png',p.DIM)+'</control>')
 return '<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>%s</control>'%(p.WIDTH,ROW2,'!String.IsEmpty(Window().Property(src.%d.name))'%n,inner)

def stream_row(p,n,w,moves):
 """One signed-in streaming service (AllDebrid, TorBox) as the owner-approved mockup docs/design/debrid-choice-mockups.html draws it. One service: tile, name, "In use",
 "Signed in" (green) and a chevron. Two: a pill switch on the right (acct.N.pill = on | off | dim; a dim row is greyed out) with a line under the name (acct.N.sub).
 "Sign in required" (yellow) keeps the old look. The row opens the service's settings; the pill (button 9640+n) is the switch. Its background follows the group (pos.acct.N)."""
 P=lambda k:'$INFO[Window().Property(acct.%d.%s)]'%(n,k)
 sg='!String.IsEmpty(Window().Property(acct.%d.signed))'%n;at='!String.IsEmpty(Window().Property(acct.%d.attention))'%n
 pill='!String.IsEmpty(Window().Property(acct.%d.pill))'%n;nopill='String.IsEmpty(Window().Property(acct.%d.pill))'%n
 sub='!String.IsEmpty(Window().Property(acct.%d.sub))'%n;nosub='String.IsEmpty(Window().Property(acct.%d.sub))'%n
 is_=lambda v:'String.IsEqual(Window().Property(acct.%d.pill),%s)'%(n,v)
 shown='[%s | %s]'%(sg,at);tile=100;x=PAD+tile+38
 dim='<animation effect="fade" start="100" end="38" time="0" condition="!String.IsEmpty(Window().Property(acct.%d.dim))">Conditional</animation>'%n
 right=nav_xml(p,moves)+'<onright condition="%s">%d</onright>'%(pill,PILL_BASE+n)
 content=('<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>%s%s</control>'%(9600+n,w,ROW2,highlight(p,w,ROW2),right)+
          '<control type="group">'+dim+
          p.surface(PAD,(ROW2-tile)//2,tile,tile,'tile100.png',P('tint'),28)+p.icon(PAD+15,(ROW2-70)//2,70,icon_path(p,P('icon')),p.WHITE)+
          p.label(x,0,w-x-380,ROW2,P('name'),'p_body',p.WHITE,'left','<visible>%s</visible>'%nosub)+
          p.label(x,24,w-x-260,64,P('name'),'p_body',p.WHITE,'left','<visible>%s</visible>'%sub)+
          p.label(x,88,w-x-260,56,P('sub'),'p_foot',p.GREY,'left','<visible>%s</visible>'%sub)+
          p.label(w-PAD-70-360,0,360,ROW2,'Signed in','p_foot',GREEN,'right','<visible>%s + %s</visible>'%(sg,nopill))+
          p.label(w-PAD-70-360,0,360,ROW2,'Sign in required','p_foot',YELLOW,'right','<visible>%s</visible>'%at)+
          p.icon(w-PAD-34,(ROW2-34)//2,34,'chevron-right.png',p.DIM,'<visible>%s</visible>'%nopill)+
          p.image(w-PAD-130,(ROW2-58)//2,130,58,p.MEDIA+'toggle_on.png',p.WHITE,'<visible>%s</visible>'%is_('on'))+
          p.image(w-PAD-130,(ROW2-58)//2,130,58,p.MEDIA+'toggle_off.png',p.WHITE,'<visible>%s | %s</visible>'%(is_('off'),is_('dim')))+'</control>'+
          '<control type="button" id="%d"><left>%d</left><top>0</top><width>240</width><height>%d</height><label></label><visible>%s</visible>%s'
          '<texturefocus border="44" colordiffuse="1FFFFFFF">%shl.png</texturefocus><texturenofocus /><onleft>%d</onleft></control>'
          %(PILL_BASE+n,w-240,ROW2,pill,nav_xml(p,moves),p.MEDIA,9600+n))
 inner=pos_back(p,w,'acct.%d'%n)+'<control type="group"><left>%d</left>%s</control>'%(p.SIDE,content)
 return '<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>%s</control>'%(p.WIDTH,ROW2,shown,inner)

DEBRID_TONES=(('ok',GREEN),('grey','FFEBEBF5'),('dim','99EBEBF5'))    # green In use, light grey Signed in, dim grey Not signed in
def tone_label(p,x,y,w,h,prop,align='right',font='p_foot_b'):
 """The word in window property `prop`, in the colour its tone property (<prop minus .status>.tone, or tone for the Accounts row) names."""
 base=prop.rsplit('.',1)[0]+'.tone'
 return ''.join(p.label(x,y,w,h,'$INFO[Window().Property(%s)]'%prop,font,color,align,'<visible>String.IsEqual(Window().Property(%s),%s)</visible><scroll>false</scroll>'%(base,tone))
                for tone,color in DEBRID_TONES)

def debrid_row(p,button,w,moves,cond):
 """The one Debrid services row of Accounts (owner-approved board docs/design/debrid-services-mockups.html, Windows 3a): a tile, the name, the grey line of the four services and, on the right,
 which one is in use ("Real-Debrid in use", "None in use" or "Not signed in") and a chevron. Properties debrid.line / debrid.status / debrid.tone."""
 x=PAD+TILE+38;tile=100
 inner=(pos_back(p,w,'add')+'<control type="group"><left>%d</left>'%p.SIDE+
        '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>%s%s</control>'%(button,w,ROW2,highlight(p,w,ROW2),nav_xml(p,moves))+
        p.surface(PAD,(ROW2-tile)//2,tile,tile,'tile100.png',BLUE,28)+p.icon(PAD+15,(ROW2-70)//2,70,'cloud-arrow-down.png',p.WHITE)+
        p.label(x,24,w-x-440,64,'Debrid services','p_body',p.WHITE)+
        tone_label(p,w-PAD-34-30-420,24,420,64,'debrid.status')+
        p.label(x,88,w-x-90,56,'$INFO[Window().Property(debrid.line)]','p_foot',p.GREY,'left','<scroll>false</scroll>')+
        p.icon(w-PAD-34,(ROW2-34)//2,34,'chevron-right.png',p.DIM)+'</control>')
 return '<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>%s</control>'%(p.WIDTH,ROW2,cond,inner)

DEBRID_BASE,DEBRID_SWITCH=9610,9640     # the Debrid services page: row n is button 9610+n, its switch 9640+n
def debrid_services_page(p):
 """portrait/IOSDebridServices.xml for debrid_choose_page.py (owner-approved board docs/design/debrid-services-mockups.html, screen 2, with the on/off switch of 2026-12-22): one full-width
 page, a row per service in a fixed order (AllDebrid, TorBox, Real-Debrid, Premiumize). Properties for service n (1-4): svc.n.name / sub / status / tone / tint / icon / switch (on | off | none)
 / signin (true when not signed in), and note. Buttons: 9611-9614 a row (Sign in, or the service's own sheet), 9641-9644 its switch, 9001 back."""
 w=p.WIDTH-2*p.SIDE;h=ROW2;tile=100;x=PAD+tile+38;P=lambda n,k:'$INFO[Window().Property(svc.%d.%s)]'%(n,k);S,M=p.SIDE,p.MEDIA
 ids=[DEBRID_BASE+n for n in range(1,5)];moves=nav([(i,'') for i in ids])
 def row(n):
  tex={1:'row_first.png',4:'row_last.png'}.get(n)
  back=p.image(S,0,w,h,M+tex,p.SURFACE,border=43) if tex else p.image(S,0,w,h,M+'white.png',p.SURFACE)
  sep=p.image(S+x,0,w-x,2,M+'white.png',p.SEP) if n>1 else ''
  has='!String.IsEmpty(Window().Property(svc.%d.switch))'%n;sw=lambda v:'String.IsEqual(Window().Property(svc.%d.switch),%s)'%(n,v)
  right=nav_xml(p,moves[DEBRID_BASE+n])+'<onright condition="%s">%d</onright>'%(has,DEBRID_SWITCH+n)
  return ('<control type="group"><width>%d</width><height>%d</height>'%(p.WIDTH,h)+back+sep+
          '<control type="group"><left>%d</left>'%S+
          '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>%s%s</control>'%(DEBRID_BASE+n,w,h,highlight(p,w,h),right)+
          p.surface(PAD,(h-tile)//2,tile,tile,'tile100.png',P(n,'tint'),28)+p.icon(PAD+15,(h-70)//2,70,icon_path(p,P(n,'icon')),p.WHITE)+
          p.label(x,24,w-x-330,64,P(n,'name'),'p_body',p.WHITE)+p.label(x,88,w-x-330,56,P(n,'sub'),'p_foot',p.GREY,'left','<scroll>false</scroll>')+
          p.image(PAD,(h-tile)//2,tile,tile,M+P(n,'logo'),p.WHITE,'<visible>!String.IsEmpty(Window().Property(svc.%d.logo))</visible>'%n)+
          tone_label(p,w-PAD-300,14,300,60,'svc.%d.status'%n)+
          p.label(w-PAD-300,86,300,64,'Sign in','p_foot_b',p.ACCENT,'right','<visible>!%s</visible>'%has)+
          p.image(w-PAD-130,96,130,58,M+'toggle_on.png',p.WHITE,'<visible>%s</visible>'%sw('on'))+
          p.image(w-PAD-130,96,130,58,M+'toggle_off.png',p.WHITE,'<visible>%s</visible>'%sw('off'))+'</control>'+
          '<control type="button" id="%d"><left>%d</left><top>%d</top><width>230</width><height>%d</height><label></label><visible>%s</visible>%s'
          '<texturefocus border="44" colordiffuse="1FFFFFFF">%shl.png</texturefocus><texturenofocus /><onleft>%d</onleft></control>'
          %(DEBRID_SWITCH+n,S+w-230,0,h,has,nav_xml(p,moves[DEBRID_BASE+n]),M,DEBRID_BASE+n)+'</control>')
 note=('<control type="group"><width>%d</width><height>200</height>'%p.WIDTH+
       p.label(S+PAD,10,w-2*PAD,180,'$INFO[Window().Property(note)]','p_foot',p.GREY,'left','<wrapmultiline>true</wrapmultiline><aligny>top</aligny><scroll>false</scroll>')+'</control>')
 body=section(p,'Services')+''.join(row(n) for n in range(1,5))+note+spacer(160)
 lst=('<control type="grouplist" id="9300"><left>0</left><top>200</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation>'
      '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords><onup>9001</onup>%s</control>')%(p.WIDTH,body)
 page='<controls>'+p.backdrop()+lst+header(p,[('','Close')],[('Debrid services','')],down='<ondown>%d</ondown>'%ids[0])+'</controls>'
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s -->\n<window><defaultcontrol always="true">%d</defaultcontrol>'
         '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>%s</window>\n')%(p.MARKER,ids[0],page)


ROUTE_PC,ROUTE_DRIVE,ROUTE_PM,ROUTE_SWITCH,ROUTE_FILMS,ROUTE_SHOWS,ROUTE_CHANGE=9611,9612,9613,9620,9621,9622,9651     # the Where downloads go page
def route_radio(p,x,y,n,size=48):
 """A radio button for place n (window property rt.n.radio = on | off; nothing when it is empty): a blue disc with a white dot, or a grey ring. They fade back while Advanced: per type is on (pt.dim)."""
 R=lambda v:'String.IsEqual(Window().Property(rt.%d.radio),%s)'%(n,v);inner=size*38//48;dot=size*18//48
 dim='<animation effect="fade" start="100" end="35" time="0" condition="!String.IsEmpty(Window().Property(pt.dim))">Conditional</animation>'
 return ('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height>%s'%(x,y,size,size,dim)+
         '<control type="group"><visible>%s</visible>'%R('on')+p.surface(0,0,size,size,'avatar_s.png',BLUE)+p.surface((size-dot)//2,(size-dot)//2,dot,dot,'avatar_s.png',p.WHITE)+'</control>'+
         '<control type="group"><visible>%s</visible>'%R('off')+p.surface(0,0,size,size,'avatar_s.png','FF636366')+p.surface((size-inner)//2,(size-inner)//2,inner,inner,'avatar_s.png',p.SURFACE)+'</control></control>')

def route_tile(p,x,y,n,tile,glyph,radius,tex):
 """The tile of place n: its ready-made logo (rt.n.logo, Google Drive's) when there is one, else a coloured square with a glyph."""
 logo='!String.IsEmpty(Window().Property(rt.%d.logo))'%n;P=lambda k:'$INFO[Window().Property(rt.%d.%s)]'%(n,k)
 return (p.surface(x,y,tile,tile,tex,P('tint'),radius,'<visible>!%s</visible>'%logo)+p.icon(x+(tile-glyph)//2,y+(tile-glyph)//2,glyph,icon_path(p,P('icon')),p.WHITE,'<visible>!%s</visible>'%logo)+
         p.image(x,y,tile,tile,p.MEDIA+P('logo'),p.WHITE,'<visible>%s</visible>'%logo))

def download_route_page(p):
 """portrait/IOSDownloadRoute.xml for download_route_page.py (owner-approved board docs/design/where-downloads-go-page-mockups.html, 2026-12-22): a row per place
 (This iPhone 9611 since 1.5, Google Drive 9612, Premiumize cloud 9613) with a tile, its folder and free space, and a radio button, or Sign in and the row greyed when it is not signed in; MORE: Advanced: per type
 (switch 9620), and with it on Films 9621 and TV shows 9622, each with its place. Properties: download_route_ui.py. Back is 9001."""
 w=p.WIDTH-2*p.SIDE;h=ROW2;tile=100;x=PAD+tile+38;P=lambda n,k:'$INFO[Window().Property(rt.%d.%s)]'%(n,k);S,M=p.SIDE,p.MEDIA
 more='String.IsEqual(Window().Property(pt.on),on)'
 ids=[(ROUTE_PC,''),(ROUTE_DRIVE,''),(ROUTE_PM,''),(ROUTE_SWITCH,''),(ROUTE_FILMS,more),(ROUTE_SHOWS,more)];moves=nav(ids)
 button=lambda rid,left=0,width=w:('<control type="button" id="%d"><left>%d</left><top>0</top><width>%d</width><height>%d</height><label></label>%s%s</control>'
                                  %(rid,left,width,h,highlight(p,w,h),nav_xml(p,moves[rid])))
 def place(n,rid,tex):
  dim='<animation effect="fade" start="100" end="45" time="0" condition="!String.IsEmpty(Window().Property(rt.%d.dim))">Conditional</animation>'%n
  sep=p.image(S+x,0,w-x,2,M+'white.png',p.SEP) if n>1 else ''
  return ('<control type="group"><width>%d</width><height>%d</height>'%(p.WIDTH,h)+p.image(S,0,w,h,M+tex,p.SURFACE,border=43)+sep+
          '<control type="group"><left>%d</left>'%S+button(rid)+                # the row and its Sign in stay at full strength; only the tile, the words and the radio step back
          '<control type="group">%s'%dim+route_tile(p,PAD,(h-tile)//2,n,tile,70,28,'tile100.png')+
          p.label(x,24,w-x-200,64,P(n,'name'),'p_body',p.WHITE,'left','<scroll>false</scroll>')+p.label(x,88,w-x-200,56,P(n,'sub'),'p_foot',p.GREY,'left','<scroll>false</scroll>')+
          route_radio(p,w-PAD-48,(h-48)//2,n)+'</control>'+
          p.label(w-PAD-220,0,220,h,'Sign in','p_foot_b',p.ACCENT,'right','<visible>!String.IsEmpty(Window().Property(rt.%d.dim))</visible><scroll>false</scroll>'%n)+'</control></control>')
 toggle=lambda v:'String.IsEqual(Window().Property(pt.on),%s)'%v
 def per_type():
  shape=(p.image(S,0,w,h,M+'row_first.png',p.SURFACE,'<visible>%s</visible>'%toggle('on'),border=43)+p.image(S,0,w,h,M+'row_only.png',p.SURFACE,'<visible>%s</visible>'%toggle('off'),border=43))
  return ('<control type="group"><width>%d</width><height>%d</height>'%(p.WIDTH,h)+shape+'<control type="group"><left>%d</left>'%S+button(ROUTE_SWITCH)+
          p.surface(PAD,(h-tile)//2,tile,tile,'tile100.png','FF636366',28)+p.icon(PAD+15,(h-70)//2,70,icon_path(p,'sliders.png'),p.WHITE)+
          p.label(x,24,w-x-200,64,'Advanced: per type','p_body',p.WHITE,'left','<scroll>false</scroll>')+p.label(x,88,w-x-200,56,'$INFO[Window().Property(pt.sub)]','p_foot',p.GREY,'left','<scroll>false</scroll>')+
          p.image(w-PAD-130,(h-58)//2,130,58,M+'toggle_on.png',p.WHITE,'<visible>%s</visible>'%toggle('on'))+p.image(w-PAD-130,(h-58)//2,130,58,M+'toggle_off.png',p.WHITE,'<visible>%s</visible>'%toggle('off'))+'</control></control>')
 def kind(rid,tex,name,prop):
  return ('<control type="group"><visible>%s</visible><width>%d</width><height>%d</height>'%(more,p.WIDTH,h)+p.image(S,0,w,h,M+tex,p.SURFACE,border=43)+p.image(S+x,0,w-x,2,M+'white.png',p.SEP)+
          '<control type="group"><left>%d</left>'%S+button(rid)+p.label(x,0,w-x-420,h,name,'p_body',p.WHITE,'left','<scroll>false</scroll>')+
          p.label(w-PAD-34-420,0,400,h,'$INFO[Window().Property(%s)]'%prop,'p_body',p.GREY,'right','<scroll>false</scroll>')+p.icon(w-PAD-34,(h-34)//2,34,'chevron-right.png',p.DIM)+'</control></control>')
 foot=('<control type="group"><width>%d</width><height>200</height>'%p.WIDTH+
       p.label(S+PAD,10,w-2*PAD,180,'$INFO[Window().Property(foot)]','p_foot',p.GREY,'left','<wrapmultiline>true</wrapmultiline><aligny>top</aligny><scroll>false</scroll>')+'</control>')
 body=(section(p,'NEW DOWNLOADS GO TO')+place(1,ROUTE_PC,'row_first.png')+place(2,ROUTE_DRIVE,'white.png')+place(3,ROUTE_PM,'row_last.png')+foot+section(p,'MORE')+per_type()+
       kind(ROUTE_FILMS,'white.png','Films','pt.films')+kind(ROUTE_SHOWS,'row_last.png','TV shows','pt.shows')+spacer(160))
 lst=('<control type="grouplist" id="9300"><left>0</left><top>200</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation>'
      '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords><onup>9001</onup>%s</control>')%(p.WIDTH,body)
 page='<controls>'+p.backdrop()+lst+header(p,[('','Close')],[('Where downloads go','')],down='<ondown>%d</ondown>'%ROUTE_PC)+'</controls>'
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s -->\n<window><defaultcontrol always="true">%d</defaultcontrol>'
         '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>%s</window>\n')%(p.MARKER,ROUTE_PC,page)


PREMIUMIZE_BASE=9610     # the Premiumize cloud page: row n is button 9610+n
def premiumize_cloud_page(p):
 """portrait/IOSPremiumizeCloud.xml for premiumize_cloud_page.py: a storage card (cloud tile, card.name, card.line in green, card.until in grey) over a grouped list of four rows, each one
 button 9611-9614 (tile, row.n.name / sub, then by row.n.kind: switch = toggle by row.n.on, chevron = row.n.value and a chevron, danger = the name in red). Back is 9001."""
 w=p.WIDTH-2*p.SIDE;h=ROW2;tile=100;x=PAD+tile+38;P=lambda n,k:'$INFO[Window().Property(row.%d.%s)]'%(n,k);S,M=p.SIDE,p.MEDIA
 ids=[PREMIUMIZE_BASE+n for n in range(1,5)];moves=nav([(i,'') for i in ids])
 kind=lambda n,v:'String.IsEqual(Window().Property(row.%d.kind),%s)'%(n,v)
 def row(n):
  tex={1:'row_first.png',4:'row_last.png'}.get(n)
  back=p.image(S,0,w,h,M+tex,p.SURFACE,border=43) if tex else p.image(S,0,w,h,M+'white.png',p.SURFACE)
  sep=p.image(S+x,0,w-x,2,M+'white.png',p.SEP) if n>1 else ''
  on=lambda v:'%s + String.IsEqual(Window().Property(row.%d.on),%s)'%(kind(n,'switch'),n,v)
  return ('<control type="group"><width>%d</width><height>%d</height>'%(p.WIDTH,h)+back+sep+
          '<control type="group"><left>%d</left>'%S+
          '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>%s%s</control>'%(PREMIUMIZE_BASE+n,w,h,highlight(p,w,h),nav_xml(p,moves[PREMIUMIZE_BASE+n]))+
          p.surface(PAD,(h-tile)//2,tile,tile,'tile100.png',P(n,'tint'),28)+p.icon(PAD+15,(h-70)//2,70,icon_path(p,P(n,'icon')),p.WHITE)+
          p.label(x,24,w-x-330,64,P(n,'name'),'p_body',p.WHITE,'left','<visible>!%s</visible>'%kind(n,'danger'))+
          p.label(x,24,w-x-330,64,P(n,'name'),'p_body',RED,'left','<visible>%s</visible>'%kind(n,'danger'))+
          p.label(x,88,w-x-330,56,P(n,'sub'),'p_foot',p.GREY,'left','<scroll>false</scroll>')+
          p.label(w-PAD-34-20-300,0,300,h,P(n,'value'),'p_foot',p.GREY,'right','<aligny>center</aligny><scroll>false</scroll><visible>%s</visible>'%kind(n,'chevron'))+
          p.icon(w-PAD-34,(h-34)//2,34,'chevron-right.png',p.DIM,'<visible>%s</visible>'%kind(n,'chevron'))+
          p.image(w-PAD-130,(h-58)//2,130,58,M+'toggle_on.png',p.WHITE,'<visible>%s</visible>'%on('on'))+
          p.image(w-PAD-130,(h-58)//2,130,58,M+'toggle_off.png',p.WHITE,'<visible>%s</visible>'%on('off'))+'</control></control>')
 ct=160;cx=PAD+ct+38;C=lambda k:'$INFO[Window().Property(card.%s)]'%k
 card=('<control type="group"><width>%d</width><height>%d</height>'%(p.WIDTH,ct+2*PAD)+p.image(S,0,w,ct+2*PAD,M+'white.png',p.SURFACE,border=43)+
       '<control type="group"><left>%d</left>'%S+p.surface(PAD,PAD,ct,ct,'tile100.png','FFFF375F',28)+p.icon(PAD+30,PAD+30,ct-60,icon_path(p,'cloud.png'),p.WHITE)+
       p.label(cx,PAD+6,w-cx-PAD,64,C('name'),'p_body',p.WHITE,'left','<scroll>false</scroll>')+
       p.label(cx,PAD+6+64,w-cx-PAD,48,C('line'),'p_foot',GREEN,'left','<scroll>false</scroll>')+
       p.label(cx,PAD+6+64+48,w-cx-PAD,48,C('until'),'p_foot',p.GREY,'left','<scroll>false</scroll>')+'</control></control>')
 body=card+spacer(40)+''.join(row(n) for n in range(1,5))+spacer(160)
 lst=('<control type="grouplist" id="9300"><left>0</left><top>200</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation>'
      '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords><onup>9001</onup>%s</control>')%(p.WIDTH,body)
 page='<controls>'+p.backdrop()+lst+header(p,[('','Close')],[('Premiumize cloud','')],down='<ondown>%d</ondown>'%ids[0])+'</controls>'
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s -->\n<window><defaultcontrol always="true">%d</defaultcontrol>'
         '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>%s</window>\n')%(p.MARKER,ids[0],page)


SIMKL_BASE=9610     # the Simkl page: row n is button 9610+n (1-4 the switches, 5 Sync now, 6 Sign out)
SIMKL_ROWS=7
SIMKL_TEX={1:'row_only.png',2:'row_first.png',5:'row_last.png',6:'row_first.png',7:'row_last.png'}
def simkl_page(p):
 """portrait/IOSSimkl.xml for simkl_page.py (owner-approved board docs/design/simkl-mockups.html, screen 3, 2026-12-22): an account card (S tile, card.name, card.line in green), a Watch history group with the
 Use Simkl switch (one service at a time: Trakt or Simkl), a SYNC group of four switches (dimmed while Simkl is paused) and a group of Sync now and Sign out. Row n is button 9611-9617 (tile, row.n.name / sub, then by row.n.kind: switch = toggle by row.n.on, chevron = a chevron, danger = the name in red). Back is 9001."""
 w=p.WIDTH-2*p.SIDE;h=ROW2;tile=100;x=PAD+tile+38;P=lambda n,k:'$INFO[Window().Property(row.%d.%s)]'%(n,k);S,M=p.SIDE,p.MEDIA
 ids=[SIMKL_BASE+n for n in range(1,SIMKL_ROWS+1)];moves=nav([(i,'') for i in ids])
 kind=lambda n,v:'String.IsEqual(Window().Property(row.%d.kind),%s)'%(n,v)
 def row(n):
  tex=SIMKL_TEX.get(n)
  back=p.image(S,0,w,h,M+tex,p.SURFACE,border=43) if tex else p.image(S,0,w,h,M+'white.png',p.SURFACE)
  sep=p.image(S+x,0,w-x,2,M+'white.png',p.SEP) if n not in (1,2,6) else ''
  dim='<animation effect="fade" start="100" end="38" time="0" condition="!String.IsEmpty(Window().Property(row.%d.dim))">Conditional</animation>'%n
  on=lambda v:'%s + String.IsEqual(Window().Property(row.%d.on),%s)'%(kind(n,'switch'),n,v)
  return ('<control type="group"><width>%d</width><height>%d</height>'%(p.WIDTH,h)+back+sep+
          '<control type="group"><left>%d</left>'%S+
          '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>%s%s</control>'%(SIMKL_BASE+n,w,h,highlight(p,w,h),nav_xml(p,moves[SIMKL_BASE+n]))+
          '<control type="group">'+dim+
          p.surface(PAD,(h-tile)//2,tile,tile,'tile100.png',P(n,'tint'),28)+p.icon(PAD+15,(h-70)//2,70,icon_path(p,P(n,'icon')),p.WHITE)+
          p.label(x,24,w-x-330,64,P(n,'name'),'p_body',p.WHITE,'left','<scroll>false</scroll><visible>!%s</visible>'%kind(n,'danger'))+
          p.label(x,24,w-x-330,64,P(n,'name'),'p_body',RED,'left','<scroll>false</scroll><visible>%s</visible>'%kind(n,'danger'))+
          p.label(x,88,w-x-330,56,P(n,'sub'),'p_foot',p.GREY,'left','<scroll>false</scroll>')+
          p.icon(w-PAD-34,(h-34)//2,34,'chevron-right.png',p.DIM,'<visible>%s</visible>'%kind(n,'chevron'))+
          p.image(w-PAD-130,(h-58)//2,130,58,M+'toggle_on.png',p.WHITE,'<visible>%s</visible>'%on('on'))+
          p.image(w-PAD-130,(h-58)//2,130,58,M+'toggle_off.png',p.WHITE,'<visible>%s</visible>'%on('off'))+'</control></control></control>')
 ct=160;cx=PAD+ct+38;C=lambda k:'$INFO[Window().Property(card.%s)]'%k
 card=('<control type="group"><width>%d</width><height>%d</height>'%(p.WIDTH,ct+2*PAD)+p.image(S,0,w,ct+2*PAD,M+'white.png',p.SURFACE,border=43)+
       '<control type="group"><left>%d</left>'%S+p.image(PAD,PAD,ct,ct,M+'brand_simkl.png')+
       p.label(cx,PAD+30,w-cx-PAD,64,C('name'),'p_body',p.WHITE,'left','<scroll>false</scroll>')+
       p.label(cx,PAD+30+64,w-cx-PAD,48,C('line'),'p_foot',GREEN,'left','<scroll>false</scroll>')+'</control></control>')
 body=card+spacer(40)+section(p,'Watch history')+row(1)+spacer(GAP-30)+section(p,'Sync')+''.join(row(n) for n in range(2,6))+spacer(GAP-30)+''.join(row(n) for n in (6,7))+spacer(160)
 lst=('<control type="grouplist" id="9300"><left>0</left><top>200</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation>'
      '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords><onup>9001</onup>%s</control>')%(p.WIDTH,body)
 page='<controls>'+p.backdrop()+lst+header(p,[('','Close')],[('Simkl','')],down='<ondown>%d</ondown>'%ids[0])+'</controls>'
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s -->\n<window><defaultcontrol always="true">%d</defaultcontrol>'
         '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>%s</window>\n')%(p.MARKER,ids[0],page)


TRAKT_BASE=9610     # the Trakt page: row n is button 9610+n (1 Use Trakt, only while paused; 2-5 the switches, 6 Sync now, 7 Sign out)
TRAKT_SHOW='!String.IsEmpty(Window().Property(row.1.show))'      # Use Trakt is there only while Trakt is paused (board docs/design/trakt-page-mockups.html, B)
def trakt_page(p):
 """portrait/IOSTrakt.xml for trakt_page.py (owner-approved board docs/design/trakt-page-mockups.html, 2026-12-22), built like simkl_page: an account card (the app's Trakt logo tile brand_trakt.png, card.name,
 card.line: green when in use, grey when paused), the Use Trakt switch (row 1, only while paused), a SYNC group of four switches (sync.head says "Sync" or "Sync . when in use") and a group of Sync now and Sign out. Row n is button 9611-9617
 (tile, row.n.name / sub, then by row.n.kind: switch = toggle by row.n.on, chevron = a chevron, danger = the name in red). Back is 9001."""
 w=p.WIDTH-2*p.SIDE;h=ROW2;tile=100;x=PAD+tile+38;P=lambda n,k:'$INFO[Window().Property(row.%d.%s)]'%(n,k);S,M=p.SIDE,p.MEDIA
 ids=[TRAKT_BASE+n for n in range(1,SIMKL_ROWS+1)];moves=nav([(i,TRAKT_SHOW if i==ids[0] else '') for i in ids])
 moves[ids[1]]=(moves[ids[1]][0]+[('![%s]'%TRAKT_SHOW,9001)],moves[ids[1]][1])      # with Use Trakt hidden, up from the first switch is the back button
 kind=lambda n,v:'String.IsEqual(Window().Property(row.%d.kind),%s)'%(n,v)
 def row(n,vis=''):
  tex=SIMKL_TEX.get(n)
  back=p.image(S,0,w,h,M+tex,p.SURFACE,border=43) if tex else p.image(S,0,w,h,M+'white.png',p.SURFACE)
  sep=p.image(S+x,0,w-x,2,M+'white.png',p.SEP) if n not in (1,2,6) else ''
  dim='<animation effect="fade" start="100" end="38" time="0" condition="!String.IsEmpty(Window().Property(row.%d.dim))">Conditional</animation>'%n
  on=lambda v:'%s + String.IsEqual(Window().Property(row.%d.on),%s)'%(kind(n,'switch'),n,v)
  return ('<control type="group"><width>%d</width><height>%d</height>%s'%(p.WIDTH,h,'<visible>%s</visible>'%vis if vis else '')+back+sep+
          '<control type="group"><left>%d</left>'%S+
          '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>%s%s</control>'%(TRAKT_BASE+n,w,h,highlight(p,w,h),nav_xml(p,moves[TRAKT_BASE+n]))+
          '<control type="group">'+dim+
          p.surface(PAD,(h-tile)//2,tile,tile,'tile100.png',P(n,'tint'),28)+p.icon(PAD+15,(h-70)//2,70,icon_path(p,P(n,'icon')),p.WHITE)+
          p.label(x,24,w-x-330,64,P(n,'name'),'p_body',p.WHITE,'left','<scroll>false</scroll><visible>!%s</visible>'%kind(n,'danger'))+
          p.label(x,24,w-x-330,64,P(n,'name'),'p_body',RED,'left','<scroll>false</scroll><visible>%s</visible>'%kind(n,'danger'))+
          p.label(x,88,w-x-330,56,P(n,'sub'),'p_foot',p.GREY,'left','<scroll>false</scroll>')+
          p.icon(w-PAD-34,(h-34)//2,34,'chevron-right.png',p.DIM,'<visible>%s</visible>'%kind(n,'chevron'))+
          p.image(w-PAD-130,(h-58)//2,130,58,M+'toggle_on.png',p.WHITE,'<visible>%s</visible>'%on('on'))+
          p.image(w-PAD-130,(h-58)//2,130,58,M+'toggle_off.png',p.WHITE,'<visible>%s</visible>'%on('off'))+'</control></control></control>')
 ct=160;cx=PAD+ct+38;C=lambda k:'$INFO[Window().Property(card.%s)]'%k;paused='String.IsEqual(Window().Property(card.state),paused)'
 card=('<control type="group"><width>%d</width><height>%d</height>'%(p.WIDTH,ct+2*PAD)+p.image(S,0,w,ct+2*PAD,M+'white.png',p.SURFACE,border=43)+
       '<control type="group"><left>%d</left>'%S+p.image(PAD,PAD,ct,ct,M+'brand_trakt.png','FFFFFFFF')+      # the app's Trakt tile (brand_icons.py)
       p.label(cx,PAD+30,w-cx-PAD,64,C('name'),'p_body',p.WHITE,'left','<scroll>false</scroll>')+
       p.label(cx,PAD+30+64,w-cx-PAD,48,C('line'),'p_foot',GREEN,'left','<scroll>false</scroll><visible>!%s</visible>'%paused)+
       p.label(cx,PAD+30+64,w-cx-PAD,48,C('line'),'p_foot',p.GREY,'left','<scroll>false</scroll><visible>%s</visible>'%paused)+'</control></control>')
 head=('<control type="group"><width>%d</width><height>80</height>'%p.WIDTH+p.label(p.SIDE+PAD,0,p.WIDTH-2*(p.SIDE+PAD),70,'$INFO[Window().Property(sync.head)]','p_h3',p.GREY)+'</control>')
 body=(card+spacer(40,TRAKT_SHOW)+row(1,TRAKT_SHOW)+spacer(GAP-30,TRAKT_SHOW)+head+''.join(row(n) for n in range(2,6))+spacer(GAP-30)+''.join(row(n) for n in (6,7))+spacer(160))
 lst=('<control type="grouplist" id="9300"><left>0</left><top>200</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation>'
      '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords><onup>9001</onup>%s</control>')%(p.WIDTH,body)
 down='<ondown condition="%s">%d</ondown><ondown>%d</ondown>'%(p.e(TRAKT_SHOW),ids[0],ids[1])
 page='<controls>'+p.backdrop()+lst+header(p,[('','Close')],[('Trakt','')],down=down)+'</controls>'
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s -->\n<window><defaultcontrol always="true">%d</defaultcontrol>'
         '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>%s</window>\n')%(p.MARKER,ids[1],page)


def accounts_page(p):
 """portrait/IOSAccounts.xml (owner-approved mockup docs/design/live-tv-mockups.html, boards 1-2): the profile card, then Streaming (only the services signed in, Add a service,
 and the backup line), Your sources (playlists, Add a playlist) and Storage & History (Google Drive, Trakt)."""
 w=p.WIDTH-2*p.SIDE;P=lambda k:'$INFO[Window().Property(%s)]'%k
 services=accounts.SERVICES;links=accounts.LINKS
 stream=[n for n,svc in enumerate(services,1) if svc['section']==accounts.STREAM]
 storage=[n for n,svc in enumerate(services,1) if svc['section']==accounts.STORAGE]
 watch=[n for n,svc in enumerate(services,1) if svc['section']==accounts.WATCH]      # Trakt and Simkl (board docs/design/simkl-mockups.html, screen 1)
 order=[(9600+n,'[!String.IsEmpty(Window().Property(acct.%d.signed)) | !String.IsEmpty(Window().Property(acct.%d.attention))]'%(n,n)) for n in stream]
 order+=[(ADD_SERVICE_ID,'!String.IsEmpty(Window().Property(stream.add))')]
 order+=[(PLAYLIST_BASE+i,'!String.IsEmpty(Window().Property(src.%d.name))'%i) for i in range(1,accounts.PLAYLISTS+1)]+[(ADD_PLAYLIST_ID,'')]
 order+=[(9600+n,'') for n in storage+watch]+[(9611+i,'') for i in range(len(links))]
 moves=nav(order)
 thumb='!String.IsEmpty(Window().Property(thumb))';a=300;ax=(p.WIDTH-a)//2
 ay=70   # clear of the header's fade
 head=('<control type="group"><width>%d</width><height>%d</height>'%(p.WIDTH,ay+550)+
  p.surface(ax,ay,a,a,'avatar.png','FF7B88C4')+p.label(ax,ay,a,a,P('initials'),'p_large',p.WHITE,'center','<visible>!%s</visible>'%thumb)+
  p.image(ax,ay,a,a,P('thumb'),p.WHITE,'<visible>%s</visible>'%thumb,'',p.MEDIA+'avatar.png')+
  p.label(p.SIDE,ay+330,w,100,P('name'),'p_title',p.WHITE,'center')+
  p.label(p.SIDE,ay+430,w,60,P('summary'),'p_sub',p.GREY,'center')+'</control>')
 body=head+section(p,accounts.SECTIONS[0])
 body+=''.join(stream_row(p,n,w,moves[9600+n]) for n in stream)
 body+=debrid_row(p,ADD_SERVICE_ID,w,moves[ADD_SERVICE_ID],'!String.IsEmpty(Window().Property(stream.add))')
 note=lambda prop,color:('<control type="group"><width>%d</width><height>110</height><visible>!String.IsEmpty(Window().Property(%s))</visible>'%(p.WIDTH,prop)+
   p.label(p.SIDE+PAD,0,w-2*PAD,110,P(prop),'p_foot',color,'left','<wrapmultiline>true</wrapmultiline><aligny>top</aligny><scroll>false</scroll>')+'</control>')
 body+=note('stream.note.ok',GREEN)+note('stream.note',p.GREY)+spacer(GAP-30)
 body+=section(p,accounts.SECTIONS[1])
 body+=''.join(playlist_row(p,i,w,moves[PLAYLIST_BASE+i]) for i in range(1,accounts.PLAYLISTS+1))
 body+=action_row(p,ADD_PLAYLIST_ID,w,'srcadd','Add a playlist',moves[ADD_PLAYLIST_ID],'true')+spacer(GAP)
 body+=section(p,accounts.SECTIONS[2])
 h=ROW2*len(storage)
 inner=''.join(account_row(p,n,i*ROW2,i==0,moves[9600+n],w) for i,n in enumerate(storage))
 body+=('<control type="group"><width>%d</width><height>%d</height>'%(p.WIDTH,h)+p.surface(p.SIDE,0,w,h,'group.png',p.SURFACE,RADIUS)+
        '<control type="group"><left>%d</left>%s</control></control>'%(p.SIDE,inner)+spacer(GAP-30))
 body+=section(p,accounts.SECTIONS[3])
 h=ROW2*len(watch)
 inner=''.join(account_row(p,n,i*ROW2,i==0,moves[9600+n],w) for i,n in enumerate(watch))
 body+=('<control type="group"><width>%d</width><height>%d</height>'%(p.WIDTH,h)+p.surface(p.SIDE,0,w,h,'group.png',p.SURFACE,RADIUS)+
        '<control type="group"><left>%d</left>%s</control></control>'%(p.SIDE,inner)+footer(p,'Only one is in use at a time. The other one waits.',110)+spacer(GAP-30))
 link_rows=[R(9611+i,t,a_,g,c) for i,(t,g,c,a_) in enumerate(links)]
 # Link rows are handled by accounts_page.py (onClick), so they carry no onclick of their own.
 link_rows=[(r[0],r[1],'',r[3],r[4],'','') for r in link_rows]
 body+=card(p,link_rows,moves).replace('<onclick></onclick>','')+footer(p,'Sign-ins stay on this iPhone.',140)+spacer(160)
 lst=('<control type="grouplist" id="9300"><left>0</left><top>200</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation>'
      '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords>%s</control>')%(p.WIDTH,body)
 page='<controls>'+p.backdrop()+lst+header(p,[('','Close')],[('Accounts','')])+'</controls>'
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s -->\n<window><defaultcontrol always="true">9601</defaultcontrol>'
         '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>%s</window>\n')%(p.MARKER,page)

# --- Section page: a section's categories as rows (owner-approved mockup docs/design/settings-pages-mockups.html, board 1) ---
SECTION_ROWS=9
SECTION_ROW=200
def section_page(p):
 """portrait/IOSSection.xml for section_page.py: Interface, Player, Media, Services, System, PVR and Games open to their
 categories as rows (tile, name, what is set now) instead of Kodi's chip row. Properties title, subtitle, foot and
 for each row n: sec.n.name / .sub / .icon / .tint; button 9600+n opens category n (9001 closes)."""
 w=p.WIDTH-2*p.SIDE;P=lambda k:'$INFO[Window().Property(%s)]'%k;h=SECTION_ROW;tile=112   # bigger rows like iOS Settings (owner, 2026-11-30)
 order=[(9600+n,'') for n in range(1,SECTION_ROWS+1)]
 moves=nav(order)
 def row(n,y,first):
  q=lambda k:'$INFO[Window().Property(sec.%d.%s)]'%(n,k)
  x=PAD+tile+38
  # The card is drawn a piece per row: rounded where the row is the first or the last, straight between. One group around all nine rows was taller than the screen, so the focus on
  # its first row scrolled the page's title away as it opened (How it works, Player; desktop rig, 2026-12-28).
  last='String.IsEqual(Window().Property(rows),%d)'%n;cap=2*RADIUS+10
  straight=lambda y,height,cond='':p.image(0,y,w,height,p.MEDIA+'white.png',p.SURFACE,'<visible>%s</visible>'%cond if cond else '')
  card=((p.surface(0,0,w,cap,'group.png',p.SURFACE,RADIUS) if n==1 else straight(0,RADIUS))+
        p.surface(0,h-cap,w,cap,'group.png',p.SURFACE,RADIUS,'<visible>%s</visible>'%last)+straight(RADIUS,h-2*RADIUS)+
        (straight(0,RADIUS) if n>1 else '')+straight(h-RADIUS,RADIUS,'!'+last))
  xml=('<control type="group"><left>%d</left><visible>!String.IsEmpty(Window().Property(sec.%d.name))</visible><width>%d</width><height>%d</height>'%(p.SIDE,n,w,h)+card+
       '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>%s%s</control>'
       %(9600+n,w,h,highlight(p,w,h),nav_xml(p,moves[9600+n])))
  if not first:xml+=p.image(x,0,w-x,2,p.MEDIA+'white.png',p.SEP)
  xml+=(p.surface(PAD,(h-tile)//2,tile,tile,'tile100.png',q('tint'),30)+p.icon(PAD+19,(h-74)//2,74,icon_path(p,q('icon')),p.WHITE)+
        p.label(x,28,w-x-90,70,q('name'),'p_row')+p.label(x,104,w-x-90,60,q('sub'),'p_row_sub',p.GREY)+
        p.icon(w-PAD-34,(h-34)//2,34,'chevron-right.png',p.DIM)+'</control>')
  return xml
 body=''.join(row(n,0,n==1) for n in range(1,SECTION_ROWS+1))
 foot=('<control type="group"><width>%d</width><height>160</height>'%p.WIDTH+
       p.label(p.SIDE+PAD,14,w-2*PAD,140,P('foot'),'p_foot',p.GREY,'left','<aligny>top</aligny><wrapmultiline>true</wrapmultiline>')+'</control>')
 lst=('<control type="grouplist" id="9300"><left>0</left><top>200</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation>'
      '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords><onup>9001</onup>'%p.WIDTH+
      p.label(p.SIDE+PAD,0,w-2*PAD,130,P('title'),'p_large',p.WHITE,'left','<scroll>false</scroll>')+
      '<control type="image"><height>14</height><texture /></control>'+body+foot+spacer(60)+'</control>')
 page='<controls>'+p.backdrop()+lst+header(p,[('','Close')],[('','')])+'</controls>'
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s -->\n<window><defaultcontrol always="true">9601</defaultcontrol>'
         '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>%s</window>\n')%(p.MARKER,page)

# --- Skin Settings list page (mockup board 6): Fuse's entries of one section as rows -----------------------------
def skin_list_page(p):
 """portrait/IOSSkinList.xml for skin_settings_page.py: a title and one list (9310) whose items carry the properties
 kind (title|switch|button), on (switches) and the label / label2 (a button's value). 9001 closes."""
 w=p.WIDTH-2*p.SIDE;M=p.MEDIA;P=lambda k:'$INFO[Window().Property(%s)]'%k
 L=lambda k:'$INFO[ListItem.Property(%s)]'%k
 kind=lambda k:'String.IsEqual(ListItem.Property(kind),%s)'%k
 def layout(focused):
  pos=lambda k:'String.IsEqual(ListItem.Property(pos),%s)'%k
  def shapes(color):
   # a row of a rounded group (the pos property: only | first | mid | last, as on the Settings category pages); a page that sets no pos keeps the flat slab
   row='!%s'%kind('title')
   out=p.image(0,0,w,ROW,M+'white.png',color,'<visible>%s + String.IsEmpty(ListItem.Property(pos))</visible>'%row)
   for name,texture in (('only','row_only.png'),('first','row_first.png'),('last','row_last.png')):
    out+=p.image(0,0,w,ROW,M+texture,color,'<visible>%s + %s</visible>'%(row,pos(name)),border=43)
   return out+p.image(0,0,w,ROW,M+'white.png',color,'<visible>%s + %s</visible>'%(row,pos('mid')))
  bg=shapes('1AFFFFFF') if focused else ''
  return (shapes(p.SURFACE)+bg+
          p.image(PAD,ROW-2,w-PAD,2,M+'white.png',p.SEP,'<visible>!%s + !%s + !%s</visible>'%(kind('title'),pos('last'),pos('only')))+
          # group title: small grey words sitting on the page, as the Settings pages have
          p.label(PAD,0,w-2*PAD,ROW,L('label'),'p_h3',p.GREY,'left','<aligny>bottom</aligny><scroll>false</scroll><visible>%s + String.IsEmpty(ListItem.Property(note))</visible>'%kind('title'))+
          # Settings › AI Upscale: a grey note under a group (wrapped), and a grey second line under a row; a row with no
          # value on the right gets the width a value would take (rig: "Upscale new downl..." was cut).
          p.textbox(PAD,14,w-2*PAD,ROW-14,L('label'),'p_cap',p.GREY).replace('<control type="textbox">','<control type="textbox"><visible>!String.IsEmpty(ListItem.Property(note))</visible>',1)+
          p.label(PAD,0,w-2*PAD-400,ROW,L('label'),'p_foot',p.WHITE,'left','<scroll>false</scroll><visible>!%s + String.IsEmpty(ListItem.Property(sub)) + !String.IsEmpty(ListItem.Property(value))</visible>'%kind('title'))+
          p.label(PAD,ROW//2-54,w-2*PAD-400,56,L('label'),'p_foot',p.WHITE,'left','<scroll>false</scroll><visible>!%s + !String.IsEmpty(ListItem.Property(sub)) + !String.IsEmpty(ListItem.Property(value))</visible>'%kind('title'))+
          p.label(PAD,ROW//2+4,w-2*PAD-400,48,L('sub'),'p_cap',p.GREY,'left','<scroll>false</scroll><visible>!%s + !String.IsEmpty(ListItem.Property(sub)) + !String.IsEmpty(ListItem.Property(value))</visible>'%kind('title'))+
          p.label(PAD,0,w-2*PAD-200,ROW,L('label'),'p_foot',p.WHITE,'left','<scroll>false</scroll><visible>!%s + String.IsEmpty(ListItem.Property(sub)) + String.IsEmpty(ListItem.Property(value))</visible>'%kind('title'))+
          p.label(PAD,ROW//2-54,w-2*PAD-200,56,L('label'),'p_foot',p.WHITE,'left','<scroll>false</scroll><visible>!%s + !String.IsEmpty(ListItem.Property(sub)) + String.IsEmpty(ListItem.Property(value))</visible>'%kind('title'))+
          p.label(PAD,ROW//2+4,w-2*PAD-200,48,L('sub'),'p_cap',p.GREY,'left','<scroll>false</scroll><visible>!%s + !String.IsEmpty(ListItem.Property(sub)) + String.IsEmpty(ListItem.Property(value))</visible>'%kind('title'))+
          p.label(w-PAD-400,0,360,ROW,L('value'),'p_foot',p.GREY,'right','<scroll>false</scroll><visible>%s</visible>'%kind('button'))+
          p.icon(w-PAD-34,(ROW-34)//2,34,'chevron-right.png',p.DIM,'<visible>%s</visible>'%kind('button'))+
          p.image(w-PAD-130,(ROW-58)//2,130,58,M+'toggle_on.png',p.WHITE,'<visible>%s + !String.IsEmpty(ListItem.Property(on))</visible>'%kind('switch'))+
          p.image(w-PAD-130,(ROW-58)//2,130,58,M+'toggle_off.png',p.WHITE,'<visible>%s + String.IsEmpty(ListItem.Property(on))</visible>'%kind('switch')))
 lst=('<control type="list" id="9310"><left>%d</left><top>330</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation>'
      '<scrolltime tween="cubic" easing="out">200</scrolltime><onup>9001</onup>'
      '<itemlayout height="%d" width="%d">%s</itemlayout><focusedlayout height="%d" width="%d">%s</focusedlayout></control>')%(
      p.SIDE,w,ROW,w,layout(False),ROW,w,layout(True))
 title=p.label(p.SIDE+PAD,190,w-2*PAD,140,P('title'),'p_large',p.WHITE,'left','<scroll>false</scroll>')
 page='<controls>'+p.backdrop()+lst+title+header(p,[('','Close')],[('','')])+'</controls>'
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s -->\n<window><defaultcontrol always="true">9310</defaultcontrol>'
         '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>%s</window>\n')%(p.MARKER,page)

# --- Add-on Updates (owner-approved mockup, docs/design/settings-pages-mockups.html, board 12) ---
UPDATE_ROWS=8;UPDATE_ROW=9600          # row n is button 9600+n: it opens Kodi's add-on list
UPDATE_CHECK=(9650,9651,9652)          # Check Now: in the empty state, under a short list, and pinned under a long one
UPDATE_VIEW=1340;UPDATE_PIN=1550       # the list's window (below the title) and where the pinned Check Now panel starts
def addon_updates_page(p):
 """portrait/IOSAddonUpdates.xml for addon_updates.py. Properties: rows (0 shows the empty state; otherwise the rows to
 show, 8 meaning eight or more), upd.n.name and upd.n.icon for row n, checked (the line under the title) and button
 (Check Now's label). Kodi's own add-on list (addons://outdated/) is what a row opens."""
 w=p.WIDTH-2*p.SIDE;h=ROW2;tile=100;top=360;P=lambda k:'$INFO[Window().Property(%s)]'%k
 is_empty='String.IsEqual(Window().Property(rows),0)';has_rows='!String.IsEqual(Window().Property(rows),0)'
 def button(id,x,y,width):
  return ('<control type="button" id="%d"><left>%d</left><top>%d</top><width>%d</width><height>124</height>'
          '<label>%s</label><font>p_btn</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor>'
          '<align>center</align><aligny>center</aligny>'
          '<texturefocus border="62" colordiffuse="FF3A3A3C">%spill_124.png</texturefocus>'
          '<texturenofocus border="62" colordiffuse="%s">%spill_124.png</texturenofocus></control>')%(
          id,x,y,width,P('button'),p.ACCENT,p.ACCENT,p.MEDIA,p.SURFACE2,p.MEDIA)
 def row(n):
  q=lambda k:P('upd.%d.%s'%(n,k));x=PAD+tile+38
  xml=('<control type="group"><visible>!String.IsEmpty(Window().Property(upd.%d.name))</visible><width>%d</width><height>%d</height>'%(n,w,h)+
       '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>%s</control>'
       %(UPDATE_ROW+n,w,h,highlight(p,w,h)))
  if n>1:xml+=p.image(x,0,w-x,2,p.MEDIA+'white.png',p.SEP)
  return xml+(p.surface(PAD,(h-tile)//2,tile,tile,'tile100.png',ORANGE,28)+p.icon(PAD+15,(h-70)//2,70,'puzzle-piece.png',p.WHITE)+
       p.image(PAD,(h-tile)//2,tile,tile,q('icon'),p.WHITE,'<visible>!String.IsEmpty(Window().Property(upd.%d.icon))</visible>'%n,'',p.MEDIA+'tile100.png')+
       p.label(x,22,w-x-90,64,q('name'),'p_body',p.WHITE,'left','<scroll>false</scroll>')+
       p.label(x,86,w-x-90,56,'Update available','p_foot',p.GREY)+
       p.icon(w-PAD-34,(h-34)//2,34,'chevron-right.png',p.GREY)+'</control>')
 # Empty state: a green tick in a tile, the title, when the check last ran, and Check Now.
 tile_x=(p.WIDTH-176)//2
 empty=('<control type="group"><visible>%s</visible>'%is_empty+
        p.surface(tile_x,560,176,176,'group.png',p.SURFACE,RADIUS)+p.icon(tile_x+33,593,110,'check.png',GREEN)+
        p.label(p.SIDE,800,w,110,P('heading'),'p_h3',p.WHITE,'center')+
        p.label(p.SIDE+PAD,930,w-2*PAD,200,P('checked'),'p_sub',p.GREY,'center','<aligny>top</aligny><wrapmultiline>true</wrapmultiline>')+
        button(UPDATE_CHECK[0],(p.WIDTH-420)//2,1190,420)+'</control>')
 # The list: a card that fits the rows (property rows), then the line under it and Check Now, in one grouplist so they follow the rows.
 fit=(UPDATE_PIN-top)//h   # rows that fit above the pinned panel (7); more rows scroll
 card=''.join('<control type="group"><visible>String.IsEqual(Window().Property(rows),%d)</visible>%s</control>'
              %(k,p.surface(p.SIDE,0,w,min(k*h,UPDATE_PIN-top),'group.png',p.SURFACE,RADIUS)) for k in range(1,UPDATE_ROWS+1))
 cond=lambda ks:' | '.join('String.IsEqual(Window().Property(rows),%d)'%k for k in ks)
 short=cond(range(1,fit));long_=cond(range(fit,UPDATE_ROWS+1))   # up to 6 rows the line and Check Now follow the rows; 7 or more pin them
 foot=('<control type="group"><visible>%s</visible><width>%d</width><height>150</height>'%(short,w)+
       p.label(PAD,14,w-2*PAD,130,P('checked'),'p_foot',p.GREY,'left','<aligny>top</aligny><wrapmultiline>true</wrapmultiline>')+'</control>')
 check=('<control type="group"><visible>%s</visible><width>%d</width><height>160</height>'%(short,w)+button(UPDATE_CHECK[1],(w-420)//2,26,420)+'</control>')
 spacer='<control type="group"><visible>%s</visible><width>%d</width><height>%d</height></control>'%(long_,w,h)   # room to scroll the last row clear of the pinned panel
 pinned=('<control type="group"><visible>%s</visible>'%long_+p.image(0,UPDATE_PIN,p.WIDTH,p.HEIGHT-UPDATE_PIN,p.MEDIA+'white.png',p.BG)+
         p.label(p.SIDE+PAD,UPDATE_PIN+10,w-2*PAD,56,P('checked'),'p_foot',p.GREY,'center')+button(UPDATE_CHECK[2],(p.WIDTH-420)//2,UPDATE_PIN+80,420)+'</control>')
 lst=('<control type="grouplist" id="9310"><left>%d</left><top>0</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
      '<itemgap>0</itemgap><usecontrolcoords>false</usecontrolcoords>%s%s%s%s</control>')%(p.SIDE,w,UPDATE_VIEW,
      ''.join(row(n) for n in range(1,UPDATE_ROWS+1)),foot,check,spacer)
 rows_block=('<control type="group"><visible>%s</visible><left>0</left><top>%d</top><width>%d</width><height>%d</height>%s%s</control>'
             %(has_rows,top,p.WIDTH,UPDATE_VIEW,card,lst))
 body=('<controls>'+p.backdrop()+empty+rows_block+pinned+
       header(p,[('','Close')],[('Add-on Updates','')],36,
              '<ondown condition="%s">%d</ondown><ondown>%d</ondown>'%(is_empty,UPDATE_CHECK[0],UPDATE_ROW+1))+'</controls>')
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
         '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation>%s</window>\n')%(p.MARKER,9001,body)

# --- Kodi's own setting pages (categories and add-on settings) -------------------------------------------------
# Kodi builds these pages itself from templates the skin provides (GUIDialogSettingsBase): category buttons from
# id 10 into grouplist 3, settings from ids 7 (button), 8 (switch), 9 (spinner), 12 (edit), 13 (slider), 14 (group
# title), 15 (colour) and 11 (separator) into grouplist 5; label 2 is the page title and 6 the focused setting's help.
LIST_TOP=356;HELP_H=210
def row_textures(p,focus=True):
 return ('<texturefocus colordiffuse="%s">%swhite.png</texturefocus><texturenofocus colordiffuse="%s">%swhite.png</texturenofocus>'
         %(p.SURFACE2 if focus else p.SURFACE,p.MEDIA,p.SURFACE,p.MEDIA))
def text_style(p,font='p_body'):
 return ('<font>'+font+'</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><disabledcolor>%s</disabledcolor>'
         '<align>left</align><aligny>center</aligny><textoffsetx>%d</textoffsetx>')%(p.WHITE,p.WHITE,p.DIM,PAD)
SEGMENTS=4   # board 08: up to four add-on setting sections side by side; more scroll sideways
def setting_templates(p,category_type,segmented=False,small=False):
 """The row templates Kodi copies for every setting: full-width iOS cells, 52 pt high, hairline gaps between them.
 small: an add-on's own settings (board mobile-23 screen 3). Kodi writes the name and the value in one font, and "Sprache und Land" beside "Vereinigte Staaten von Amerika" fits in this one."""
 text_style=lambda p:globals()['text_style'](p,'p_foot' if small else 'p_body')
 w=p.WIDTH-2*p.SIDE;M=p.MEDIA;base='<width>%d</width><height>%d</height>'%(w,ROW)
 if segmented:
  # Roadmap 2.3 (board 08): a segmented control: equal segments on one track, the chosen one lighter.
  seg=(w-12)//SEGMENTS
  pill=('<control type="%s" id="10"><width>%d</width><height>84</height><label></label><font>p_foot_b</font><textcolor>%s</textcolor>'
        '<focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
        '<texturefocus border="40" colordiffuse="FF636366">%spill_96.png</texturefocus><texturenofocus />'
        %(category_type,seg,p.GREY,p.WHITE,M))
 else:
  pill=('<control type="%s" id="10"><width>300</width><height>96</height><label></label><font>p_foot_b</font><textcolor>%s</textcolor>'
       '<focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
       '<texturefocus border="48" colordiffuse="FF48484A">%spill_96.png</texturefocus><texturenofocus border="48" colordiffuse="%s">%spill_96.png</texturenofocus>'
       %(category_type,p.GREY,p.WHITE,M,p.SURFACE,M))
 if category_type=='togglebutton':
  pill+=('<alttexturefocus border="48" colordiffuse="%s">%spill_96.png</alttexturefocus><alttexturenofocus border="48" colordiffuse="%s">%spill_96.png</alttexturenofocus>'
         '<altlabel></altlabel>'%(BLUE,M,BLUE,M))
 pill+='</control>'
 chev=(p.ICONS+'chevron-left.png',p.ICONS+'chevron-right.png')
 return (pill+
  '<control type="button" id="7">%s%s%s<label2></label2></control>'%(base,row_textures(p),text_style(p))+
  # The label stops before the switch (build 224 rig audit: "Announce services to other systems", "Ignore different
  # video versions on scan" and add-on settings ran under the switch).
  ('<control type="radiobutton" id="8">%s%s%s<textwidth>%d</textwidth><radiowidth>130</radiowidth><radioheight>58</radioheight><radioposx>%d</radioposx>'
   '<textureradioonfocus>%stoggle_on.png</textureradioonfocus><textureradioonnofocus>%stoggle_on.png</textureradioonnofocus>'
   '<textureradioofffocus>%stoggle_off.png</textureradioofffocus><textureradiooffnofocus>%stoggle_off.png</textureradiooffnofocus>'
   '<textureradioondisabled colordiffuse="66FFFFFF">%stoggle_on.png</textureradioondisabled><textureradiooffdisabled colordiffuse="66FFFFFF">%stoggle_off.png</textureradiooffdisabled>'
   '</control>')%(base,row_textures(p),text_style(p),w-2*PAD-130-24,w-PAD-130,M,M,M,M,M,M)+
  ('<control type="spincontrolex" id="9">%s%s%s<spinwidth>36</spinwidth><spinheight>36</spinheight><spinposx>%d</spinposx>'
   '<textureup colordiffuse="%s">%s</textureup><textureupfocus colordiffuse="%s">%s</textureupfocus>'
   '<texturedown colordiffuse="%s">%s</texturedown><texturedownfocus colordiffuse="%s">%s</texturedownfocus>'
   '<textureupdisabled colordiffuse="%s">%s</textureupdisabled><texturedowndisabled colordiffuse="%s">%s</texturedowndisabled>'
   '</control>')%(base,row_textures(p),text_style(p),PAD,p.DIM,chev[1],p.WHITE,chev[1],p.DIM,chev[0],p.WHITE,chev[0],p.SEP,chev[1],p.SEP,chev[0])+
  '<control type="edit" id="12">%s%s%s<hinttext></hinttext></control>'%(base,row_textures(p),text_style(p))+
  ('<control type="sliderex" id="13">%s%s%s<sliderwidth>260</sliderwidth><sliderheight>14</sliderheight><textwidth>%d</textwidth>'
   '<texturesliderbar border="7" colordiffuse="FF48484A">%sdot.png</texturesliderbar>'
   '<textureslidernib colordiffuse="%s">%sknob.png</textureslidernib><textureslidernibfocus colordiffuse="%s">%sknob.png</textureslidernibfocus>'
   '</control>')%(base,row_textures(p),text_style(p),w-PAD-260-300,M,p.WHITE,M,BLUE,M)+
  ('<control type="label" id="14"><width>%d</width><height>116</height><font>'+('p_foot_b' if small else 'p_h3')+'</font><textcolor>%s</textcolor>'
   '<align>left</align><aligny>bottom</aligny><textoffsetx>%d</textoffsetx></control>')%(w,p.GREY,PAD)+
  ('<control type="colorbutton" id="15">%s%s%s<colorwidth>60</colorwidth><colorheight>60</colorheight><colorposx>%d</colorposx>'
   '<texturecolormask>%sdot.png</texturecolormask><texturecolordisabledmask>%sdot.png</texturecolordisabledmask></control>')%(
   base,row_textures(p),text_style(p),w-PAD-60,M,M)+
  '<control type="image" id="11"><width>%d</width><height>34</height><texture /></control>'%w)

def setting_body(p,title,header_buttons,extra='',categories=True,paged=False,segmented=False):
 """Header (title = label 2), category pills (grouplist 3), settings (grouplist 5), help text (label 6)."""
 w=p.WIDTH-2*p.SIDE
 bar=p.image(0,0,p.WIDTH,(LIST_TOP if categories else 200)-10,p.MEDIA+'white.png',p.BG)
 heading=('<control type="label" id="2"><left>300</left><top>36</top><width>%d</width><height>108</height><font>p_h3</font>'
          '<textcolor>%s</textcolor><align>center</align><aligny>center</aligny><scroll>false</scroll><label>%s</label>%s</control>')%(p.WIDTH-600,p.WHITE,p.e(title),'<visible>String.IsEmpty(Window(Home).Property(KodiIOS.CategoryPage))</visible>' if paged else '')
 # Opened from a section page row (section_page.py sets KodiIOS.CategoryPage): the chip row slides out of sight (it must
 # stay "visible" so Kodi can focus its buttons and load that category) and the category's name is a large title.
 paged_on='!String.IsEmpty(Window(Home).Property(KodiIOS.CategoryPage))'
 hide=('<animation effect="slide" end="0,-700" time="0" condition="%s">Conditional</animation>'%paged_on) if paged else ''
 if segmented:
  # One rounded track behind the segments (board 08); the grouplist sits 6 px inside it.
  track=('<control type="image"><left>%d</left><top>200</top><width>%d</width><height>96</height><texture border="48" colordiffuse="%s">%spill_96.png</texture>%s</control>'
         %(p.SIDE,w,p.SURFACE,p.MEDIA,'' if categories else '<visible>false</visible>'))
  cats=track+('<control type="grouplist" id="3"><left>%d</left><top>206</top><width>%d</width><height>84</height><orientation>horizontal</orientation>'
       '<itemgap>0</itemgap><scrolltime tween="cubic" easing="out">250</scrolltime><ondown>5</ondown><onup>9001</onup>%s%s</control>')%(
       p.SIDE+6,w-12,'' if categories else '<visible>false</visible>',hide)
 else:
  cats=('<control type="grouplist" id="3"><left>%d</left><top>200</top><width>%d</width><height>96</height><orientation>horizontal</orientation>'
       '<itemgap>16</itemgap><scrolltime tween="cubic" easing="out">250</scrolltime><ondown>5</ondown><onup>9001</onup>%s%s</control>')%(
       p.SIDE,w,'' if categories else '<visible>false</visible>',hide)
 big=(p.label(p.SIDE+PAD,190,w-2*PAD,140,'$INFO[Window(Home).Property(KodiIOS.CategoryPage)]','p_large',p.WHITE,'left','<scroll>false</scroll><visible>%s</visible>'%paged_on)
      if paged else '')
 lst=('<control type="grouplist" id="5"><left>%d</left><top>%d</top><width>%d</width><bottom>%d</bottom><orientation>vertical</orientation>'
      '<itemgap>2</itemgap><usecontrolcoords>false</usecontrolcoords><onup>3</onup><scrolltime tween="cubic" easing="out">250</scrolltime></control>')%(
      p.SIDE,LIST_TOP if categories else 200,w,HELP_H)
 # Anchored to the bottom: the 9:16 resolution (home-button phones) has a shorter canvas than 9:19.5.
 help_=('<control type="image"><left>0</left><bottom>0</bottom><width>%d</width><height>%d</height><texture colordiffuse="%s">%swhite.png</texture></control>'
        %(p.WIDTH,HELP_H,p.BG,p.MEDIA)+
        '<control type="label" id="6"><width>1</width><height>1</height><visible>false</visible></control>'+
        '<control type="textbox"><left>%d</left><bottom>16</bottom><width>%d</width><height>%d</height><font>p_foot</font><textcolor>%s</textcolor>'
        '<label>$INFO[Control.GetLabel(6)]</label><autoscroll>false</autoscroll></control>')%(p.SIDE+PAD,w-2*PAD,HELP_H-40,p.GREY)
 return '<controls>'+p.backdrop()+lst+bar+heading+big+cats+help_+header_buttons+extra+'</controls>'

def category_window(p,original):
 """portrait/SettingsCategory.xml: System, Player, Media, Interface, Services, PVR and Games pages."""
 back=p.nav_button(9001,p.SIDE,36,'chevron-left.png','Action(Back)','<ondown>3</ondown>')
 # From a section page row, Back returns to that section page (it was closed to open this one).
 back=back.replace('<onclick>Action(Back)</onclick>','<onclick condition="!String.IsEmpty(Window(Home).Property(KodiIOS.CategorySection))">'
                   'RunScript(service.kodi.ios.bootstrap,section_page,$INFO[Window(Home).Property(KodiIOS.CategorySection)])</onclick><onclick>Action(Back)</onclick>',1)
 level=('<control type="button" id="20"><left>%d</left><top>36</top><width>290</width><height>108</height><font>p_foot_b</font>'
        '<textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>center</align><aligny>center</aligny>'
        '<texturefocus border="54" colordiffuse="FF48484A">%spill_108.png</texturefocus><texturenofocus border="54" colordiffuse="%s">%spill_108.png</texturenofocus>'
        '<onclick>settingslevelchange</onclick><ondown>3</ondown><onleft>9001</onleft></control>')%(p.WIDTH-p.SIDE-290,BLUE,BLUE,p.MEDIA,p.SURFACE,p.MEDIA)
 body=setting_body(p,'',back+level,setting_templates(p,'togglebutton'),paged=True)
 return p.window(original,body,'5','<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation>'
                 '<onunload>ClearProperty(KodiIOS.CategoryPage,Home)</onunload><onunload>ClearProperty(KodiIOS.CategorySection,Home)</onunload>')

def addon_settings_window(p,original,categories=True):
 """portrait/DialogAddonSettings.xml: every add-on's settings (Elementum, Umbrella, Trakt...) as an iOS sheet with
 Cancel and Done. 28/29 are Kodi's OK and Cancel; 20 and 30 stay hidden as in Fuse."""
 text_button=lambda id,x,text,color,bold,align:(('<control type="button" id="%d"><left>%d</left><top>36</top><width>240</width><height>108</height><textoffsetx>0</textoffsetx>'
   '<label>%s</label><font>%s</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>%s</align><aligny>center</aligny>'
   '<texturefocus /><texturenofocus /><ondown>3</ondown></control>')%(id,x,text,'p_btn' if bold else 'p_body',color,'FF64D2FF',align))
 hidden=''.join('<control type="button" id="%d"><width>1</width><height>1</height><visible>false</visible><texturefocus /><texturenofocus /></control>'%i for i in (20,30))
 # Board 08: Kodi writes "OK" on 28 and "Settings - <add-on>" as the title; both are drawn transparent and the board's
 # "Done" and the add-on's own name (System.AddonTitle of the Addon.ID property Kodi sets) are drawn over them.
 buttons=(text_button(29,p.SIDE,'Cancel',BLUE,False,'left')+text_button(28,p.WIDTH-p.SIDE-240,'Done','00FFFFFF',True,'right').replace('<focusedcolor>FF64D2FF</focusedcolor>','<focusedcolor>00FFFFFF</focusedcolor>')+
          p.label(p.WIDTH-p.SIDE-240,36,240,108,'[B]Done[/B]','p_btn',BLUE,'right','<visible>!Control.HasFocus(28)</visible>')+
          p.label(p.WIDTH-p.SIDE-240,36,240,108,'[B]Done[/B]','p_btn','FF64D2FF','right','<visible>Control.HasFocus(28)</visible>')+
          p.label(300,36,p.WIDTH-600,108,'[B]$INFO[System.AddonTitle($INFO[Window.Property(Addon.ID)])][/B]','p_h3',p.WHITE,'center','<scroll>false</scroll>')+hidden)
 body=setting_body(p,'',buttons,setting_templates(p,'button',segmented=True),categories,segmented=True)
 body=body.replace('<font>p_h3</font><textcolor>%s</textcolor><align>center</align><aligny>center</aligny><scroll>false</scroll><label></label>'%p.WHITE,
                   '<font>p_h3</font><textcolor>00FFFFFF</textcolor><align>center</align><aligny>center</aligny><scroll>false</scroll><label></label>',1)
 return p.window(original,body,'5','<animation effect="slide" start="0,300" end="0,0" time="260" tween="cubic" easing="out">WindowOpen</animation>'
                 '<animation effect="fade" start="0" end="100" time="200">WindowOpen</animation>')

# --- Profiles and Favourites pages (owner-approved mockup boards 09 and 10: profiles_page.py, favourites_page.py) ---
def _module(name):
 spec=_iu.spec_from_file_location(name,os.path.join(os.path.dirname(os.path.abspath(__file__)),name+'.py'))
 module=_iu.module_from_spec(spec);spec.loader.exec_module(module);return module
profiles_rows=_module('profiles_rows');how_rows=_module('how_it_works_rows');favourites_rows=_module('favourites_rows');choice_sheet=_module('choice_sheet')

def profile_row(p,n,w):
 """Profile n (shown while its name is set): picture or initials, its name and, for the current profile, "Signed in now"
 with a blue tick. Button 9600+n switches to it. The rows sit in a grouplist, so their positions follow the count."""
 flag=lambda k:'Window().Property(profile.%d.%s)'%(n,k)
 P=lambda k:'$INFO[%s]'%flag(k)
 shown='!String.IsEmpty(%s)'%flag('name');current='String.IsEqual(%s,true)'%flag('current');thumb='!String.IsEmpty(%s)'%flag('thumb')
 h=ROW2;a=130;x=PAD+a+40;ay=(h-a)//2;tw=w-x-PAD-110
 return ('<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>'%(w,h,shown)+
  '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>%s%s</control>'
  %(9600+n,w,h,highlight(p,w,h),'<onup>9001</onup>' if n==1 else '')+
  (p.image(x,0,w-x,2,p.MEDIA+'white.png',p.SEP) if n>1 else '')+
  p.surface(PAD,ay,a,a,'avatar_s.png','FF7B88C4')+p.label(PAD,ay,a,a,P('initials'),'p_h3',p.WHITE,'center','<visible>!%s</visible>'%thumb)+
  p.image(PAD,ay,a,a,P('thumb'),p.WHITE,'<visible>%s</visible>'%thumb,'',p.MEDIA+'avatar_s.png')+
  p.label(x,0,tw,h,P('name'),'p_body',p.WHITE,'left','<scroll>false</scroll><visible>!%s</visible>'%current)+
  p.label(x,26,tw,70,P('name'),'p_body',p.WHITE,'left','<scroll>false</scroll><visible>%s</visible>'%current)+
  p.label(x,96,tw,56,profiles_rows.SIGNED_IN,'p_foot',p.GREY,'left','<visible>%s</visible>'%current)+
  p.icon(w-PAD-40,(h-50)//2,50,'check.png',p.ACCENT,'<visible>%s</visible>'%current)+'</control>')

def profiles_page(p):
 """portrait/IOSProfiles.xml for profiles_page.py (Settings > Profiles, mockup board 09): one row per profile, then Add
 Profile in blue, and the footer under the card. Window properties: rows (profiles + 1), profile.n.name / initials /
 thumb / current. Buttons 9600+n switch to profile n, 9609 opens Kodi's Profiles window, 9001 closes."""
 w=p.WIDTH-2*p.SIDE;h=ROW2;n_rows=profiles_rows.MAX+1;x=PAD+130+40
 add=('<control type="group"><width>%d</width><height>%d</height>'%(w,h)+
  '<control type="button" id="9609"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>%s</control>'%(w,h,highlight(p,w,h))+
  p.image(x,0,w-x,2,p.MEDIA+'white.png',p.SEP)+
  p.surface(PAD,(h-130)//2,130,130,'avatar_s.png',p.SURFACE2)+p.label(PAD,(h-130)//2,130,130,'+','p_h2',p.ACCENT,'center')+
  p.label(x,0,w-x-PAD,h,profiles_rows.ADD,'p_body',p.ACCENT,'left','<scroll>false</scroll>')+'</control>')
 rows=''.join(profile_row(p,n,w) for n in range(1,profiles_rows.MAX+1))+add
 # The card's background and the footer under it are drawn for each row count (property rows), as section_page does.
 fit=''.join('<control type="group"><visible>String.IsEqual(Window().Property(rows),%d)</visible>'%k+
  p.surface(p.SIDE,0,w,k*h,'group.png',p.SURFACE,RADIUS)+
  p.label(p.SIDE+PAD,k*h+14,w-2*PAD,140,profiles_rows.FOOT,'p_foot',p.GREY,'left','<aligny>top</aligny><wrapmultiline>true</wrapmultiline>')+'</control>'
  for k in range(1,n_rows+1))
 shell=('<control type="group"><width>%d</width><height>%d</height>%s'%(p.WIDTH,n_rows*h+160,fit)+
  '<control type="grouplist" id="9310"><left>%d</left><top>0</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
  '<itemgap>0</itemgap><usecontrolcoords>false</usecontrolcoords>%s</control></control>')%(p.SIDE,w,n_rows*h,rows)
 lst=('<control type="grouplist" id="9300"><left>0</left><top>200</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation>'
      '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords>'%p.WIDTH+
      p.label(p.SIDE,0,w,130,'Profiles','p_large',p.WHITE,'left','<scroll>false</scroll>')+
      spacer(14)+shell+spacer(60)+'</control>')
 page='<controls>'+p.backdrop()+lst+header(p,[('','Close')],[('Profiles','')])+'</controls>'
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s -->\n<window><defaultcontrol always="true">9601</defaultcontrol>'
         '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>%s</window>\n')%(p.MARKER,page)

def rank_badge(p,prop,x,y,tag):
 """A small dark pill on a poster: the imported list's rank ("#3") or watch count ("3x"). Drawn only while the property is set.
 A flat translucent chip (a Kodi-drawn surface, not glass): at least 70 % black so it reads over any artwork."""
 return ('<control type="group"><left>%d</left><top>%d</top><visible>!String.IsEmpty(Window().Property(%s))</visible>'%(x,y,prop[len('Window().Property('):-1])+
  p.image(0,0,104,48,p.MEDIA+'r21.png','B3000000',border=21)+p.label(0,0,104,48,'$INFO[%s]'%prop,'p_foot_b',p.WHITE,'center')+'</control>')

def favourite_cell(p,n,x,y,cw,ch):
 """Poster n (shown while its title is set): the Movies grid's poster card and art, its title under it, and in Edit mode a
 red remove badge on the favourites Favourites.AddFavourite can remove. Button 9700+n opens it (or removes it in Edit)."""
 flag=lambda k:'Window().Property(fav.%d.%s)'%(n,k)
 shown='!String.IsEmpty(%s)'%flag('title')
 badge='String.IsEqual(%s,true) + !String.IsEmpty(Window().Property(editing))'%flag('removable')
 cap=96
 return ('<control type="group"><left>%d</left><top>%d</top><width>%d</width><height>%d</height><visible>%s</visible>'%(x,y,cw,ch+cap,shown)+
  '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label><texturefocus /><texturenofocus /></control>'%(9700+n,cw,ch+cap)+
  # No focus zoom here: a conditional zoom on every poster cell made Kodi transform all of them every frame (rig, 30 favourites: 73-81 fps with it, 107
  # without; owner, build 618: "scrolling on favourites is laggy"). A tap opens the title at once, so the 4 % press zoom was barely seen.
  '<control type="group">'+
  p.image(0,0,cw,ch,p.MEDIA+'white.png',p.SURFACE,'','',p.MEDIA+'poster_mask.png')+
  p.image(0,0,cw,ch,'$INFO[%s]'%flag('thumb'),p.WHITE,'','>scale',p.MEDIA+'poster_mask.png',background=True)+
  p.label(0,ch+14,cw,cap-14,'$INFO[%s]'%flag('title'),'p_foot_b',p.WHITE,'left','<wrapmultiline>true</wrapmultiline>').replace('<aligny>center</aligny>','<aligny>top</aligny>')+   # label() writes aligny first, so an extra one never wins (ISSUE-310)
  rank_badge(p,flag('rank'),12,12,'top')+rank_badge(p,flag('watched'),12,ch-60,'bottom')+
  '<control type="group"><left>%d</left><top>14</top><visible>%s</visible>'%(cw-70,badge)+
  p.image(0,0,56,56,p.MEDIA+'avatar_s.png',RED)+p.image(2,2,52,52,p.MEDIA+'close_cross.png',p.WHITE)+'</control></control></control>')

def favourites_page(p):
 """portrait/IOSFavourites.xml for favourites_page.py (Settings > Favourites, mockup board 10): the favourites as a poster
 grid, three across, the empty state, the footer, and Edit (top right) that shows remove badges. Window properties:
 count, fav.n.title / thumb / removable. Buttons 9700+n open favourite n (or remove it in Edit); 9010 Edit, 9011 Done."""
 w=p.WIDTH-2*p.SIDE;cols=3;cw=(w-(cols-1)*p.GAP)//cols;ch=cw*3//2;cap=96;row_h=ch+cap+p.GAP
 rows=''.join('<control type="group"><width>%d</width><height>%d</height><visible>!String.IsEmpty(Window().Property(fav.%d.title))</visible>%s</control>'%(
   p.WIDTH,row_h,3*r+1,''.join(favourite_cell(p,3*r+c+1,p.SIDE+c*(cw+p.GAP),0,cw,ch) for c in range(cols)))
   for r in range(favourites_rows.MAX//cols))
 # DEC-045 board F1: the star in a yellow-tinted disc, what is empty, and how to add one (policy §6).
 empty=('<control type="group"><width>%d</width><height>760</height><visible>String.IsEmpty(Window().Property(count)) | String.IsEqual(Window().Property(count),0)</visible>'%p.WIDTH+
  p.image(p.WIDTH//2-86,180,172,172,p.MEDIA+'avatar_s.png','29FFD60A')+p.icon(p.WIDTH//2-66,200,132,'star.png','FFFFD60A')+
  p.label(p.SIDE,390,w,70,favourites_rows.EMPTY,'p_h3',p.WHITE,'center')+
  p.label(p.SIDE+60,470,w-120,100,favourites_rows.EMPTY_LINE,'p_foot',p.GREY,'center','<wrapmultiline>true</wrapmultiline>')+
  p.pill_button(9032,p.SIDE+90,600,w-180,124,'Import a List',[],'primary','')+'</control>')
 none=('<control type="group"><width>%d</width><height>160</height><visible>!String.IsEmpty(Window().Property(none))</visible>'%p.WIDTH+
  p.label(p.SIDE,40,w,60,'$INFO[Window().Property(none)]','p_foot',p.GREY,'center')+'</control>')
 import importlib.util as _u,os as _os
 _sp=_u.spec_from_file_location('notifications_skin',_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'notifications_skin.py'))
 ns=_u.module_from_spec(_sp);_sp.loader.exec_module(ns)
 chips=('<control type="group"><width>%d</width><height>130</height><visible>!String.IsEmpty(Window().Property(chips))</visible>'%p.WIDTH+
  ns.segmented(p,favourites_rows.FILTERS,y=0,base=9020)+'</control>')
 tool=('<control type="group"><width>%d</width><height>130</height><visible>!String.IsEmpty(Window().Property(chips))</visible>'%p.WIDTH+
  '<control type="button" id="9030"><left>%d</left><top>6</top><width>420</width><height>118</height><label>Import a List</label>'
  '<font>p_body</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>left</align><aligny>center</aligny>'
  '<texturefocus /><texturenofocus /></control>'%(p.SIDE,p.ACCENT,p.ACCENT)+
  '<control type="button" id="9031"><left>%d</left><top>6</top><width>520</width><height>118</height><label>$INFO[Window().Property(sortlabel)]</label>'
  '<font>p_body</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>right</align><aligny>center</aligny>'
  '<texturefocus /><texturenofocus /></control>'%(p.WIDTH-p.SIDE-520,p.ACCENT,p.ACCENT)+'</control>')
 lst=('<control type="grouplist" id="9300"><left>0</left><top>200</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation>'
      '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords>'%p.WIDTH+
      p.label(p.SIDE,0,w,130,favourites_rows.TITLE,'p_large',p.WHITE,'left','<scroll>false</scroll>')+
      spacer(14)+chips+tool+rows+none+empty+spacer(160)+'</control>')
 has='!String.IsEmpty(Window().Property(fav.1.title))';editing='!String.IsEmpty(Window().Property(editing))'
 # Edit and Done are text buttons in the header's right corner, in the accent blue like Cancel and Done in the sheets.
 edit=('<control type="button" id="9010"><left>%d</left><top>36</top><width>240</width><height>108</height><label>Edit</label>'
  '<font>p_body</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>right</align><aligny>center</aligny>'
  '<texturefocus /><texturenofocus /><visible>String.IsEmpty(Window().Property(editing)) + %s</visible><ondown>9300</ondown></control>')%(
  p.WIDTH-p.SIDE-240,p.ACCENT,p.ACCENT,has)
 done=('<control type="button" id="9011"><left>%d</left><top>36</top><width>240</width><height>108</height><label>Done</label>'
  '<font>p_btn</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor><align>right</align><aligny>center</aligny>'
  '<texturefocus /><texturenofocus /><visible>%s</visible><ondown>9300</ondown></control>')%(p.WIDTH-p.SIDE-240,p.ACCENT,p.ACCENT,editing)
 page='<controls>'+p.backdrop()+lst+header(p,[('','Close')],[])+edit+done+'</controls>'   # DEC-045 F: one title (the large one)
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s -->\n<window><defaultcontrol always="true">9001</defaultcontrol>'
         '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>%s</window>\n')%(p.MARKER,page)

# --- Google Drive accounts (owner-approved docs/design/drive-accounts-mockups.html, 2026-11-30) ---------------------------------------------
DRIVE_SLOTS=6      # accounts shown on the list (the Drive add-on keeps a handful)
DRIVE_ROW=170
def drive_accounts_page(p):
 """portrait/IOSDriveAccounts.xml for drive_accounts_page.py: the signed-in Google accounts (an initial, the name, a line under it), Add an account, and
 under them, with two or more accounts, Save downloads to. Properties: acct.N.name / .sub / .initial / .tint (N 1-6), rows (accounts + 1), multi,
 dl.value. Buttons: 9611-9616 an account, 9620 Add an account, 9630 Save downloads to, 9001 back. Each row draws its own piece of the rounded group
 (first / middle / last / only), so the card is exactly as tall as the rows shown."""
 w=p.WIDTH-2*p.SIDE;h=DRIVE_ROW;P=lambda k:'$INFO[Window().Property(%s)]'%k;M=p.MEDIA
 multi='!String.IsEmpty(Window().Property(multi))'
 av=130;x=p.SIDE+PAD+av+38
 def shape(kind,cond):
  tex={'first':'row_first.png','last':'row_last.png','only':'row_only.png'}.get(kind)
  if tex:return p.image(p.SIDE,0,w,h,M+tex,p.SURFACE,'<visible>%s</visible>'%cond if cond else '',border=43)
  return p.image(p.SIDE,0,w,h,M+'white.png',p.SURFACE,'<visible>%s</visible>'%cond if cond else '')
 def button(rid):
  return ('<control type="button" id="%d"><left>%d</left><top>0</top><width>%d</width><height>%d</height><label></label>%s</control>'
          %(rid,p.SIDE,w,h,highlight(p,w,h)))
 def account(n):
  q=lambda k:'$INFO[Window().Property(acct.%d.%s)]'%(n,k)
  xml=('<control type="group"><visible>!String.IsEmpty(Window().Property(acct.%d.name))</visible><width>%d</width><height>%d</height>'%(n,p.WIDTH,h)+
       shape('first' if n==1 else 'mid',''))
  if n>1:xml+=p.image(x,0,p.SIDE+w-x,2,M+'white.png',p.SEP)
  return (xml+button(9610+n)+p.surface(p.SIDE+PAD,(h-av)//2,av,av,'avatar_s.png',q('tint'))+p.label(p.SIDE+PAD,(h-av)//2,av,av,q('initial'),'p_h3',p.WHITE,'center')+
          p.label(x,22,p.SIDE+w-x-110,64,q('name'),'p_body')+p.label(x,92,p.SIDE+w-x-110,56,q('sub'),'p_foot',p.GREY,'left')+
          p.icon(p.SIDE+w-PAD-34,(h-34)//2,34,'chevron-right.png',p.DIM)+'</control>')
 only='String.IsEqual(Window().Property(rows),1)'
 add=('<control type="group"><width>%d</width><height>%d</height>'%(p.WIDTH,h)+shape('only',only)+shape('last','!%s'%only)+
      p.image(x,0,p.SIDE+w-x,2,M+'white.png',p.SEP,'<visible>!%s</visible>'%only)+button(9620)+
      p.surface(p.SIDE+PAD,(h-av)//2,av,av,'avatar_s.png','FF3A3A3C')+p.icon(p.SIDE+PAD+(av-56)//2,(h-56)//2,56,'plus.png',p.ACCENT)+
      p.label(x,0,p.SIDE+w-x-60,h,'Add an account','p_body',p.ACCENT)+'</control>')
 dl=('<control type="group"><visible>%s</visible><width>%d</width><height>%d</height>'%(multi,p.WIDTH,h)+shape('only','')+button(9630)+
     p.label(p.SIDE+PAD,22,w-2*PAD-80,64,'Save downloads to','p_body')+p.label(p.SIDE+PAD,92,w-2*PAD-80,56,P('dl.value'),'p_foot',p.GREY,'left')+
     p.icon(p.SIDE+w-PAD-34,(h-34)//2,34,'chevron-right.png',p.GREY)+'</control>')
 gated=lambda inner,height:'<control type="group"><visible>%s</visible><width>%d</width><height>%d</height>%s</control>'%(multi,p.WIDTH,height,inner)
 body=(section(p,'Accounts')+''.join(account(n) for n in range(1,DRIVE_SLOTS+1))+add+spacer(GAP-30)+
       gated(section(p,'Downloads'),80)+dl+
       gated(footer(p,"New downloads upload to this account's Drive, and the Library shows its files.",130),130)+spacer(160))
 lst=('<control type="grouplist" id="9300"><left>0</left><top>200</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation>'
      '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords>%s</control>')%(p.WIDTH,body)
 page='<controls>'+p.backdrop()+lst+header(p,[('','Close')],[('Google Drive','')])+'</controls>'
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s -->\n<window><defaultcontrol always="true">9611</defaultcontrol>'
         '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>%s</window>\n')%(p.MARKER,page)

def drive_account_page(p):
 """portrait/IOSDriveAccount.xml: one account. Properties: name, initial, tint, multi (two or more accounts), here (this is the downloads account), other (who
 gets the downloads otherwise). Buttons: 9611 Use for new downloads, 9612 My Drive, 9613 Search, 9002 the ... button, 9001 back."""
 w=p.WIDTH-2*p.SIDE;P=lambda k:'$INFO[Window().Property(%s)]'%k;a=220;ax=(p.WIDTH-a)//2;ay=40
 multi='!String.IsEmpty(Window().Property(multi))';here='!String.IsEmpty(Window().Property(here))'
 head=('<control type="group"><width>%d</width><height>%d</height>'%(p.WIDTH,ay+a+250)+
       p.surface(ax,ay,a,a,'avatar.png',P('tint'))+p.label(ax,ay,a,a,P('initial'),'p_large',p.WHITE,'center')+
       p.label(p.SIDE,ay+a+30,w,100,P('name'),'p_title',p.WHITE,'center')+p.label(p.SIDE,ay+a+130,w,60,'Google Drive','p_sub',p.GREY,'center')+'</control>')
 def row(rid,y,first,body,extra=''):
  return ('<control type="button" id="%d"><left>0</left><top>%d</top><width>%d</width><height>%d</height><label></label>%s%s</control>'%(rid,y,w,ROW2,highlight(p,w,ROW2),extra)+
          ('' if first else p.image(PAD,y,w-PAD,2,p.MEDIA+'white.png',p.SEP))+body)
 tile=100
 def nav_row(rid,y,first,glyph,tint,text):
  return row(rid,y,first,p.surface(PAD,y+(ROW2-tile)//2,tile,tile,'tile100.png',tint,28)+p.icon(PAD+15,y+(ROW2-70)//2,70,p.ICONS+glyph,p.WHITE)+
             p.label(PAD+tile+38,y,w-PAD-tile-38-100,ROW2,text,'p_body')+p.icon(w-PAD-34,y+(ROW2-34)//2,34,'chevron-right.png',p.DIM))
 use=(row(9611,0,True,
          '<control type="group"><visible>![%s]</visible>'%here+p.label(PAD,26,w-2*PAD-60,64,'Use for new downloads','p_body',p.ACCENT)+
          p.label(PAD,92,w-2*PAD-60,56,'Downloads now go to $INFO[Window().Property(other)]','p_foot',p.GREY,'left')+'</control>'+
          '<control type="group"><visible>%s</visible>'%here+p.label(PAD,26,w-2*PAD-160,64,'Downloads go here','p_body')+
          p.label(PAD,92,w-2*PAD-160,56,'New downloads upload to this account','p_foot',p.GREY,'left')+p.icon(w-PAD-50,(ROW2-50)//2,50,'check.png',GREEN)+'</control>'))
 browse=nav_row(9612,0,True,'folder.png',BLUE,'My Drive')+nav_row(9613,ROW2,False,'magnifying-glass.png','FF636366','Search')
 where=nav_row(9614,0,True,'circle-down.png',BLUE,'Where downloads go')
 def card_of(inner,h):
  return ('<control type="group"><width>%d</width><height>%d</height>'%(p.WIDTH,h)+p.surface(p.SIDE,0,w,h,'group.png',p.SURFACE,RADIUS)+
          '<control type="group"><left>%d</left>%s</control></control>'%(p.SIDE,inner))
 body=(head+'<control type="group"><visible>%s</visible><width>%d</width><height>80</height>%s</control>'%(multi,p.WIDTH,section(p,'Downloads'))+
       '<control type="group"><visible>%s</visible><width>%d</width><height>%d</height>%s</control>'%(multi,p.WIDTH,ROW2,card_of(use,ROW2))+
       spacer(GAP-30,multi)+section(p,'Browse')+card_of(browse,2*ROW2)+spacer(GAP-30)+card_of(where,ROW2)+footer(p,'Exports and Remove account are under the ··· button.',110)+spacer(160))
 lst=('<control type="grouplist" id="9300"><left>0</left><top>170</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation>'
      '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords>%s</control>')%(p.WIDTH,body)
 more=p.circle_button(9002,p.WIDTH-p.SIDE-108,36,108,'ellipsis.png','SetFocus(9002)')
 page='<controls>'+p.backdrop()+lst+header(p,[('','Close')],[])+more+'</controls>'
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s -->\n<window><defaultcontrol always="true">9612</defaultcontrol>'
         '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>%s</window>\n')%(p.MARKER,page)


# --- Settings > Providers (mockup docs/design/providers-mockups.html boards 2-8, owner-approved 2026-12-05) ---------------------------------------------------------
PROV_SLOTS=36;PROV_ROW=170
TONES=(('ok','FF30D158'),('warn','FFFF9F0A'),('dim','FF8E8E93'))
def status_mark(p,x,y,w,key,align='right'):
 """A coloured dot and the status word, in the tone the property <key>.tone names (ok green, warn orange, dim grey)."""
 out=''
 for tone,color in TONES:
  cond='<visible>String.IsEqual(Window().Property(%s.tone),%s)</visible>'%(key,tone)
  out+=p.label(x,y,w,60,'$INFO[Window().Property(%s.status)]'%key,'p_foot_b',color,align,cond+'<scroll>false</scroll>')
 return out

def providers_page(p):
 """portrait/IOSProviders.xml for providers_page.py. Properties: tab (streaming|sports), lead, n.total / n.working / n.attention / n.unchecked, foot, running, run.title / run.note / run.bar (0-10),
 count, and for each slot N (1-%d) prov.N.head (a group heading, no row) or prov.N.name / .sub / .initial / .tint / .status / .tone / .pos (only|first|mid|last). Buttons: 9101/9102 the tabs, 9611+ a provider, 9690 Check all,
 9691 Stop checking, 9001 back. Nothing is drawn for a value that is not set."""%PROV_SLOTS
 w=p.WIDTH-2*p.SIDE;h=PROV_ROW;P=lambda k:'$INFO[Window().Property(%s)]'%k;M=p.MEDIA;tile=100;x=p.SIDE+PAD+tile+34
 running='!String.IsEmpty(Window().Property(running))';idle='String.IsEmpty(Window().Property(running))'
 def shape(cond_pos):
  out=''
  for pos,tex in (('only','row_only.png'),('first','row_first.png'),('last','row_last.png')):
   out+=p.image(p.SIDE,0,w,h,M+tex,p.SURFACE,'<visible>String.IsEqual(Window().Property(%s),%s)</visible>'%(cond_pos,pos),border=43)
  return out+p.image(p.SIDE,0,w,h,M+'white.png',p.SURFACE,'<visible>String.IsEqual(Window().Property(%s),mid)</visible>'%cond_pos)
 def row(n):
  q=lambda k:'$INFO[Window().Property(prov.%d.%s)]'%(n,k);key='prov.%d'%n
  xml=('<control type="group"><visible>!String.IsEmpty(Window().Property(prov.%d.name))</visible><width>%d</width><height>%d</height>'%(n,p.WIDTH,h)+shape(key+'.pos')+
       p.image(x,0,p.SIDE+w-x,2,M+'white.png',p.SEP,'<visible>String.IsEqual(Window().Property(%s.pos),mid) | String.IsEqual(Window().Property(%s.pos),last)</visible>'%(key,key))+
       '<control type="button" id="%d"><left>%d</left><top>0</top><width>%d</width><height>%d</height><label></label>%s</control>'%(9610+n,p.SIDE,w,h,highlight(p,w,h)))
  xml+=(p.surface(p.SIDE+PAD,(h-tile)//2,tile,tile,'tile100.png',q('tint'),28)+p.label(p.SIDE+PAD,(h-tile)//2,tile,tile,q('initial'),'p_foot_b',p.WHITE,'center')+
        p.label(x,26,p.SIDE+w-x-330,64,q('name'),'p_body')+p.label(x,92,p.SIDE+w-x-330,56,q('sub'),'p_foot',p.GREY,'left','<scroll>false</scroll>')+
        status_mark(p,p.SIDE+w-PAD-34-300,(h-60)//2,290,key)+p.icon(p.SIDE+w-PAD-34,(h-34)//2,34,'chevron-right.png',p.DIM)+'</control>')
  return xml
 def num(i,key,color,caption):
  cw=w//4;cx=p.SIDE+PAD+(i*(w-2*PAD))//4
  return (p.label(cx,22,cw,90,P(key),'p_title',color,'left')+p.label(cx,112,cw,50,caption,'p_cap',p.GREY,'left','<scroll>false</scroll>'))
 totals=('<control type="group"><width>%d</width><height>340</height>'%p.WIDTH+p.surface(p.SIDE,0,w,320,'group.png',p.SURFACE,RADIUS)+
         num(0,'n.total',p.WHITE,'providers')+num(1,'n.working','FF30D158','working')+num(2,'n.attention','FFFF9F0A','need a look')+num(3,'n.unchecked',p.GREY,'not checked')+
         p.image(p.SIDE+PAD,176,w-2*PAD,2,M+'white.png',p.SEP)+p.textbox(p.SIDE+PAD,196,w-2*PAD,110,P('foot'),'p_cap',p.GREY)+'</control>')
 progress=('<control type="group"><visible>%s</visible><width>%d</width><height>300</height>'%(running,p.WIDTH)+p.surface(p.SIDE,0,w,280,'group.png',p.SURFACE,RADIUS)+
           p.label(p.SIDE+PAD,24,w-2*PAD,64,P('run.title'),'p_body',p.WHITE,'left','<scroll>false</scroll>')+
           p.image(p.SIDE+PAD,104,w-2*PAD,8,M+'white.png','FF3A3A3C')+''.join(
            p.image(p.SIDE+PAD,104,max(16,(w-2*PAD)*k//10),8,M+'white.png',p.ACCENT,'<visible>String.IsEqual(Window().Property(run.bar),%d)</visible>'%k) for k in range(1,11))+
           p.textbox(p.SIDE+PAD,134,w-2*PAD,130,P('run.note'),'p_cap',p.GREY)+'</control>')
 go=('<control type="group"><width>%d</width><height>180</height>'%p.WIDTH+
     p.pill_button(9690,p.SIDE,16,w,128,'Check all',[('','noop')],'primary',extra='<visible>%s</visible>'%idle)+
     p.pill_button(9691,p.SIDE,16,w,128,'Stop checking',[('','noop')],'glass',extra='<visible>%s</visible>'%running)+'</control>')
 head=('<control type="group"><width>%d</width><height>230</height>'%p.WIDTH+p.label(p.SIDE+PAD,0,p.WIDTH-2*(p.SIDE+PAD),130,'Providers','p_large',p.WHITE,'left','<scroll>false</scroll>')+
       p.label(p.SIDE+PAD,120,p.WIDTH-2*(p.SIDE+PAD),70,P('lead'),'p_sub',p.GREY,'left','<scroll>false</scroll>')+'</control>')
 built=('<control type="group"><width>%d</width><height>80</height>'%p.WIDTH+p.label(p.SIDE+PAD,0,w,70,P('list.title'),'p_cap',p.GREY,'left')+
        p.label(p.SIDE+PAD,0,w-2*PAD,70,P('count'),'p_cap',p.GREY,'right')+'</control>')
 import importlib.util as _u,os as _os
 _sp=_u.spec_from_file_location('notifications_skin',_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'notifications_skin.py'))
 ns=_u.module_from_spec(_sp);_sp.loader.exec_module(ns)
 tabs=('<control type="group"><width>%d</width><height>130</height>'%p.WIDTH+ns.segmented(p,(('streaming','Streaming & downloads'),('sports','Sports')),prop='tab',y=0,base=9101)+'</control>')
 def heading(n):
  return ('<control type="group"><visible>!String.IsEmpty(Window().Property(prov.%d.head))</visible><width>%d</width><height>80</height>'%(n,p.WIDTH)+
          p.label(p.SIDE+PAD,0,w,70,'$INFO[Window().Property(prov.%d.head)]'%n,'p_cap',p.GREY,'left')+'</control>')
 body=head+tabs+'<control type="group"><visible>%s</visible><width>%d</width><height>340</height>%s</control>'%(idle,p.WIDTH,totals)+progress+go+built+''.join(heading(n)+row(n) for n in range(1,PROV_SLOTS+1))+footer(p,'Tap a provider to see what it does, turn it off or check it.',110)+spacer(200)
 lst=('<control type="grouplist" id="9300"><left>0</left><top>190</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation>'
      '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords>%s</control>')%(p.WIDTH,body)
 page='<controls>'+p.backdrop()+lst+header(p,[('','Close')],[])+'</controls>'
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s -->\n<window><defaultcontrol always="true">9611</defaultcontrol>'
         '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>%s</window>\n')%(p.MARKER,page)

def provider_page(p):
 """portrait/IOSProvider.xml: one provider. Properties: name, initial, tint, head.status, head.tone, covers, when, facts (how many fact rows, 0-5), fact.N.label / fact.N.value (1-5), on (the switch), switch.label, busy, note. Buttons: 9611 the switch, 9612 Check this provider, 9001 back."""
 w=p.WIDTH-2*p.SIDE;P=lambda k:'$INFO[Window().Property(%s)]'%k;M=p.MEDIA;a=200;ax=(p.WIDTH-a)//2;ay=30;R=ROW
 head=('<control type="group"><width>%d</width><height>%d</height>'%(p.WIDTH,ay+a+220)+p.surface(ax,ay,a,a,'avatar.png',P('tint'))+p.label(ax,ay,a,a,P('initial'),'p_title',p.WHITE,'center')+
       p.label(p.SIDE,ay+a+20,w,100,P('name'),'p_title',p.WHITE,'center','<scroll>false</scroll>')+status_mark(p,p.SIDE,ay+a+120,w,'head','center')+'</control>')
 def card(inner,height,cond=''):
  return ('<control type="group">%s<width>%d</width><height>%d</height>'%('<visible>%s</visible>'%cond if cond else '',p.WIDTH,height)+p.surface(p.SIDE,0,w,height,'group.png',p.SURFACE,RADIUS)+inner+'</control>')
 covers=card(p.label(p.SIDE+PAD,0,260,150,'Covers','p_foot',p.GREY,'left')+p.textbox(p.SIDE+PAD+300,26,w-2*PAD-300,110,P('covers'),'p_foot',p.WHITE).replace('<autoscroll>','<align>right</align><autoscroll>'),170,'!String.IsEmpty(Window().Property(covers))')
 def fact(n,y):
  k='fact.%d.'%n
  return ('<control type="group"><visible>!String.IsEmpty(Window().Property(%slabel))</visible><top>%d</top><width>%d</width><height>%d</height>'%(k,y,p.WIDTH,R)+
          (p.image(p.SIDE+PAD,0,w-PAD,2,M+'white.png',p.SEP) if n>1 else '')+p.label(p.SIDE+PAD,0,340,R,P(k+'label'),'p_foot',p.GREY,'left','<scroll>false</scroll>')+
          p.label(p.SIDE+PAD+340,0,w-2*PAD-340,R,P(k+'value'),'p_foot',p.WHITE,'right','<scroll>false</scroll>')+'</control>')
 last=''.join(('<control type="group"><visible>String.IsEqual(Window().Property(facts),%d)</visible><width>%d</width><height>%d</height>'%(k,p.WIDTH,k*R+20)+
               p.surface(p.SIDE,0,w,k*R,'group.png',p.SURFACE,RADIUS)+''.join(fact(n,(n-1)*R) for n in range(1,k+1))+'</control>') for k in range(1,6))
 sec=('<control type="group"><visible>!String.IsEmpty(Window().Property(facts))</visible><width>%d</width><height>80</height>'%p.WIDTH+p.label(p.SIDE+PAD,0,w,70,'LAST CHECK','p_cap',p.GREY,'left')+
      p.label(p.SIDE+PAD,0,w-2*PAD,70,P('when'),'p_cap',p.GREY,'right')+'</control>')
 sw=('<control type="group"><width>%d</width><height>%d</height>'%(p.WIDTH,R)+p.surface(p.SIDE,0,w,R,'group.png',p.SURFACE,RADIUS)+
     '<control type="button" id="9611"><left>%d</left><top>0</top><width>%d</width><height>%d</height><label></label>%s</control>'%(p.SIDE,w,R,highlight(p,w,R))+
     p.label(p.SIDE+PAD,0,w-2*PAD-200,R,P('switch.label'),'p_body')+
     p.image(p.SIDE+w-PAD-130,(R-58)//2,130,58,M+'toggle_on.png',p.WHITE,'<visible>!String.IsEmpty(Window().Property(on))</visible>')+
     p.image(p.SIDE+w-PAD-130,(R-58)//2,130,58,M+'toggle_off.png',p.WHITE,'<visible>String.IsEmpty(Window().Property(on))</visible>')+'</control>')
 btn=('<control type="group"><width>%d</width><height>170</height>'%p.WIDTH+p.pill_button(9612,p.SIDE,20,w,128,'Check this provider',[('','noop')],'primary',extra='<visible>String.IsEmpty(Window().Property(busy))</visible>')+
      p.pill_button(9613,p.SIDE,20,w,128,'Checking',[('','noop')],'glass',extra='<visible>!String.IsEmpty(Window().Property(busy))</visible>')+'</control>')
 note=('<control type="group"><visible>!String.IsEmpty(Window().Property(note))</visible><width>%d</width><height>170</height>'%p.WIDTH+p.textbox(p.SIDE+PAD,0,w-2*PAD,160,P('note'),'p_cap',p.GREY)+'</control>')
 body=(head+covers+spacer(30)+sec+last+spacer(30)+sw+spacer(30)+btn+note+spacer(200))
 lst=('<control type="grouplist" id="9300"><left>0</left><top>190</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation>'
      '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords>%s</control>')%(p.WIDTH,body)
 page='<controls>'+p.backdrop()+lst+header(p,[('','Providers')],[])+'</controls>'
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s -->\n<window><defaultcontrol always="true">9612</defaultcontrol>'
         '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>%s</window>\n')%(p.MARKER,page)

def how_steps_page(p):
 """portrait/IOSHowSteps.xml for how_it_works_page.py (Settings > How it works, boards K2-K4, DEC-071): a large title, a lead line,
 optionally the With Umbrella / Without switch (buttons 9020, 9021), then up to five numbered steps in one card. Window
 properties: title, lead, switch, variant, steps, step.n.title / step.n.text. 9001 closes. Text wraps, never truncates."""
 import importlib.util as _u,os as _os
 _sp=_u.spec_from_file_location('notifications_skin',_os.path.join(_os.path.dirname(_os.path.abspath(__file__)),'notifications_skin.py'))
 ns=_u.module_from_spec(_sp);_sp.loader.exec_module(ns)
 w=p.WIDTH-2*p.SIDE;STEP=250;P=lambda k:'$INFO[Window().Property(%s)]'%k;x=PAD+100
 # The step number is wrapped in [B]: a label of only a digit is read by Kodi as a string id (rig: 1 showed "P...").
 def step(n):
  return ('<control type="group"><visible>!String.IsEmpty(Window().Property(step.%d.title))</visible><width>%d</width><height>%d</height>'%(n,w,STEP)+
   (p.image(x,0,w-x,2,p.MEDIA+'white.png',p.SEP) if n>1 else '')+
   p.image(PAD,32,64,64,p.MEDIA+'avatar_s.png','FF0A84FF')+p.label(PAD,32,64,64,'[B]%d[/B]'%n,'p_foot_b',p.WHITE,'center')+
   p.label(x,24,w-x-PAD,64,P('step.%d.title'%n),'p_body',p.WHITE,'left','<scroll>false</scroll>')+
   p.label(x,88,w-x-PAD,150,P('step.%d.text'%n),'p_foot',p.GREY,'left','<aligny>top</aligny><wrapmultiline>true</wrapmultiline>')+'</control>')
 n_max=how_rows.MAX_STEPS
 fit=''.join('<control type="group"><visible>String.IsEqual(Window().Property(steps),%d)</visible>'%k+
  p.surface(p.SIDE,0,w,k*STEP,'group.png',p.SURFACE,RADIUS)+'</control>' for k in range(1,n_max+1))
 shell=('<control type="group"><width>%d</width><height>%d</height>%s'%(p.WIDTH,n_max*STEP+40,fit)+
  '<control type="grouplist" id="9310"><left>%d</left><top>0</top><width>%d</width><height>%d</height><orientation>vertical</orientation>'
  '<itemgap>0</itemgap><usecontrolcoords>false</usecontrolcoords>%s</control></control>')%(p.SIDE,w,n_max*STEP,''.join(step(n) for n in range(1,n_max+1)))
 switch=('<control type="group"><width>%d</width><height>130</height><visible>!String.IsEmpty(Window().Property(switch))</visible>'%p.WIDTH+
  ns.segmented(p,how_rows.SWITCH,prop='variant',y=0,base=9020)+'</control>')
 lead=('<control type="group"><width>%d</width><height>170</height>'%p.WIDTH+
  p.label(p.SIDE+PAD,0,w-2*PAD,160,P('lead'),'p_foot',p.GREY,'left','<aligny>top</aligny><wrapmultiline>true</wrapmultiline>')+'</control>')
 lst=('<control type="grouplist" id="9300"><left>0</left><top>200</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation>'
      '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords>'%p.WIDTH+
      p.label(p.SIDE+PAD,0,w-2*PAD,130,P('title'),'p_large',p.WHITE,'left','<scroll>false</scroll>')+
      spacer(10)+lead+switch+shell+spacer(160)+'</control>')
 page='<controls>'+p.backdrop()+lst+header(p,[('','Close')],[])+'</controls>'
 return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s -->\n<window><defaultcontrol always="true">9001</defaultcontrol>'
         '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>%s</window>\n')%(p.MARKER,page)

def files(p,read):
 """{relative path: bytes} for the portrait folder and its textures."""
 import providers_phone_page,person_phone_page,trailer_phone_page,updates_phone_page,coming_soon_page
 out={p.FOLDER+'/'+coming_soon_page.WINDOW:coming_soon_page.page(p).encode(),p.FOLDER+'/'+updates_phone_page.WINDOW:updates_phone_page.page(p).encode(),p.FOLDER+'/'+trailer_phone_page.WINDOW:trailer_phone_page.page(p).encode(),p.FOLDER+'/'+person_phone_page.WINDOW:person_phone_page.page(p).encode(),p.FOLDER+'/Settings.xml':settings_window(p,read('Settings.xml')).encode(),
      p.FOLDER+'/IOSAccounts.xml':accounts_page(p).encode(),
      p.FOLDER+'/IOSDriveAccounts.xml':drive_accounts_page(p).encode(),
      p.FOLDER+'/IOSDebridServices.xml':debrid_services_page(p).encode(),
      p.FOLDER+'/IOSPremiumizeCloud.xml':premiumize_cloud_page(p).encode(),
      p.FOLDER+'/IOSDownloadRoute.xml':download_route_page(p).encode(),
      p.FOLDER+'/IOSSimkl.xml':simkl_page(p).encode(),
      p.FOLDER+'/IOSTrakt.xml':trakt_page(p).encode(),
      p.FOLDER+'/IOSDriveAccount.xml':drive_account_page(p).encode(),
      p.FOLDER+'/IOSSection.xml':section_page(p).encode(),
      p.FOLDER+'/IOSSkinList.xml':skin_list_page(p).encode(),
      p.FOLDER+'/IOSProfiles.xml':profiles_page(p).encode(),
      p.FOLDER+'/IOSFavourites.xml':favourites_page(p).encode(),
      p.FOLDER+'/IOSHowSteps.xml':how_steps_page(p).encode(),
      p.FOLDER+'/IOSProviders.xml':providers_page(p).encode(),
      p.FOLDER+'/IOSProvider.xml':provider_page(p).encode(),
      p.FOLDER+'/IOSProvidersPage.xml':providers_phone_page.page(p).encode(),
      p.FOLDER+'/IOSSettingsSearch.xml':search_window(p).encode(),
      p.FOLDER+'/IOSAddonUpdates.xml':addon_updates_page(p).encode(),
      p.FOLDER+'/'+choice_sheet.WINDOW:choice_sheet.window(p).encode(),
      p.FOLDER+'/SettingsCategory.xml':category_window(p,read('SettingsCategory.xml')).encode(),
      p.FOLDER+'/DialogAddonSettings.xml':addon_settings_window(p,read('DialogAddonSettings.xml')).encode()}
 for name,data in list(textures(p).items())+list(providers_phone_page.textures().items())+list(person_phone_page.textures(p).items()):out['extras/portrait/'+name]=data
 return out

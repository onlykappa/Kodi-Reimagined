"""Sports-owned opening surface. No fabricated byte speed or percent."""
import json,os,threading,time
import sports_opening_page as page
import wide_page
from reimagined_words import t
OWNER='KodiIOS.SportsNativeOwner'

def matchup(source):
    game=game_of(source)
    try:
        return '\n'.join(game[side]['name'] for side in ('away','home'))
    except (TypeError,KeyError):
        return t('Live game')

def game_of(source):
    """The game dict a Sports play carries ({} when it carries none)."""
    try:
        first=(source.get('native_queue') or [source])[0]
        game=json.loads(first.get('play') or '{}').get('l',{}).get('game',{})
        if isinstance(game,dict) and game:return game
    except (ValueError,TypeError,AttributeError):
        pass
    # A Loop link carries no game of its own (owner, build 846: the card said just "at" and had no crests): the game page's game is used.
    own=source.get('game')
    return own if isinstance(own,dict) else {}


def team_name(team):
    """The name for under a crest, never cut (DEC-050): ESPN's short name, else the full name, else its last word ("Bucks", "76ers"), else the team's code, the
    first that measures under the column at the card's size; the code, then the last word, when nothing does."""
    import notifications_skin
    team = team or {}
    full = str(team.get('name') or '').strip()
    short = str(team.get('short') or '').strip()
    last = full.split(' ')[-1] if full else ''
    code = str(team.get('code') or '').strip()
    for name in (short, full, last, code):
        if name and notifications_skin.text_width(name, page.NAME_SIZE, True) <= page.NAME_FIT:
            return name
    return code or last or short or full


def dark_crest(team):
    """The team's crest address in ESPN's dark-background version (`500-dark`): a dark crest such as Michigan State's green vanishes on the card's dark grey."""
    url = str((team or {}).get('crest') or '')
    return url.replace('/500/', '/500-dark/', 1) if '/teamlogos/' in url else url


def crest_url(team):
    import sports_rows
    return sports_rows.crest_url({'crest': dark_crest(team)})


def enrich(game):
    """A game whose teams lack short names, codes or crests (a link saved before they were kept) is looked up in ESPN's saved answer by its team names; the game
    as it was when nothing matches. Never raises."""
    try:
        teams = [game.get(side) or {} for side in ('away', 'home')]
        if all(t.get('short') and t.get('crest') for t in teams) and game.get('state'):
            return game
        import sports_provider
        provider = sports_provider.get()
        names = [str(t.get('name') or '').casefold() for t in teams]
        for known in list(provider.live_games()) + list(provider.upcoming_games()):
            if [str((known.get(side) or {}).get('name') or '').casefold() for side in ('away', 'home')] == names:
                return dict(game, state=known.get('state') or game.get('state') or '', away=dict(teams[0], **known['away']), home=dict(teams[1], **known['home']))
    except Exception:
        pass
    return game


def details(source,crests=None):
    """{property: value} for the card's game: live, tag, and each side's name, code and crest file (`crests`: {crest address: file} of crests already on the phone)."""
    game=enrich(game_of(source));crests=crests or {};props={'live':'1' if game.get('state')=='live' else '','tag':str(game.get('league') or '')[:12]}
    for side in ('away','home'):
        team=game.get(side) if isinstance(game.get(side),dict) else {}
        props[side+'.name']=team_name(team) if team else ''
        props[side+'.code']=str(team.get('code') or team.get('name') or '')[:4].upper() if team else ''
        props[side+'.logo']=crests.get(crest_url(team),'') if team else ''
    try:   # each crest sits on its team's colour (the same picks as the game page), as in the approved mockup
        import sports_colors
        colours=sports_colors.pick_colors(game.get('away') or {},game.get('home') or {})
        for side,colour in zip(('away','home'),colours):
            props[side+'.tint']='FF'+sports_colors.glow(colour)[2:] if colour else sports_colors.NEUTRAL   # the team's colour at full strength: the glow texture itself fades
    except Exception:
        props['away.tint']=props['home.tint']='445F6B7A'
    try:
        import sports_glow_file
        props.update(sports_glow_file.glow_props(props))
    except Exception:
        props['away.glow']=props['home.glow']=''
    return props


def fetch_crests(profile,urls,set_logo,log,get=None,timeout=4):
    """Windows: both teams' crests ({'away': address, 'home': address}) fetched at once, each handed to `set_logo(side, file)` the moment it is on disk (a cached one at once).
    Logs `sports: opening crests: away ok, home missing (reason)`; the reason is the error's name, 'no address' or 'not an ESPN image host'. Never raises."""
    import sports_logos
    results={}
    def one(side):
        url=urls.get(side) or ''
        if not url:
            results[side]=(False,'no address');return
        if not sports_logos.crest_url(url):
            results[side]=(False,'not an ESPN image host');return
        failure=[]
        def download(address):
            try:return (get or (lambda a:sports_logos.download(a,timeout)))(address)
            except Exception as error:
                failure.append(type(error).__name__);raise
        try:
            path=sports_logos.crest(profile,url,get=download)
        except Exception as error:
            results[side]=(False,type(error).__name__);return
        if path:
            try:set_logo(side,path)
            except Exception as error:
                results[side]=(False,'window: '+type(error).__name__);return
            results[side]=(True,'')
        else:
            results[side]=(False,failure[0] if failure else 'download failed')
    workers=[threading.Thread(target=one,args=(side,),daemon=True) for side in ('away','home')]
    for worker in workers:worker.start()
    for worker in workers:worker.join(timeout+2)
    parts=[]
    for side in ('away','home'):
        ok,why=results.get(side,(False,'timed out'))
        parts.append('%s ok'%side if ok else '%s missing (%s)'%(side,why))
    log('sports: opening crests: '+', '.join(parts))
    return results


def clock_text(seconds):
    return '%d:%02d'%(int(seconds)//60,int(seconds)%60)


SLOW=20   # owner, build 812: "Taking longer than usual" only after 20 s (it said so at 10 s although the stream was on its way)
OPENING_STAGE='Opening your game'
FAILED_STAGE,FAILED_SUB='This game didn’t open','The stream may not have started yet.'


STEPS=('Finding the stream','Opening the stream','Starting the picture')
SLOW_NOTICE_AFTER=8       # seconds: owner-approved screen 4 says the stream is slow to start
SLOW_NOTICE='Slow to start. It can take 30 s.'


def step_of(has_media,has_video):
    """1 finding (the player has nothing yet), 2 opening (Kodi has the stream), 3 starting (the video stream is open, the first picture is coming)."""
    return 3 if has_video else 2 if has_media else 1


def sub_text(elapsed,choice='',slow=False):
    """'Source 2 of 4' (only once the first source did not work, owner: "checking sources 1 of 7" when it was just opening), then 'Can take a moment'
    once the wait is long. No clock: nothing counts up on the card any more (owner, 2026-12-04)."""
    parts=[t('Source %s of %s')%tuple(choice.split('/'))] if choice and not choice.startswith('1/') else []
    if slow:parts.append(t('Can take a moment'))
    return ' · '.join(parts)


STEADY_TICKS = 8   # 8 x 0.2 s of steady playback


EARLY='KodiIOS.SportsOpeningEarly'     # '1' while a card opened by the game page's tap waits for the play script to take it over
CANCEL='KodiIOS.SportsOpeningCancel'   # '1' when that early card was cancelled before the play script started
CARD='KodiIOS.SportsOpeningWindow'
AFTER='KodiIOS.SportsOpeningAfter'   # 'game' or 'again': the button that closed a failed card (Windows reopens the game page with it)
LOOK=9004                          # Look again, only on the Windows card


def open_early(game,home):
    """The card opened by the tap itself, from the game the page already shows (owner, 2026-12-06: after Stream the card must be instant, not after the lookup).
    The play script (sports_jet.run_script) takes it over when it starts: its own card is shown first and this one closes behind it, so nothing flashes."""
    home.clearProperty(CANCEL)
    card=Opening({'game':game if isinstance(game,dict) else {}},home)
    card.early=True
    home.setProperty(EARLY,'1')
    try:card.open()
    except Exception:
        home.clearProperty(EARLY)
        raise
    return card


def drop_early(home):
    """The start was refused or failed before the play script took the card: close it."""
    window=home.getProperty(CARD)
    home.clearProperty(EARLY)
    if window:
        try:
            import xbmc
            xbmc.executebuiltin('Dialog.Close(%s,true)'%window)
        except Exception:pass


class Opening:
    def __init__(self,source,home):
        self.source,self.home=source,home
        self.early=False;self.window_id=''
        self.owner=source.get('native_owner','')
        self.ready=threading.Event();self.closed=threading.Event()
        self.started=threading.Event();self.cancelled=False;self.dismissed=threading.Event();self.failed=False
        self.began=time.monotonic()
        self.stage_text=t(OPENING_STAGE)
        self.total=len(source.get('native_queue') or [])

    def open(self):
        import xbmc,xbmcgui,xbmcvfs
        parent=self;taking=False
        if not self.early and self.home.getProperty(EARLY):
            # the tap already opened a card: this one is shown over it and the early one closes behind (its tick sees the mark gone)
            taking=True
            if self.home.getProperty(CANCEL):
                self.home.clearProperty(CANCEL);self.home.clearProperty(EARLY);self.cancelled=True;return
        class Surface(xbmcgui.WindowXMLDialog):
            def onInit(self):
                self.setProperty('matchup',matchup(parent.source))
                for key,value in details(parent.source).items():self.setProperty(key,value)
                self.setProperty('at','at')
                self.setProperty('stage',parent.stage_text);self.setProperty('sub',sub_text(0,parent.choice()) or t(STEPS[0]));self.setProperty('step','1')
                parent.window_id=str(xbmcgui.getCurrentWindowDialogId())
                try:parent.home.setProperty(CARD,parent.window_id)   # sports_presence.close_stale_card
                except Exception:pass
                parent.ready.set()
            def onClick(self,control):
                if control==page.CANCEL:parent.cancel()
                elif control in (page.BACK,LOOK):   # Windows card (migration/windows/ui/sportsopening.py): Back to the game / Look again; the game page reads which (sports_game)
                    try:parent.home.setProperty(AFTER,'again' if control==LOOK else 'game')
                    except Exception:pass
                    parent.dismissed.set()
            def onAction(self,action):
                if action.getId() in (9,10,92,110,13):parent.cancel()   # 13: Stop. The router takes a Stop it only hears of for a source that failed, and tries the next
        class Observer(xbmc.Player):
            def onAVStarted(self):
                if parent.owner and parent.home.getProperty(OWNER)!=parent.owner:return
                import sports_jet
                sports_jet.log('sports: opening surface observed AV start %.3fs after dispatch'%(time.monotonic()-parent.began))
                parent.started.set()
        self.observer=Observer()
        here=os.path.dirname(os.path.dirname(os.path.dirname(xbmcvfs.translatePath(__file__))))
        try:
            self.window=Surface(page.WINDOW,here,'Default','1080i')
        except RuntimeError:
            xbmcvfs.listdir(xbmcvfs.translatePath('special://skin/portrait/'))
            self.window=Surface(page.WINDOW,here,'Default','1080i')
        self.window.show()
        until=time.monotonic()+5
        while not self.ready.is_set() and time.monotonic()<until:
            xbmc.sleep(50)
        if not self.ready.is_set():
            if taking:self.home.clearProperty(EARLY)
            self.close();raise RuntimeError('Sports opening surface did not initialize')
        if taking:self.home.clearProperty(EARLY)   # now the early card may go: this one is up over it
        before = [xbmc.getInfoLabel('Player.Filenameandpath')]   # what was playing when this card opened: it is not the game
        steady = [0]
        def playing_now():
            # Owner log 7481976b (iPhone 16, build 987): a Loop stream played for 8 s behind this card and Kodi never called onAVStarted ("OutputPicture - timeout waiting
            # for buffer"), so the card stayed over the video until Cancel was tapped. A different file playing video, not buffering, for 1.5 s in a row closes it too.
            try:
                ok = xbmc.getCondVisibility('Player.HasVideo + Player.Playing + !Player.Caching') and xbmc.getInfoLabel('Player.Filenameandpath') != before[0]
            except Exception:
                ok = False
            if ok:
                # Owner log 3d2571b0 (iPhone 16, build 1072): the card closed 6.8 s after the tap while the first picture came 10 s later, leaving the Sports page showing for no reason.
                # "Playing" is true before the first picture; the playback clock moving is what the picture needs.
                try:
                    ok = float(xbmc.Player().getTime()) > 0.4
                except Exception:
                    ok = True
            steady[0] = steady[0] + 1 if ok else 0
            return steady[0] >= STEADY_TICKS
        def tick():
            while not self.closed.wait(.2):
                if self.early and not self.home.getProperty(EARLY):   # the play script's card is up: this one has done its job
                    self.close();return
                if self.owner and self.home.getProperty(OWNER)!=self.owner:
                    self.close();return
                if not self.started.is_set() and playing_now():
                    import sports_jet
                    sports_jet.log('sports: opening surface closed by the player state %.3fs after dispatch (no AV start was reported)'%(time.monotonic()-self.began))
                    self.started.set()
                if self.started.is_set():self.close();return
                try:   # this card is the loader: Crew's own busy circle drew over its text (owner, build 618)
                    for name in ('busydialognocancel','busydialog'):
                        if xbmc.getCondVisibility('Window.IsVisible(%s)'%name):xbmc.executebuiltin('Dialog.Close(%s,true)'%name)   # without its fade, in which Kodi throws keys away
                except Exception:pass
                if self.failed:continue
                elapsed=time.monotonic()-self.began;slow=elapsed>=SLOW
                self.window.setProperty('stage',t('Trying another source') if self.choice() and not self.choice().startswith('1/') else self.stage_text)
                try:step=step_of(xbmc.getCondVisibility('Player.HasMedia'),xbmc.getCondVisibility('Player.HasVideo'))
                except Exception:step=1
                self.window.setProperty('step',str(step))
                text=sub_text(elapsed,self.choice(),slow)
                self.window.setProperty('sub',text or t(SLOW_NOTICE if elapsed>=SLOW_NOTICE_AFTER else STEPS[step-1]))
        threading.Thread(target=tick,daemon=True).start()
        threading.Thread(target=self.crests,daemon=True).start()

    def cancel(self):
        import xbmc
        self.cancelled=True
        if self.early and self.home.getProperty(EARLY):self.home.setProperty(CANCEL,'1')   # the play script has not started yet: it must not
        if self.owner and self.home.getProperty(OWNER)==self.owner:
            self.home.clearProperty(OWNER)
            __import__('p2p_leave').stop(xbmc)
        self.close()

    def wait(self,timeout=45):
        import xbmc
        until=time.monotonic()+timeout
        while not self.closed.is_set() and not self.started.is_set() and time.monotonic()<until:
            xbmc.sleep(100)
        if not self.started.is_set() and not self.closed.is_set():self.cancel()

    def stage(self,text):
        """The stage line (the router's and the player's words, short and plain); the clock and the source count are added by the tick."""
        self.stage_text=text
        if not self.closed.is_set() and not self.failed and hasattr(self,'window'):self.window.setProperty('stage',text)

    def choice(self):
        """'n/m' of the source being tried, from the router (Home property), '' when there is only one."""
        try:
            value=self.home.getProperty('KodiIOS.SportsOpeningChoice') or ''
            n,m=value.split('/');return value if int(m)>1 and 0<int(n)<=int(m) else ''
        except (ValueError,AttributeError):
            return ''

    def crests(self):
        """The crests already on the phone (the hub and the lists fetched them), given to the card as they are found; the team's code shows until then."""
        if os.name=='nt':   # Windows: the owner wants the real logos on this card, so they are fetched now, and the log says what happened to each
            try:
                import xbmc,xbmcvfs
                game=enrich(game_of(self.source))
                fetch_crests(xbmcvfs.translatePath('special://profile/'),{side:crest_url(game.get(side) or {}) for side in ('away','home')},
                             lambda side,path:None if self.closed.is_set() else self.window.setProperty(side+'.logo',path),lambda text:xbmc.log(text,xbmc.LOGINFO))
            except Exception as error:
                try:
                    import xbmc;xbmc.log('sports: opening crests: failed (%s)'%type(error).__name__,xbmc.LOGINFO)
                except Exception:pass
            return
        try:
            import xbmcvfs,sports_logos,sports_rows
            profile=xbmcvfs.translatePath('special://profile/')
            game=enrich(game_of(self.source));urls=[crest_url(game.get(side) or {}) for side in ('away','home')]
            found=sports_logos.crests(profile,urls)
            if found and not self.closed.is_set():
                for key,value in details(self.source,found).items():
                    if key.endswith('.logo') and value:self.window.setProperty(key,value)
        except Exception:pass

    def fail(self,wait=60):
        """Every source failed: say so on the card (one button, Back to Sports) and wait for it, at most `wait` seconds. Returns True when the card was shown."""
        if self.closed.is_set() or self.cancelled or not hasattr(self,'window'):return False
        self.failed=True
        try:
            self.window.setProperty('stage',FAILED_STAGE);self.window.setProperty('sub',FAILED_SUB);self.window.setProperty('tried',str(self.total));self.window.setProperty('failed','1')
            try:__import__('live_opening_ring').focus(self.window,LOOK if wide_page.wide() else page.BACK)   # Windows: Look again is the first button (approved Windows card, board C)
            except Exception:pass
        except Exception:return False
        self.dismissed.wait(wait)
        return True

    def close(self):
        if self.closed.is_set():return
        self.closed.set()
        try:
            if self.home.getProperty(CARD)==self.window_id:self.home.clearProperty(CARD)   # only this card's own mark: a newer card's stays
        except Exception:pass
        if hasattr(self,'window'):self.window.close()
        self.observer=None

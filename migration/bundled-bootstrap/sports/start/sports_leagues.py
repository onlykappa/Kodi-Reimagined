"""The approved Sports Leagues list. Data and ordering come only from the shared Sports contract/provider."""
import os
import re
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0,os.path.join(HERE,'resources','lib'))
import choice_sheet
import page_wait
import sports_model as sm
import sports_provider
import sports_leagues_page as page
import sports_filter as sf
import wide_page
from reimagined_words import t

_CACHE = None
BACK_KEYS = (9,10,92,110)


def _lines(text, width):
    words = ' '.join(word[n:n+width] for word in text.split() for n in range(0,len(word),width))
    return choice_sheet.lines(words,width)


ORDER_FILE = 'leagues-order.json'


def _order_path():
    import xbmcvfs
    return os.path.join(xbmcvfs.translatePath('special://profile/'), 'addon_data', 'service.kodi.ios.bootstrap', ORDER_FILE)


def saved_order():
    """The league codes in the order the last settled page showed them ([] when none): the first frame uses it so tiles do not reorder 3 s later."""
    try:
        import json
        with open(_order_path(), encoding='utf-8') as handle:
            codes = json.load(handle)
        return [str(c) for c in codes] if isinstance(codes, list) else []
    except Exception:
        return []


def keep_order(rows):
    try:
        import json
        codes = [r['code'] for r in rows if r.get('code')]
        path = _order_path()
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, 'w', encoding='utf-8') as handle:
            json.dump(codes, handle)
    except Exception:
        pass


def catalog():
    """Every league the app knows, with no times: what the Windows page draws at once while the real list loads (it opened blank for ~22 s).
    Ordered as the last settled page showed them (a far-future 'next' only carries the rank; no time is shown for a placeholder)."""
    import sports_espn
    rank = {c: n for n, c in enumerate(saved_order())}
    return [{'code':c,'name':n,'sport':sport,'live':0,'next':(4000000000 + rank[c]) if c in rank else None,'placeholder':True}
            for c,n,sport,*_ in sports_espn.LEAGUES]


def saved_logos(leagues):
    """The league logos already saved on this device (no network), keyed by league code; {} when there are none or anything fails."""
    try:
        import sports_logos
        import xbmcvfs
        profile = xbmcvfs.translatePath('special://profile/')
        found = {l['code']: sports_logos.cached(profile, l['code']) for l in leagues}
        return {code: path for code, path in found.items() if path}
    except Exception:
        return {}


def model(leagues, updated, now, offset, state='ready', logos=None, pad=False):
    """Flat grouped rows for Kodi; order, live counts and next-game wording remain the shared helpers' decisions."""
    props = {'state':state,'subtitle':'%s · %s' % (sm.count_text(len(leagues),'league'),
             sm.updated_text(updated,now,offset).lower()) if updated else t('Updating'),
             'error.title':'','error.text.0':'','error.text.1':'','empty.text':''}
    rows = []
    for sport, entries in sm.order_leagues(leagues):
        for n, league in enumerate(entries):
            live, nxt = ('','') if league.get('placeholder') else sm.league_detail(league,now,offset)
            plain = ' · '.join(s for s in (live,nxt) if s) or (t('Updating times…') if league.get('placeholder') else t('Nothing coming up'))
            detail = ' · '.join(s for s in ('[COLOR FFFF453A]%s[/COLOR]'%live if live else '',nxt) if s) or plain
            title_lines,detail_lines = _lines(league['name'],22),_lines(plain,30)
            form = page.FORMS.index((title_lines,detail_lines))
            rows.append({'league':league,'sport':t(sport) if n==0 else '',
                         'sport.count':sm.count_text(len(entries),'league') if n==0 else '',
                         'firstsport':'true' if not rows else '', 'code':league['code'],'title':league['name'],
                         'logo':(logos or {}).get(league['code'],''),
                         'live':live,'next':nxt,'detail':detail,'form':str(form),
                         'pos':'only' if len(entries)==1 else 'first' if n==0 else 'last' if n==len(entries)-1 else 'mid'})
        while pad and len(rows)%3:   # Windows: every sport starts a new line of three tiles, so a tile's column is its slot number mod 3
            rows.append({'league':None})
    groups,seen = [],{}
    for n,row in enumerate(rows):   # Windows grid: three tiles to a line inside each sport (sports_filter.grid_nav); the phone page ignores these
        if row['league'] is None:
            continue
        sport_of = row['league']['sport']
        if sport_of not in seen:
            seen[sport_of] = []
            groups.append(seen[sport_of])
        seen[sport_of].append(n)
    nav = sf.grid_nav(groups)
    for n in range(page.SLOTS):
        row = rows[n] if n<len(rows) else {}
        for key in ('sport','sport.count','firstsport','code','title','logo','live','next','detail','form','pos'):
            props['row.%d.%s'%(n,key)] = row.get(key,'')
        for key in ('col','lf','rt','up','dn'):
            props['row.%d.%s'%(n,key)] = nav.get(n,{}).get(key,'')
    if state=='loading' and not rows:
        for n in range(3):
            props['row.%d.form'%n]='0'
            props['row.%d.pos'%n]='first' if n==0 else 'last' if n==2 else 'mid'
    elif state=='error':
        props.update(subtitle=t('Not updated'),**{'error.title':t('Can’t load leagues right now'),
                     'error.text.0':t('The sports add-ons didn’t answer.'),
                     'error.text.1':t('Check the connection, then try again.')})
    elif not rows:
        props['empty.text']=t('No leagues listed')
    return props,rows


def open_league(code, log):
    """Until the separately owned league page is installed and registered, a tap only logs its contract route."""
    log('sports: league %s'%code)
    import default as dispatcher
    if (not re.fullmatch(r'[A-Za-z0-9_-]+',str(code)) or 'sports_league' not in dispatcher.PAGES or
            not os.path.isfile(os.path.join(HERE,'sports_league.py'))):
        return
    import xbmc
    xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,sports_league,%s)'%code)


DESK_RELOAD_EVERY=60   # Windows: seconds between real data reloads while the Leagues page is open

def run(args=(), provider=None, clock=time.time, on_league=None, seed=None):
    import xbmc
    import xbmcgui
    import xbmcvfs
    import diagnostics
    global _CACHE
    import page_clock
    clock_now = page_clock.Clock('leagues', lambda text: xbmc.log('Kodi iOS Sports: ' + text, xbmc.LOGINFO))
    provider = provider or sports_provider.get()
    clock_now.lap('provider')
    on_league = on_league or open_league
    log = lambda text:xbmc.log(text,xbmc.LOGINFO)

    class Leagues(xbmcgui.WindowXMLDialog):
        def onInit(self):
            if hasattr(self,'stop'):return  # A child page returning keeps the list's focus and its one timer.
            self.stop = threading.Event()
            self.lock = threading.Lock()
            self.fetching = False
            self.failed = False
            self.data = seed if seed is not None else _CACHE
            self.logos = saved_logos(self.data[0] if self.data is not None else (catalog() if wide_page.wide() else []))   # the saved logos are there from the first frame: no letter badge that turns into a logo a moment later (owner: tiles turn to boxes)
            self.draw()
            clock_now.lap('rows drawn')
            clock_now.done('first frame' if self.data is not None else 'opened empty (nothing saved to draw)')
            self.refresh(reload=False)
            import sports_fresh
            sports_fresh.start(provider,self.stop,lambda:self.refresh(reload=False))
            def tick():
                monitor=xbmc.Monitor()
                last=clock()
                reloaded=clock()
                while not page_wait.idle(self.stop,monitor,1):
                    if wide_page.wide() and clock()-reloaded>=DESK_RELOAD_EVERY:   # Windows: the data itself is re-read every minute while the page is open, so "N live" and the next-game lines do not go stale (PC test 2026-12-17: "Updated 9 min ago" at 17:01)
                        reloaded=clock()
                        self.refresh()
                    if clock()-last>=30:
                        with self.lock:
                            if self.stop.is_set():return
                            self.draw()
                        last=clock()
            threading.Thread(target=tick,daemon=True).start()

        def draw(self,error=None):
            if error is not None:self.failed=error
            leagues,updated = self.data if self.data is not None else ([],0)
            state = 'error' if self.failed and self.data is None else 'ready' if self.data is not None else 'loading'
            if self.data is None and state == 'loading' and wide_page.wide():
                try:   # Windows: the leagues and their logos are on screen at once, only the times wait (owner 2026-12-17)
                    leagues,state = catalog(),'ready'
                except Exception:
                    pass
            props,self.rows = model(leagues,updated,clock(),sm.device_offset(clock()),state,logos=self.logos,pad=wide_page.wide())
            props.update(sf.edit_state(provider))
            if props.get('empty.text') and sf.none_selected(provider):
                props['empty.text'] = sf.NONE_TITLE + '. ' + sf.NONE_TEXT
            if wide_page.wide():   # Windows: set only the properties that changed, so the 30 s tick and the 60 s reload do not make Kodi re-lay-out every tile for the same text (owner: Leagues hitches while scrolling)
                shown=getattr(self,'shown',None)
                if shown is None:shown=self.shown={}
                for key,value in props.items():
                    if shown.get(key)!=value:
                        shown[key]=value
                        self.setProperty(key,value)
                for key in [k for k in shown if k not in props]:
                    del shown[key]
                    self.setProperty(key,'')
            else:
                for key,value in props.items():self.setProperty(key,value)

        def refresh(self, reload=True):
            with self.lock:
                if self.fetching:return
                self.fetching=True
            def fetch():
                global _CACHE
                try:
                    if reload:provider.refresh()
                    data=(provider.leagues(),provider.overview()['updated'])
                    with self.lock:
                        if self.stop.is_set():return
                        self.data=_CACHE=data
                        self.draw(error=False)
                        if wide_page.wide():
                            keep_order(self.rows)
                    # Real league logos: fetched once, kept on the phone; the rows draw first and gain them a moment later.
                    try:
                        import sports_logos
                        found=sports_logos.paths(xbmcvfs.translatePath('special://profile/'),[l['code'] for l in data[0]])
                        with self.lock:
                            if not self.stop.is_set():
                                self.logos={**self.logos,**{c:p for c,p in found.items() if p}}   # keep a logo already on screen when a refresh could not fetch it (it blanked the tile on the next redraw)
                                self.draw()
                    except Exception as error:
                        log('sports: league logos: %s'%type(error).__name__)
                except Exception as error:
                    log('sports: leagues refresh: %s: %s'%(type(error).__name__,diagnostics.error_text(error)))
                    with self.lock:
                        if not self.stop.is_set():self.draw(error=True)
                finally:
                    with self.lock:self.fetching=False
            threading.Thread(target=fetch,daemon=True).start()

        def onClick(self,ident):
            if ident==page.BACK:self.finish()
            elif ident in (page.REFRESH,page.RETRY):self.refresh()
            elif ident==page.edit_button.ID:
                import sports_edit
                if sports_edit.run():self.refresh(reload=False)
            elif page.ROW<=ident<page.ROW+page.SLOTS*len(page.FORMS):
                n=(ident-page.ROW)//len(page.FORMS)
                with self.lock:league=self.rows[n]['league'] if n<len(self.rows) else None   # a padding slot (Windows) has none
                if league is not None:on_league(league['code'],log)

        def onAction(self,action):
            import gesture_note
            if not hasattr(self,'_gestures'):self._gestures=gesture_note.Tracker(lambda text:__import__('xbmc').log(text,__import__('xbmc').LOGINFO))
            self._gestures.feed(action)
            if action.getId() in BACK_KEYS:self.finish()

        def finish(self):
            with self.lock:
                self.stop.set()
                self.close()

    try:window=Leagues(page.WINDOW,HERE,'Default','1080i')
    except RuntimeError:
        xbmcvfs.listdir(os.path.join(xbmcvfs.translatePath('special://skin/'),'portrait')+'/')
        window=Leagues(page.WINDOW,HERE,'Default','1080i')
    import page_cover
    with page_cover.covering():   # the window under this opaque page stops drawing while it is open
        window.doModal()
    if hasattr(window,'stop'):window.stop.set()
    del window


if __name__=='__main__':run(sys.argv[1:])

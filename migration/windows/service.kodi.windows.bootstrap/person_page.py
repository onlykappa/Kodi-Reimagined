"""The person page (board person-01, approved by Sir 2026-12-26; ui/person.py draws IOSPerson.xml). A click on someone under Starring or Crew opens it.

It lies on top of the page it came from, so Back finds that page as it was, on the same person. A title opens its normal page and Back walks back one step at a time. Kodi has only one
film page and one Videos window, so the steps are kept here (Walk): each script waits under what it opened and shows its page again when that is closed. A person opened further
along is a script of its own; HOLD says whose turn it is, so only the last one acts. Compatible with Kodi's embedded Python 3.8."""
import json
import os
import threading
import time

import person_data as pd

PAGE = 'KodiIOS.Person.'
HOLD = PAGE + 'Hold'                 # the script whose turn it is
GONE = PAGE + 'Gone'                 # the person went somewhere else entirely: nobody opens a page again
PAGES_ROOT = 'plugin://plugin.video.themoviedb.helper/'
SHOW_PAGE = PAGES_ROOT + '?info=seasons&tmdb_type=tv&tmdb_id=%s'
FILM_PLAY = PAGES_ROOT + '?info=play&tmdb_type=movie&tmdb_id=%s'
STEPS = 'KodiWindows.StepPage'        # a finger's stroke moves this page row by row, as on Home (input_feel.py)
BACK, MORE, SHUT, SHUT_BESIDE = 9001, 9101, 9111, 9098
LISTS = {9201: 'best', 9202: 'films', 9203: 'shows', 9204: 'worked'}


class Walk:
    """One person's page and what is opened from it. `kodi` does the talking (tests give their own)."""

    def __init__(self, kodi, under=None):
        self.kodi, self.under = kodi, under                 # under: the film whose page this one lies on
        self.replaced = False                                # that film page had to be closed for another one
        self.token = kodi.token()
        self.origin = kodi.place()

    def run(self):
        before = self.kodi.get(HOLD)
        self.kodi.set(HOLD, self.token)          # from now to the end it is this script's turn; whoever is under it waits
        try:
            self._steps()
        finally:
            self.kodi.set(HOLD, before)

    def _steps(self):
        while True:
            action = self.kodi.page()
            if not action:
                if self.replaced:                            # Back to the film page this person was opened from
                    self._away(lambda: self.kodi.film_again(self.under))
                return
            kind, ident = action
            if self.under and not self.replaced:
                self.replaced = True
                opened = self._away(lambda: (self.kodi.close_film(), self._open(kind, ident))[1])
            else:
                opened = self._away(lambda: self._open(kind, ident))
            if not opened:
                return

    def _away(self, act):
        """Do something that covers or replaces this page, then wait for anyone further along. False when the person has left."""
        began = self.kodi.now()
        here = act() is not False
        while self.kodi.get(HOLD) not in (self.token, ''):
            if self.kodi.sleep(.15):
                return False
        gone = float(self.kodi.get(GONE) or 0)
        if not here:
            self.kodi.set(GONE, str(self.kodi.now()))
        return here and gone < began

    def _open(self, kind, ident):
        if kind == 'movie':
            self.kodi.film(ident)
            return self._after_film()
        return self._visit(ident)

    def _after_film(self):
        """The film page is closed. Its Play closes it too: then this page waits for the end of the video, and comes back only where it was opened."""
        quiet = 0.0
        while quiet < .6:
            if self.kodi.get(HOLD) != self.token:            # another person's page opened from there: theirs is the next step back
                quiet = 0.0
            elif self.kodi.busy():
                quiet = 0.0
            else:
                quiet += .15
            if self.kodi.sleep(.15):
                return False
        return self.kodi.place() == self.origin

    def _visit(self, ident):
        """A show's page is a page of the Videos window: open it, and wait until Back leads here again."""
        self.kodi.show(ident)
        arrived, last, away, waited = False, '', 0.0, 0.0
        while True:
            if self.kodi.sleep(.3):
                return False
            if self.kodi.get(HOLD) != self.token or self.kodi.busy():
                away = 0.0
                continue
            place = self.kodi.place()
            window, path = place
            if not arrived:
                waited += .3
                if window == 'videos' and path and place != self.origin:
                    arrived, last = True, path
                elif waited > 20:
                    return True                              # it never opened: the page is shown again
                continue
            if place == self.origin:
                # From Home: only when Back came from the show itself. Someone who went on from there and pressed Home wants Home.
                return self.origin[0] == 'videos' or pd.number(last) == str(ident)
            if window == 'videos':
                away = 0.0
                last = path or last
            else:
                away += .3
                if away > 3:
                    return False


class Kodi:
    def __init__(self, data):
        import xbmc
        import xbmcgui
        self.xbmc, self.gui, self.data = xbmc, xbmcgui, data
        self.home, self.monitor = xbmcgui.Window(10000), xbmc.Monitor()
        self.spot = {}

    def token(self):
        return '%x' % (id(self) ^ int(time.time() * 1000))

    now = staticmethod(time.time)

    def get(self, key):
        return self.home.getProperty(key)

    def set(self, key, value):
        self.home.setProperty(key, value) if value else self.home.clearProperty(key)

    def sleep(self, seconds):
        return self.monitor.waitForAbort(seconds)

    def place(self):
        videos = self.xbmc.getCondVisibility('Window.IsActive(videos)')
        return ('videos', self.xbmc.getInfoLabel('Container.FolderPath')) if videos else (str(self.gui.getCurrentWindowId()), '')

    def busy(self):
        """A video, a box on top or a list still loading: not the moment to say where the person is."""
        return bool(self.xbmc.getCondVisibility('Player.HasVideo | System.HasActiveModalDialog | Window.IsActive(busydialog) | Window.IsActive(busydialognocancel) | Container.IsUpdating'))

    def close_film(self):
        self.xbmc.executebuiltin('Dialog.Close(movieinformation,true)', True)
        for _ in range(20):
            if not self.xbmc.getCondVisibility('Window.IsVisible(movieinformation)') or self.sleep(.05):
                return

    def film(self, ident):
        self.gui.Dialog().info(self.data.film(ident, self.gui))

    def film_again(self, under):
        """The film page this person was opened from, on the same person in the same row."""
        threading.Thread(target=self._to_person, args=(under,), daemon=True).start()
        self.gui.Dialog().info(self.data.film(under.get('id') or self.data.find(under), self.gui, under.get('path')))

    def _to_person(self, under):
        row, at = under.get('row'), under.get('at')
        if not row or not at:
            return
        opened, focus = 0, None
        for _ in range(80):
            if self.sleep(.15):
                return
            if not self.xbmc.getCondVisibility('Window.IsActive(movieinformation)'):
                if opened:
                    return
                continue
            opened += 1
            now = self.xbmc.getInfoLabel('System.CurrentControlID')
            focus = now if opened <= 3 else focus
            if now != focus:                     # a key was pressed meanwhile: the person is somewhere else on the page
                return
            if opened > 3 and self.xbmc.getCondVisibility('Integer.IsGreaterOrEqual(Container(%s).NumItems,%s) + !Container(%s).IsUpdating' % (row, at, row)):
                self.xbmc.executebuiltin('SetFocus(%s,%d,absolute)' % (row, int(at) - 1))
                return

    def show(self, ident):
        # Inside the Videos window the next page keeps the way back to this one; from anywhere else the window is opened, and Back leaves it again.
        path = SHOW_PAGE % ident
        self.xbmc.executebuiltin('Container.Update(%s)' % path if self.place()[0] == 'videos' else 'ActivateWindow(Videos,%s,return)' % path)

    def page(self):
        return page(self.xbmc, self.gui, self.data, self.spot)


class Data:
    """The person's answer from TMDb, read once on a thread while the page already shows the name and the photo."""

    def __init__(self, ident, name, photo, role, crew, get, words, month, today, language=''):
        self.ident, self.name, self.photo, self.role, self.crew = ident, name, photo, role, crew
        self.get, self.t, self.month, self.today, self.language = get, words, month, today, language or 'en'
        self.props, self.rows, self.story, self.failed, self.ready = {}, {}, '', False, threading.Event()
        self.fit, self.story_lines = (pd.STORY_SIZE, pd.STORY_W), pd.STORY_LINES       # a phone's story box is narrower (person_phone_page.py)

    def load(self):
        self.ready.clear()
        self.failed = False
        try:
            if not self.ident:
                raise ValueError('no number')
            found = self.get('/person/%s' % self.ident, {'append_to_response': 'combined_credits'})
            role = self.role if self.crew and self.role else self.t('Actor')
            self.name = found.get('name') or self.name
            self.photo = self.photo or (pd.IMAGE + 'h632' + found['profile_path'] if found.get('profile_path') else '')
            self.story = str(found.get('biography') or '').strip()
            rows = pd.titles(found, self.crew)
            top = pd.best(rows, self.crew, self._place) if len(rows) > 3 else []
            with_logos(top, self.get, self.language)
            self.rows = pd.layout(rows, top)
            self.props = {'facts': pd.facts(role, found, self.today, self.t, self.month), 'story': self.story or self.t('No life story available yet.'),
                          'none': '' if self.story else '1', 'more': '1' if pd.lines(self.story, *self.fit) > self.story_lines else ''}
        except Exception:        # no internet, no answer, or one that cannot be read
            self.failed = True
        finally:
            self.ready.set()

    def _place(self, show):
        try:
            return pd.cast_place(self.get('/tv/%s/aggregate_credits' % show, {}), self.ident)
        except Exception:
            return None

    def find(self, under):
        """The TMDb number of a film page that came without one (a film of the person's own library), or ''."""
        try:
            if under.get('imdb'):
                rows = self.get('/find/%s' % under['imdb'], {'external_source': 'imdb_id'}).get('movie_results')
            else:
                rows = self.get('/search/movie', {'query': under.get('title', ''), 'year': under.get('year', '')}).get('results')
            return str(rows[0]['id']) if rows else ''
        except Exception:
            return ''

    def film(self, ident, gui, path=''):
        """The film as Kodi's film page wants it; with no answer from TMDb, what this page knows."""
        known = next((r for rows in self.rows.values() for r in rows if r['kind'] == 'movie' and str(r['id']) == str(ident)), {})
        try:
            found = {} if not ident else self.get('/movie/%s' % ident, {'append_to_response': 'credits,images', 'include_image_language': '%s,en,null' % self.language})
        except Exception:
            found = {}
        name, date = found.get('title') or known.get('title') or '', found.get('release_date') or known.get('date') or ''
        item = gui.ListItem(name, offscreen=True)
        item.setPath(path or FILM_PLAY % ident)
        picture = lambda key, size, fallback: pd.IMAGE + size + found[key] if found.get(key) else fallback
        art = {'poster': picture('poster_path', 'w500', known.get('poster', '')), 'fanart': picture('backdrop_path', 'w1280', known.get('fanart', '')),
               'clearlogo': pd.logo(found.get('images') or {}, self.language)}
        item.setArt({k: v for k, v in art.items() if v})
        for key, value in (('tmdb_id', str(ident)), ('tmdb_type', 'movie'), ('IsPlayable', 'true')):
            item.setProperty(key, value)
        tag = item.getVideoInfoTag()
        tag.setMediaType('movie')
        tag.setTitle(name)
        tag.setUniqueIDs(dict({'tmdb': str(ident)}, **({'imdb': found['imdb_id']} if found.get('imdb_id') else {})), 'tmdb')
        tag.setPlot(found.get('overview') or '')
        if date[:4].isdigit():
            tag.setYear(int(date[:4]))
            tag.setPremiered(date)
        crew = (found.get('credits') or {}).get('crew') or []
        jobs = lambda *names: list(dict.fromkeys(c.get('name') for c in crew if c.get('job') in names and c.get('name')))
        tag.setGenres([g['name'] for g in found.get('genres') or [] if g.get('name')])
        tag.setDirectors(jobs('Director'))
        tag.setWriters(jobs('Writer', 'Screenplay', 'Story'))
        tag.setStudios([s['name'] for s in (found.get('production_companies') or [])[:3] if s.get('name')])
        if found.get('runtime'):
            tag.setDuration(int(found['runtime']) * 60)
        if found.get('vote_average'):
            tag.setRating(float(found['vote_average']), int(found.get('vote_count') or 0), 'tmdb', True)
        return item


def with_logos(rows, get, language):
    from concurrent.futures import ThreadPoolExecutor

    def one(row):
        try:
            row['logo'] = pd.logo(get('/%s/%s/images' % (row['kind'], row['id']), {'include_image_language': '%s,en,null' % language}), language)
        except Exception:
            row['logo'] = ''
    if rows:
        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(one, rows))


def items(rows, kind, say, gui):
    out = []
    for row in rows:
        item = gui.ListItem(row['title'], offscreen=True)
        if kind == 'best':
            word = say('Show', 'one series') if row['kind'] == 'tv' else say('Film', 'one film')
            item.setLabel2(' \u00b7 '.join(x for x in (row['part'], word, row['year']) if x))
            item.setArt({k: v for k, v in (('fanart', row['fanart'] or row['poster']), ('clearlogo', row.get('logo', ''))) if v})
        else:
            item.setLabel2(row['year'])
            item.setArt({'poster': row['poster']} if row['poster'] else {})
        item.setProperty('open', json.dumps([row['kind'], str(row['id'])]))
        out.append(item)
    return out


def page(xbmc, gui, data, spot):
    """Show the page. None for Back, or ('movie' | 'tv', number) of the title that was chosen. `spot` keeps the row and the place in it for the way back."""
    import xbmcaddon
    home = gui.Window(10000)

    class Person(gui.WindowXMLDialog):
        answer = None
        over = False

        def onInit(self):
            self.over = False
            home.setProperty(STEPS, '1')
            self.setProperty('pe.name', data.name)
            self.setProperty('pe.photo', data.photo)
            if data.ready.is_set() and not data.failed:
                self.fill()
            else:
                threading.Thread(target=self.wait, daemon=True).start()

        def wait(self):
            if data.failed:
                threading.Thread(target=data.load, daemon=True).start()
                time.sleep(.05)
            while not data.ready.wait(.2):
                if self.over:
                    return
            if not self.over:
                self.fill()

        def fill(self):
            self.setProperty('pe.name', data.name)
            self.setProperty('pe.photo', data.photo)
            self.setProperty('pe.failed', '1' if data.failed else '')
            if data.failed:
                return
            for key, value in data.props.items():
                self.setProperty('pe.' + key, value)
            first = None
            for ident, name in LISTS.items():
                rows = data.rows.get(name) or []
                self.setProperty('pe.' + name, '1' if rows else '')
                control = self.getControl(ident)
                control.reset()
                control.addItems(items(rows, name, data.t, gui))
                first = first or (ident if rows else None)
            xbmc.sleep(60)                     # the rows' places are worked out in the next frame: a row that is not shown yet cannot take the keys
            if spot.get('row') and data.rows.get(LISTS.get(spot['row'])):
                self.getControl(spot['row']).selectItem(spot['at'])
                self.setFocusId(spot['row'])
            elif self.getFocusId() in (0, BACK):
                self.setFocusId(MORE if data.props.get('more') else first or BACK)

        def sheet(self, on):
            self.setProperty('pe.sheet', '1' if on else '')
            xbmc.sleep(60)
            self.setFocusId(SHUT if on else MORE)

        def leave(self, answer=None):
            self.answer, self.over = answer, True
            self.close()

        def onClick(self, control):
            if control == BACK:
                self.leave()
            elif control == MORE:
                self.sheet(True)
            elif control in (SHUT, SHUT_BESIDE):
                self.sheet(False)
            elif control in LISTS:
                chosen = self.getControl(control).getSelectedItem()
                if chosen:
                    spot.update(row=control, at=self.getControl(control).getSelectedPosition())
                    self.leave(tuple(json.loads(chosen.getProperty('open'))))

        def onAction(self, action):
            if action.getId() in (9, 10, 92):
                self.sheet(False) if self.getProperty('pe.sheet') else self.leave()

    window = Person('IOSPerson.xml', xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'Default', '1080i')
    try:
        window.doModal()
        return window.answer
    finally:
        window.over = True
        home.clearProperty(STEPS)
        del window


def month_name(xbmc, language):
    """The month in full, from Kodi's own words (#21 is January); small letters where the language writes it so."""
    def name(number):
        word = xbmc.getLocalizedString(20 + number)
        return word if language[:2] in ('', 'en', 'de') else word.lower()
    return name


def tmdb():
    """(the language, TMDb, the words) of the app that runs this page."""
    if os.name == 'nt':
        import addon_meta
        import shared
        return addon_meta.language(), addon_meta.web(addon_meta.tmdb_key()), shared.t
    return shared_tmdb()


def shared_tmdb():
    """The same from the shared add-on's own files, on a phone and for its pages on a PC."""
    import urllib.parse
    import urllib.request
    import reimagined_words
    import source_match

    def get(path, query):
        key = source_match.tmdb_key()
        if not key:
            raise ValueError('no key')
        address = 'https://api.themoviedb.org/3%s?%s' % (path, urllib.parse.urlencode(dict(query, api_key=key)))

        def read(url):
            with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'KodiReimagined'}), timeout=8) as answer:
                return answer.read().decode('utf-8')
        return json.loads(read(address)) if path.startswith('/search/') else reimagined_words.tmdb(read, address)
    return reimagined_words.tmdb_language(), get, reimagined_words.t


def film_page(gui, ident, title='', poster=''):
    """A film's page over the page that is open (Favourites > View Details), closed again when this comes back. Kodi's own call, not TMDb Helper's call_auto: that one sends a Back
    of its own when the page closes, and after Play it met Kodi's waiting circle and called the start off."""
    language, get, words = shared_tmdb()
    data = Data(ident, '', '', '', False, get, words, None, None, language[:2])
    data.rows = {'known': [{'kind': 'movie', 'id': ident, 'title': title, 'poster': poster}]}      # shown when TMDb gives no answer
    gui.Dialog().info(data.film(ident, gui))


def run():
    import xbmc
    import xbmcgui
    home = xbmcgui.Window(10000)
    read = lambda key: home.getProperty(PAGE + key)
    ident = pd.number(read('Id'), read('Unique'), read('Path'))
    language, get, words = tmdb()
    now = time.localtime()
    data = Data(ident, read('Name'), read('Photo') or read('Thumb'), read('Role'), read('Kind') == 'crew', get, words, month_name(xbmc, language),
                (now.tm_year, now.tm_mon, now.tm_mday), language[:2])
    if os.name != 'nt':
        import person_phone_page as phone
        data.fit, data.story_lines = (phone.STORY_SIZE, 1080 - 2 * 54), phone.STORY_LINES
    under = None
    if xbmc.getCondVisibility('Window.IsVisible(movieinformation)'):
        film = lambda label: xbmc.getInfoLabel('ListItem.' + label)
        under = {'id': pd.number(film('Property(tmdb_id)'), film('UniqueID(tmdb)'), film('FileNameAndPath')), 'imdb': film('UniqueID(imdb)'), 'title': film('Title'),
                 'year': film('Year'), 'path': film('FileNameAndPath'), 'row': read('Row'), 'at': read('At')}
    threading.Thread(target=data.load, daemon=True).start()
    Walk(Kodi(data), under).run()

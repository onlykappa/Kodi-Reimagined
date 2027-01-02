"""The pictures Continue Watching's cards lack, fetched after the row is there (2026-12-31).

A card without a picture is looked up on TMDb. On the phones the listing does that itself, up to three cards of 3 s each, and the whole row is empty until then: 9 s when TMDb does not
answer, at every listing. On a PC the listing hands over all cards at once with what is known here and leaves the rest on Home (ios_continue.MISSING). This worker asks for them one at a
time, and lets the rows load once more only when something was found: the same cards in the same order.
- nothing is asked and no row loads again while a film opens or plays, or a box is open; no row loads again while the ring is in one of them;
- a title TMDb does not know is left alone for a day, one without an answer for ten minutes, also after a restart. After one without an answer the others are not tried either.
shared_jobs.py starts it. Python 3.8."""
import json
import os
import time

LOOK = 2.0            # s between two looks at the note of the listing
PACE = .25            # s between two titles
TIMEOUT = 3           # s an answer may take
NOT_FOUND, NO_ANSWER = 86400, 600      # s a title is left alone
FILE = 'continue-art-tried.json'


def key(entry):
    return '|'.join(str(entry.get(name) or '').lower() for name in ('kind', 'tvshowtitle' if entry.get('kind') == 'episode' else 'title', 'year', 'tmdb_id'))


def read(path):
    try:
        with open(path, encoding='utf-8') as handle:
            return {str(name): float(until) for name, until in json.load(handle).items()}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def write(path, tried, now):
    """Only what still counts. A file that cannot be written costs one more question after a restart."""
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + '.new', 'w', encoding='utf-8') as handle:
            json.dump({name: until for name, until in tried.items() if until > now}, handle)
        os.replace(path + '.new', path)
    except OSError:
        pass


def get(url):
    import urllib.request
    return urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': 'KodiReimagined'}), timeout=TIMEOUT).read().decode('utf-8')


def look_up(store, xbmcvfs, entry, fetch=get):
    """'found' (the next listing has more to show), 'nothing', or 'no answer'. What is found goes into the Library's saved art, where the listing reads it."""
    silent = []

    def ask(url):
        try:
            return fetch(url)
        except Exception as error:
            if getattr(error, 'code', None) != 404:      # 404 is an answer: TMDb has no such title
                silent.append(1)
            raise
    fixed = store.filler(xbmcvfs, ask, again=True)(dict(entry))
    if silent:
        return 'no answer'
    name = 'tvshowtitle' if entry.get('kind') == 'episode' else 'title'
    left = []
    store.filler(xbmcvfs, missing=left)(dict(entry))
    return 'found' if not left and (fixed.get('art') and not entry.get('art') or fixed.get(name) != entry.get(name)) else 'nothing'


def round_of(entries, tried, ask, now, wait=lambda seconds: False):
    """Asks for each title that is due. -> how many were found; None when Kodi closes."""
    found = 0
    due = [entry for entry in entries if isinstance(entry, dict) and tried.get(key(entry), 0) <= now()]
    for place, entry in enumerate(due):
        if place and wait(PACE):
            return None
        answer = ask(entry)
        if answer == 'found':
            found += 1
        elif answer == 'nothing':
            tried[key(entry)] = now() + NOT_FOUND
        else:
            tried.update((key(other), now() + NO_ANSWER) for other in due[place:])
            break
    return found


def run(kit, fetch=get, now=time.time):
    import shared_jobs
    import tab_rows
    store = kit.continue_store()[0]
    path = os.path.join(kit.state, FILE)
    tried, rows, refresh = read(path), tab_rows.home_rows(kit.xbmc), False

    def busy():
        return kit.see('Player.HasMedia') or kit.see('System.HasActiveModalDialog') or shared_jobs.opening(kit)

    def pause(seconds):
        """Between two titles; also until no film opens or plays. True when Kodi closes."""
        while True:
            if kit.gentle.waitForAbort(seconds):
                return True
            if not busy():
                return False
            seconds = LOOK
    while not kit.gentle.waitForAbort(LOOK):
        note = kit.home.getProperty(store.MISSING)
        if not (note or refresh) or busy():      # nearly always the first: Kodi is asked nothing more then
            continue
        if note:
            kit.home.clearProperty(store.MISSING)
            try:
                entries = json.loads(note)
            except ValueError:
                entries = []
            before = dict(tried)
            found = round_of(entries, tried, lambda entry: look_up(store, kit.xbmcvfs, entry, fetch), now, pause)
            if tried != before:
                write(path, tried, now())
            if found is None:
                return
            if found or tried != before:
                kit.log('continue watching: %d of %d missing pictures found' % (found, len(entries)))
            refresh = refresh or bool(found)
        if refresh and not busy() and not any(kit.see('Control.HasFocus(%d)' % row) for row in rows):
            refresh = False
            kit.home.setProperty(store.STAMP, str(int(now() * 1000)))      # part of every Continue Watching row's path

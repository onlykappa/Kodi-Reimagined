"""The stream quality picker (owner-approved mockup docs/design/stream-quality-mockups.html, DEC-096).

After Stream, with Auto select quality off, a compact card pops up over the page (owner-approved boards G, J, K of docs/design/quality-picker-v2-mockups.html, DEC-102): four boxes in
fixed places (4K, 1080p / 720p, SD), the best fit outlined in green with a BEST FIT pill; one tap on a box plays that quality and the app picks the best source for it. Nothing here names a source, a site or a release. This module is pure Python (the Kodi window is in `Sheet`, built with an injected xbmcgui):

* `model(ranked, fit)`: the four cards from the ranked candidates (what is found, size of the best one, BEST FIT, the short line);
* `props(...)`: the window properties IOSStreamQuality.xml reads;
* the two switches (Settings > Customisation > Streaming): Auto select quality, Keep my quality for a season;
* the season memory (stream-choice.json): the quality chosen for a show's season, so later episodes match it; movies are never remembered.
"""
import re
import json
import os
import threading
import time

import own_pipeline
from reimagined_words import t, thousands

WINDOW = 'IOSStreamQuality.xml'
BUCKETS = own_pipeline.BUCKETS
LABELS = {'4k': '4K', '1080p': '1080p', '720p': '720p', 'sd': 'SD'}
AUTO = 'Stream.AutoQuality'        # skin setting: on = no sheet, Best match plays by itself
NO_KEEP = 'Stream.NoSeasonKeep'    # skin setting, inverted on the page: off by default, so keeping a season's quality is on by default
FILE = 'stream-choice.json'
KEEP_MAX = 200
ROW0, CANCEL, BACK, CANCEL_BUSY = 9801, 9811, 9812, 9813        # the four boxes are 9801-9804 in the fixed order 4K, 1080p, 720p, SD
BACK_KEYS = (9, 10, 92, 216, 247, 257, 275, 61467, 61448)
BUSY_NOTE = 'Opening %s…'
HEAD = 'Tap a quality to play'
# DEC-103: the same card for Download. Only these words differ; the heading, the line under it after a tap and the word inside the tapped box.
WORDS = {'play': {'head': HEAD, 'busy': BUSY_NOTE, 'box': 'Opening\u2026'},
         'download': {'head': 'Tap a quality to download', 'busy': 'Adding %s to Drive…', 'box': 'Adding\u2026'},
         # PC 2026-12-19: a download from peers is not added to Drive
         'peers': {'head': 'Tap a quality to download', 'busy': 'Starting %s from peers\u2026', 'box': 'Starting\u2026'}}
HINT = 'Best fit is highlighted'
VPN_LINE = '\u2713 VPN protected'
AUTO_HEAD = 'Picking for you'                 # Auto select on (board 1, 2026-12-08): the same card, already opening the best fit
AUTO_BUSY = 'Opening the best fit, %s\u2026'
FINDING = 'Finding sources…'          # the card opens at once, before anything is found (the boxes fill in when the search is done)
FINDING_HINT = 'Checking for the best fit'
ENDED = {'none': ('No sources found', 'Try another one, or check Providers'),
         'failed': ('Could not start it', 'None would start. Try again soon')}
NOTE = 'Always pick for me \u00b7 Settings \u203a Streaming'
CHANGE = 'Change'                    # Download: the foot line reads "Saves to Premiumize cloud \u00b7 Change"; a tap on it opens Where downloads go (Version 1.1)
CHANGE_ID = 9814
# Board v1.2/settings-19 (Windows): the same card also says what happens next, with buttons, or lists the debrid services.
MESSAGE_IDS = (9821, 9822, 9823, 9824)
SERVICE_IDS, LIST_CANCEL = (9831, 9832, 9833), 9835
MESSAGE_KEYS = tuple(['msg', 'msg.h', 'msg.b', 'msg.size', 'msg.n', 'msg.b1', 'msg.b2', 'msg.b3', 'msg.b4', 'msg.ready']
                     + ['msg.r%d%s' % (n, part) for n in (1, 2, 3) for part in ('', '.logo', '.sub')])
CARD_UP = 'KodiIOS.CardUp'           # Home window: a card is on screen now; a card handing over to the next play waits for it
HAND_OVER_SECONDS = 5.0
CARD_LINE = 'KodiIOS.CardLine'       # Home window: the line the next card says under Finding sources (another debrid service is now in use)
LAST_CARD = []                       # what the last Stream card of this run showed (title, sub, art, meta), so a later message can stand on the same card


def again():
    """A new card for the title the last one showed, or None when this run had none."""
    if not LAST_CARD:
        return None
    title, sub, art, meta = LAST_CARD[0]
    return Sheet([], title, sub, art, meta=meta)


def message_size(heading, body):
    """The box behind a message: 's' one heading line, 'm' two heading lines, 'l' two heading lines and a long line under them."""
    if len(heading) <= 34:
        return 's'
    return 'l' if len(body) > 96 else 'm'


def waiting_line(home=None):
    """What a card that is still looking says under Finding sources: a line left for it (read once), else the debrid service it is asking. '' for the usual hint."""
    try:
        if home is None:
            import xbmcgui
            home = xbmcgui.Window(10000)
        left = home.getProperty(CARD_LINE)
        if left:
            home.clearProperty(CARD_LINE)
            return left
        import p2p_switch
        return p2p_switch.debrid_name() if p2p_switch.path(None) else ''
    except Exception:
        return ''


def save_note(line):
    """The Download card's foot line for a place: 'Saves to Premiumize cloud \u00b7 Change', or '' when there is no place line."""
    return ('%s \u00b7 %s' % (line, t(CHANGE))) if line else ''


def label(bucket):
    return LABELS.get(bucket, str(bucket))


def gb_text(gb):
    return ('%.1f GB' % gb) if gb >= 0.1 else ''


HIGH_SEEDERS, MEDIUM_SEEDERS = 50, 10      # green from 50, amber from 10, red below (owner mockup 2026-12-08)


def seeders_text(item):
    """-> (text, tone) for a source that is not stored on the service. The trackers' live seeder count ("350 seeders", tone hi / mid / lo), or the people the DHT named ("12 peers") when
    the trackers saw nobody. ('', '') for a stored source, when nothing answered (the sites' own numbers are often stale, so they are never shown), and for a zero: a tracker that
    saw nobody does not know the torrent is empty (owner iPhone 16 log fb1bd16c showed a red "0 seeders" on sources that played), so no number is better than a wrong one."""
    import p2p_switch
    if item.get('cache') == own_pipeline.CACHED or p2p_switch.with_debrid():      # board settings-14: with a debrid service in use, just the qualities
        return '', ''
    people = int(item.get('dht') or 0)
    live = item.get('live')
    count = people or (int(live[0]) if live else 0)
    if count <= 0:
        return '', ''
    tone = 'hi' if count >= HIGH_SEEDERS else 'mid' if count >= MEDIUM_SEEDERS else 'lo'
    word = ('%s peer' if count == 1 else '%s peers') if people else ('%s seeder' if count == 1 else '%s seeders')
    return t(word) % thousands(count), tone


PACK = re.compile(r'(?<![A-Za-z0-9])(?:S\d{1,2}(?![\s._-]*(?:E|x)\d)|seasons?[\s._-]*\d|complete[\s._-]*(?:series|season|collection))', re.I)
SINGLE = re.compile(r'(?<![A-Za-z0-9])(?:S\d{1,2}[\s._-]*E\d{1,3}|\d{1,2}x\d{2,3})', re.I)


# A film's source that is really several films (Collection, Trilogy, Anthology, a year range, two release years), or a single file no film weighs that much at its quality.
MOVIE_PACK = re.compile(r'(?<![A-Za-z0-9])(?:collection|trilogy|quadrilogy|tetralogy|pentalogy|duology|anthology|saga|box[\s._-]*set|(?:films?|movies)[\s._-]*pack|\d+[\s._-]*(?:films?|movies)|(?:19|20)\d\d[\s._-]*(?:-|to)[\s._-]*(?:19|20)?\d\d)(?![A-Za-z0-9])', re.I)
YEAR = re.compile(r'(?<![A-Za-z0-9])((?:19|20)\d\d)(?![A-Za-z0-9])')
CAP_GB = {'sd': 6.0, '720p': 15.0, '1080p': 40.0}      # no single film file is heavier than this at that quality; 4K has no ceiling


def is_pack(item, episode=False, film=None):
    """True for a source whose size is more than the one thing asked for. For an episode: a season pack (S01, Season 1, Complete Series) that names no single episode, and, on an
    episode's card, a name that names no episode at all (no S01E02 or 1x02), whose size is the whole torrent's. For a film: a collection (Collection, Trilogy, a year range, two
    release years) or a file heavier than any one film is at that quality (Night of the Living Dead's 62 GB SD). `film` is the request ({'title', 'year'}): a year in the film's own
    title (Blade Runner 2049, 1917, 2012) or its release year is not a second film's."""
    name = str((item or {}).get('name') or '')
    if SINGLE.search(name):
        return False
    if PACK.search(name):
        return True
    if episode:
        return bool(name)
    if MOVIE_PACK.search(name) or extra_years(name, film):
        return True
    cap = CAP_GB.get(own_pipeline.bucket_of((item or {}).get('quality')))
    return bool(cap and own_pipeline.size_gb(item or {}) > cap)


def extra_years(name, film=None):
    """True when a film's source names years beyond the film's own: with the request, any year that is not in its title or its release year; without it, two different years."""
    years = set(YEAR.findall(name))
    if not film:
        return len(years) > 1
    own = set(YEAR.findall(str(film.get('title') or ''))) | set(YEAR.findall(str(film.get('year') or '')))
    return len(years) > 1 and bool(years - own)


def pack_word(item, episode=False):
    """'Season pack' for a season's weight, 'Collection' for several films'."""
    return t('Season pack') if episode or PACK.search(str((item or {}).get('name') or '')) else t('Collection')


def model(ranked, fit=None, episode=False, film=None):
    """-> [{key, label, found, size, tag, kind, line}] for the four qualities, in order. `ranked` is the pipeline's automatic order, so the first row is what Best match
    would play: its quality carries BEST FIT. A quality with nothing found stays in
    its place, greyed (found False)."""
    best = {}
    for item in ranked:
        key = own_pipeline.bucket_of(item.get('quality'))
        if key not in best or (is_pack(best[key], episode, film) and not is_pack(item, episode, film)):      # a single file beats a pack: the card's size is what this download weighs
            best[key] = item
    top = own_pipeline.bucket_of(ranked[0].get('quality')) if ranked else None
    found = [k for k in BUCKETS if k in best]
    smallest = found[-1] if found else None
    cards = []
    for key in BUCKETS:
        item = best.get(key)
        card = {'key': key, 'label': label(key), 'found': item is not None, 'size': '', 'tag': '', 'kind': '', 'line': '', 'top': item is not None and key == top, 'seeders': '', 'tone': ''}
        if item is not None:
            card['size'] = gb_text(own_pipeline.size_gb(item))
            if card['size'] and is_pack(item, episode, film):
                card['size'] = pack_word(item, episode) + ' \u00b7 ' + card['size']     # a whole season's or collection's weight is never shown as one episode's or film's
            card['seeders'], card['tone'] = seeders_text(item)
            if key == top:        # no MAY BUFFER pill (owner, DEC-102: not in the mockup); the ranking already keeps a too-heavy quality from leading
                card['tag'], card['kind'], card['line'] = t('BEST FIT'), 'best', t('Good fit')
            elif key == smallest and len(found) > 1:
                card['line'] = t('Smallest')
            elif BUCKETS.index(key) > BUCKETS.index(top or key):
                card['line'] = t('Lighter')
            else:
                card['line'] = t('Good fit')
        cards.append(card)
    return cards


def sub_line(values, runtime=0):
    """'S02 · E03' for an episode, '1995 · 2 h 50 min' (the year, and the length when it is really known) for a film."""
    if values.get('type') == 'episode':
        try:
            return t('S%02d · E%02d') % (int(values.get('season') or 0), int(values.get('episode') or 0))
        except (TypeError, ValueError):
            return t('Episode')
    parts = []
    if values.get('year'):
        parts.append(str(values['year']))
    if runtime and runtime >= 60:
        minutes = int(runtime // 60)
        parts.append(('%d h %d min' % (minutes // 60, minutes % 60)) if minutes >= 60 else '%d min' % minutes)
    return ' · '.join(parts) or t('Movie')


def arrange(cards):
    """The boxes in screen order. Fixed (DEC-102): 4K, 1080p, 720p, SD, whatever fits best; the best fit is marked by its tag, not by its place."""
    return sorted(cards, key=lambda c: BUCKETS.index(c['key']) if c.get('key') in BUCKETS else len(BUCKETS))


def meta_line(info):
    """'★ 8.1 · 2018 · Crime / Drama' from what is known (any part may be missing), or ''."""
    info = info or {}
    parts = []
    try:
        if float(info.get('rating') or 0) > 0:
            parts.append('\u2605 %.1f' % float(info['rating']))
    except (TypeError, ValueError):
        pass
    if info.get('year'):
        parts.append(str(info['year']))
    genres = [g for g in (info.get('genres') or [])[:2] if g]
    if genres:
        parts.append(' / '.join(genres))
    return ' \u00b7 '.join(parts)


def _glow(poster):
    """The poster's colour glow file (poster_glow) when known, else ''; the work starts in the background and the next apply() picks it up."""
    try:
        import poster_glow
        return poster_glow.cached_path(str(poster or ''))
    except Exception:
        return ''


def props(cards, title, sub, auto=False, tapped=None, art=None, meta='', searching=False, verb='play', ended='', save=''):
    """The window's properties; slot N (q.N.*) is the Nth box of `arrange(cards)`. `tapped` is a quality key once the person tapped it: that box shows its spinner and "Opening…", the
    others dim and stop answering, the hint becomes "Opening 1080p…" and the footer goes. `art` and `meta` are accepted and ignored (the card sits over the page, it draws no picture)."""
    art = art or {}
    words = {k: t(v) for k, v in (WORDS.get(verb) or WORDS['play']).items()}
    out = {'title': title, 'sub': sub, 'poster': art.get('poster', ''), 'glow': _glow(art.get('poster', '')), 'busy_word': words['box'], 'head': t(FINDING) if searching else words['head'], 'hint': t(FINDING_HINT if searching else HINT), 'note': t(NOTE),
           'auto': 'on' if auto else '', 'busy': '', 'save': ''}
    if save and verb == 'download':
        out['note'], out['save'] = save_note(save), '1'      # the place this download goes to, with a way to change it
    for number, card in enumerate(arrange(cards), 1):
        base = 'q.%d.' % number
        out[base + 'label'] = card['label']
        out[base + 'off'] = '' if card['found'] else '1'
        out[base + 'tag'] = card.get('tag', '') if card['found'] else ''
        out[base + 'kind'] = card.get('kind', '') if card['found'] else ''
        out[base + 'size'] = card.get('size', '') if card['found'] else (t('Searching…') if searching else t('Not found'))
        out[base + 'on'] = '1' if tapped == card['key'] else ''
        out[base + 'seeders'] = card.get('seeders', '') if card['found'] else ''
        out[base + 'tone'] = card.get('tone', '') if card['found'] else ''
    if auto:
        out['head'] = t(AUTO_HEAD)
        out['note'], out['save'] = '', ''
    if ended in ENDED:       # the search is over and nothing can be played: the card says so and stays until Close (never a hop back to the Stream/Download question)
        out['head'], out['hint'] = [t(x) for x in ENDED[ended]]
        out['note'], out['save'] = '', ''
    if tapped:
        out['busy'] = '1'
        out['hint'] = (t(AUTO_BUSY) if auto else words['busy']) % label(tapped)
        out['note'], out['save'] = '', ''
    return out


# ---- the switches and the season memory -------------------------------------------------------------------------------------------------------------

def skin_on(setting, visible=None):
    try:
        if visible is None:
            import xbmc
            visible = xbmc.getCondVisibility
        return bool(visible('Skin.HasSetting(%s)' % setting))
    except Exception:
        return False


def auto_on(visible=None):
    import p2p_switch
    return skin_on(AUTO, visible) and not p2p_switch.peers()      # from peers the person picks: never automatic (board settings-14)


def keep_on(visible=None):
    """Keeping a season's quality is on unless the person switched it off (the page shows the inverse of the stored flag). Never from peers: the person picks each time."""
    import p2p_switch
    return not skin_on(NO_KEEP, visible) and not p2p_switch.peers()


def path(profile):
    return os.path.join(str(profile), 'addon_data', 'service.kodi.ios.bootstrap', FILE)


def _load(profile):
    try:
        with open(path(profile), encoding='utf-8') as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return {}
    return {k: v for k, v in data.items() if isinstance(v, dict)} if isinstance(data, dict) else {}


def _key(values):
    if values.get('type') != 'episode' or not values.get('tmdb') or not values.get('season'):
        return ''
    return '%s:%s' % (values['tmdb'], values['season'])


def recall(profile, values):
    """The quality chosen earlier for this episode's season, or ''. A film never has one."""
    key = _key(values)
    if not key or not profile:
        return ''
    quality = _load(profile).get(key, {}).get('q')
    return quality if quality in BUCKETS else ''


def remember(profile, values, quality, now=None):
    """Store the quality for this episode's season. Best effort; a film is never stored. The oldest entries go past KEEP_MAX."""
    key = _key(values)
    if not key or not profile or quality not in BUCKETS:
        return False
    try:
        data = _load(profile)
        data[key] = {'q': quality, 'at': int(time.time() if now is None else now)}
        for old in sorted(data, key=lambda k: data[k].get('at', 0))[:max(0, len(data) - KEEP_MAX)]:
            del data[old]
        target = path(profile)
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target + '.tmp', 'w', encoding='utf-8') as handle:
            json.dump(data, handle, separators=(',', ':'))
        os.replace(target + '.tmp', target)
        return True
    except Exception:
        return False


def banner(played, wanted='', how=''):
    """The short line shown when a play starts. how: 'auto' (Auto select), 'kept' (matched the last episode), 'picked' (tapped). '' when nothing needs saying."""
    if not played:
        return ''
    if how == 'picked':
        return '' if played == wanted or not wanted else t("Couldn't start %s. Playing in %s") % (label(wanted), label(played))
    if how == 'kept':
        return t('Playing in %s, like the last episode') % label(played) if played == wanted else t('Playing in %s') % label(played)
    return t('Playing in %s') % label(played)


# ---- the Kodi window ---------------------------------------------------------------------------------------------------------------------------------

class Sheet(object):
    """The sheet while a play is prepared. `ask()` shows it and waits for a tap -> a quality key, or
    None when cancelled. The sheet stays open on the tapped card (spinner) until `close()`. xbmcgui, xbmc and wait are injected so the rig can drive it."""
    def __init__(self, cards, title, sub, art=None, xbmcgui=None, xbmc=None, home=None, meta='', verb='play', kind=''):
        if xbmcgui is None:
            import xbmcgui
        if xbmc is None:
            import xbmc
        self.xbmcgui, self.xbmc, self.verb, self.kind = xbmcgui, xbmc, verb, kind
        self.cards, self.title, self.sub, self.art, self.meta = cards, title, sub, art or {}, meta
        self.kept = (title, sub, art or {}, meta) if verb == 'play' else None      # what again() would show
        if self.kept:
            LAST_CARD[:] = [self.kept]
        self.home = home or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        self.state = {'answer': None, 'closed': False, 'tapped': None, 'auto': auto_on(xbmc.getCondVisibility), 'searching': not cards}
        if not cards:       # opened before the search is done: four greyed boxes saying Searching…, until fill() has the real ones
            self.cards = model([])
            if os.name == 'nt' and verb == 'play':
                self.state['line'] = waiting_line()
        self.window, self.gone = None, False
        self.lock = threading.RLock()      # one redraw at a time: the picture, glow and VPN threads redraw too. Reentrant: a ready glow calls back at once
        self.state['save'] = self.place_line() if verb == 'download' else ''

    def place_line(self):
        """'Saves to Premiumize cloud' for a Download card (download_route.save_line); '' when it cannot be told (the card then keeps its old foot)."""
        try:
            import download_route
            import xbmcvfs
            profile = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
            kind = 'episode' if str(getattr(self, 'kind', '') or '') == 'episode' else 'movie'
            return download_route.save_line(profile, kind, download_route.drive_signed(), download_route.premiumize_signed(profile), download_route.pc_available())[1]
        except Exception:
            return ''

    def props(self):
        out = props(self.cards, self.title, self.sub, self.state['auto'], self.state['tapped'], self.art, self.meta, self.state['searching'], self.verb, self.state.get('ended', ''), self.state.get('save', ''))
        if self.state.get('vpn') and not self.state['tapped'] and not self.state.get('ended') and not out['save']:
            out['note'] = t(VPN_LINE)
        if self.state['searching'] and self.state.get('line'):
            out['hint'] = self.state['line']
        if os.name == 'nt':      # board p2p-ask-01: a box says its quality and size, no seeders (the phone's boxes still do)
            for number in range(1, len(self.cards) + 1):
                out['q.%d.seeders' % number] = out['q.%d.tone' % number] = ''
        out.update(dict.fromkeys(MESSAGE_KEYS, ''))
        out.update(self.state.get('msg') or {})
        return out

    def note_line(self, text):
        """The small line under Finding sources ('Looking for a hosted file'): the card keeps saying what it is doing."""
        self.state['line'] = str(text or '')
        self.apply()

    def message(self, heading, body, buttons, wait=None, tick=0.1, size='', ready=''):
        """The same card says something and offers up to four buttons -> the button pressed (1 to 4), 0 for Back or a tap outside. size 'p': the places of board p2p-ask-01, which four
        buttons and `ready` (its green line) need."""
        out = {'msg': 'text', 'msg.h': heading, 'msg.b': body, 'msg.n': str(len(buttons)), 'msg.size': size or message_size(heading, body), 'msg.ready': ready}
        for number, text in enumerate(buttons, 1):
            out['msg.b%d' % number] = text
        return self._asked(out, MESSAGE_IDS[0], wait, tick)

    def service_list(self, heading, line, rows, cancel, wait=None, tick=0.1):
        """The card lists debrid services; rows: [(name, logo)], at most three -> the row pressed (1 to 3), 0 for Cancel or Back."""
        out = {'msg': 'list', 'msg.h': heading, 'msg.b': line, 'msg.b1': cancel}
        for number, (name, logo) in enumerate(rows[:3], 1):
            out['msg.r%d' % number], out['msg.r%d.logo' % number], out['msg.r%d.sub' % number] = name, logo, t('Signed in')
        return self._asked(out, SERVICE_IDS[0], wait, tick)

    def _asked(self, message, focus, wait, tick):
        state = self.state
        if state['closed']:
            return 0
        state.pop('early', None)      # an Enter from before the message is not a pick
        state.update(msg=message, searching=False, tapped=None, ended='', pressed=None, focus=focus)
        pause = wait or (lambda seconds: self.xbmc.sleep(int(seconds * 1000)))
        if self.window is None:
            self.open()
        else:
            self.apply()
        pause(0.2)      # the buttons are not on screen until the card has read its new properties
        try:
            self.window.setFocusId(focus)
        except Exception:
            pass
        while state['pressed'] is None and not state['closed']:
            pause(tick)
        return state['pressed'] or 0

    def tell_up(self):
        try:
            self.xbmcgui.Window(10000).setProperty(CARD_UP, '1')
        except Exception:
            pass

    def search_again(self, line):
        """The title starts again (another debrid service, screen 3F): this card goes back to searching under `line`, until the new play's card covers it."""
        self.state.update(msg=None, searching=True, tapped=None, ended='', line=str(line or ''), focus=CANCEL)
        self.cards = model([])
        self.apply()
        try:
            self.window.setFocusId(CANCEL)
        except Exception:
            pass

    def expect_card(self):
        """Say before the play is started: only a card opened after this counts."""
        try:
            self.xbmcgui.Window(10000).clearProperty(CARD_UP)
        except Exception:
            pass

    def wait_for_card(self, seconds=HAND_OVER_SECONDS, clock=time.time, settle=0.3):
        """Keep this card on screen until the next play's card is up, so the page behind never shows between them (seen in Kodi: about a second of Home). -> True when it
        came; False after `seconds`, or when this card was cancelled."""
        try:
            home = self.xbmcgui.Window(10000)
            end = clock() + seconds
            while clock() < end and not self.state['closed']:
                if home.getProperty(CARD_UP):
                    self.xbmc.sleep(int(settle * 1000))      # its first frames and the fade in
                    return True
                self.xbmc.sleep(50)
        except Exception:
            pass
        return False

    def look_at_vpn(self):
        """From peers: the small VPN line, once the VPN is confirmed (looked at beside the card, never holding it up)."""
        import threading

        def look():
            try:
                import p2p_switch
                if not p2p_switch.peers():
                    return
                import peer_permit
                if peer_permit.look().get('tunnel'):
                    self.state['vpn'] = True
                    self.apply()
            except Exception:
                pass
        threading.Thread(target=look, daemon=True).start()

    def fill(self, cards, art=None, meta=''):
        """The search is done: the real boxes replace the greyed ones, focus goes to the best fit. The picture is kept when this has none yet."""
        self.cards = cards
        if art and art.get('poster'):
            self.art = art
        self.meta = meta or self.meta
        self.state['searching'] = False
        if self.state.pop('early', False) and not self.state['tapped']:
            best = next((c for c in arrange(cards) if c.get('top') and c['found']), next((c for c in arrange(cards) if c['found']), None))
            if best:
                self.state['tapped'] = self.state['answer'] = best['key']
        self.apply()
        try:
            order = arrange(cards)
            if self.window is not None:
                self.window.setFocusId(next((ROW0 + n for n, c in enumerate(order) if c.get('top') and c['found']), next((ROW0 + n for n, c in enumerate(order) if c['found']), CANCEL)))
        except Exception:
            pass

    def refresh(self, cards):
        """New box lines (the seeders arrived after the card opened): redraw them without moving focus."""
        self.cards = cards
        self.apply()

    def nobody(self):
        """A late count says nobody can send any of it (p2p_offer): the question ends, unless the person already picked."""
        if not self.state['tapped'] and self.state['answer'] is None:
            self.state['answer'] = own_pipeline.NOBODY

    def pick(self, key):
        """Auto select: the best fit is chosen for the person, so its box shows the spinner and the card says what is opening (the Cancel button stays)."""
        self.state['tapped'] = key
        self.apply()

    def set_sub(self, text):
        """The line under the title (a season download says how many episodes are searched). Best effort."""
        self.sub = str(text or '')
        self.apply()

    def end(self, kind):
        """Nothing could be played ('none': no sources, 'failed': none would start): the same card says so and waits for Close."""
        self.state['searching'], self.state['ended'], self.state['tapped'] = False, kind, None
        self.apply()

    def wait_closed(self, seconds=15, wait=None, tick=0.2):
        """Hold the play open while the person reads the card: until Close or Back, at most `seconds`."""
        pause = wait or (lambda step: self.xbmc.sleep(int(step * 1000)))
        waited = 0.0
        while not self.state['closed'] and waited < seconds:
            pause(tick)
            waited += tick

    def set_art(self, art, meta=''):
        """The title's picture arrived after the card opened. Ignored once the card is closed or cancelled."""
        if art and art.get('poster') and not (self.state['closed'] or self.gone):
            self.art = art
            self.meta = meta or self.meta
            if LAST_CARD and LAST_CARD[0] is self.kept:      # still the last card shown: a later message on it has the picture too
                self.kept = LAST_CARD[0] = self.kept[:2] + (art, self.meta)
            self.apply()

    def apply(self):
        with self.lock:      # read and write together, or an older redraw could put an old, empty message over a newer one
            if self.window is None:
                return
            try:
                import poster_glow
                if self.art.get('poster') and not poster_glow.cached_path(str(self.art['poster'])):
                    poster_glow.warm(str(self.art['poster']), lambda path: self.apply())
            except Exception:
                pass
            for key, value in self.props().items():
                try:
                    self.window.setProperty(key, value)
                except Exception:
                    pass

    def ask(self, wait=None, tick=0.1):
        self.open()
        return self.wait(wait, tick)

    def wait(self, wait=None, tick=0.1):
        state = self.state
        pause = wait or (lambda seconds: self.xbmc.sleep(int(seconds * 1000)))
        while state['answer'] is None and not state['closed']:
            pause(tick)
        return state['answer']

    def open(self):
        """Show the card now and return; wait() then answers the tap."""
        import threading
        state, me = self.state, self
        self.gone = False

        class Window(self.xbmcgui.WindowXMLDialog):
            def onInit(self):
                me.apply()
                me.tell_up()
                if state.get('msg'):
                    self.setFocusId(state['focus'])
                    return
                try:
                    order = arrange(me.cards)
                    self.setFocusId(next((ROW0 + n for n, c in enumerate(order) if c.get('top') and c['found']), next((ROW0 + n for n, c in enumerate(order) if c['found']), CANCEL)))
                except Exception:
                    pass

            def onClick(self, control):
                if control == CHANGE_ID:
                    me.change_place()
                    return
                if control in (CANCEL, BACK, CANCEL_BUSY):
                    state['closed'] = True
                    self.close()
                    return
                if state.get('msg'):
                    if control in MESSAGE_IDS:
                        state['pressed'] = MESSAGE_IDS.index(control) + 1
                    elif control in SERVICE_IDS:
                        state['pressed'] = SERVICE_IDS.index(control) + 1
                    elif control == LIST_CANCEL:
                        state['pressed'] = 0
                    return
                if state['tapped']:
                    return
                if state.get('searching') and os.name == 'nt' and ROW0 <= control < ROW0 + len(me.cards):
                    state['early'] = True      # PC (#122): an Enter before the sources are ranked is kept and answered with the best fit the moment they are
                    return
                if ROW0 <= control < ROW0 + len(me.cards):
                    card = arrange(me.cards)[control - ROW0]
                    if not card['found']:
                        return
                    state['tapped'] = card['key']
                    state['answer'] = card['key']
                    me.apply()

            def onAction(self, action):
                if action.getId() in BACK_KEYS:      # also after a tap: Back while a source is being found stops the play
                    state['closed'] = True
                    self.close()

        self.window = Window(WINDOW, self.home, 'Default', '1080i')
        self.look_at_vpn()
        threading.Thread(target=self.window.doModal, daemon=True).start()

    def change_place(self):
        """The foot line was tapped: Where downloads go opens over the card, and the line follows the choice (looked at once a second while the card is open)."""
        import threading
        try:
            self.xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,download_route_page)')
        except Exception:
            return

        def follow():
            for _ in range(180):
                self.xbmc.sleep(1000)
                if self.window is None or self.state['closed'] or self.state.get('tapped'):
                    return
                now = self.place_line()
                if now and now != self.state.get('save'):
                    self.state['save'] = now
                    self.apply()
        threading.Thread(target=follow, daemon=True).start()

    def cancelled(self):
        return self.state['closed']

    def close(self):
        try:
            if self.window is not None:
                self.window.close()
        except Exception:
            pass
        self.window, self.gone = None, True

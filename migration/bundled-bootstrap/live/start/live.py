"""RunScript(service.kodi.ios.bootstrap,live[,sports]): the Live page (live_page.py draws it; owner-approved redesign mockup docs/design/live-page-redesign-mockups.html, 2026-12-08; DEC-082).
`live` is the Live tab: For you, Local, News and More (live_view.py makes the data); `live sports` is Library > Sports > Live channels (only the sports channels, as one list).
The page opens at once, reads the playlist in a thread (from the cache while it is fresh), and a tap on a channel plays it; holding it opens a menu: Your channels, Hide. Edit opens the channel chooser (live_edit.py)."""
import os
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'resources', 'lib'))
import live_page as lp  # noqa: E402
import live_logos  # noqa: E402
import live_still  # noqa: E402
import page_wait  # noqa: E402
import live_health  # noqa: E402
import live_hls  # noqa: E402
import live_providers  # noqa: E402
import notifications_skin  # noqa: E402
import live_tv as lt  # noqa: E402
import live_view as lv  # noqa: E402
from reimagined_words import t, thousands

BACK_KEYS = (9, 10, 92, 110)
LONG = (101, 117)   # right click, context menu: a long press on the phone (iOS sends Back, 10, first; see favourites_page.onAction)
ERROR = {'tab': 'foryou', 'state': 'error', 'sub': 'Not updated', 'err.title': 'Can’t load your playlist', 'err.text': 'The playlist link did not answer. Check the link, then try again.'}
NONE = {'state': 'none', 'sub': '', 'none.title': 'No playlist yet', 'none.text': 'Add a playlist in Settings › Accounts to watch live channels.'}
SEARCH = 9004                  # Windows only: the search icon beside Edit opens the channel chooser on All channels (liveshell.py draws it)
TAB0 = 9600                    # Windows only: the tabs are words of their own width (windows/ui/liveshell.py tab_words): + 40 the tight row, + 20 the chosen look, + the tab's place
TAB_MAX, TAB_ROOM = 10, 1502
QUICK = 9506                   # Windows only: Quick switch, the last three channels (windows/ui/liveshell.py draws the list; the phone page has no such control)
LISTS = ({lp.CONT, lp.FAVS, QUICK, lp.LOCAL_ALL, lp.CAT_ALL} | set(range(lp.LOC0, lp.LOC0 + 3)) | set(range(lp.CAT0, lp.CAT0 + 7)))
STILL_MAX = 24     # most pictures fetched for one tab
STILL_LIFE = 600   # seconds a still of a live channel is kept
WAIT_ALT = 15    # seconds each other source of the same channel gets
WAIT_PICKED = 12  # seconds the one quality gets before the whole menu is tried (it opened in 1.2 s in the rig)
WAIT_PLAY = 16 if os.name == 'nt' else 30   # Windows (owner photo 2026-12-15: CNN Headlines sat 30 s on its first source before trying the second; good opens take 7-9 s, the slowest seen 14-17 s). Phone: unchanged.
# seconds a channel gets to start before the app says it is not working (ABC News Live took 12-14 s to open on the phone)


SHORT = {'docs': 'Docs', 'ent': 'Shows', 'other': 'Other'}   # tab labels that fit the tab (the full name stays in the page line)


def tz_offset():
    return -time.timezone if not time.localtime().tm_isdst else -time.altzone


def items(cards, xbmcgui, begin=0):
    """The rows of a list. `begin`: the place of the first of `cards` in it. Kodi takes its drawing lock for every property of an item, and waits for the picture being drawn: 26 properties,
    31 ms a channel, 9 s for a list of 300 (tester, 2026-12-31). So only properties with something in them are set, and items after the first STILL_MAX are made without that lock
    (offscreen). Those must not be changed once they are in the list: stills and logos that come later go to the first STILL_MAX only."""
    out = []
    for n, c in enumerate(cards, begin):
        item = xbmcgui.ListItem(c.get('label', ''), sub_line(c), offscreen=n >= STILL_MAX)
        logo = live_logos.local(c.get('logo', ''))   # a saved file when there is one (Kodi's own fetch of a remote picture times out on a busy link)
        item.setArt({'thumb': logo, 'icon': logo, 'fanart': c.get('frame', '')})
        name = c.get('label', '')
        props = {key: str(c.get(key, '')) for key in ('tint', 'initials', 'bar', 'fav', 'times', 'url', 'key', 'plot', 'poster', 'meta', 'next', 'next_at', 'kind', 'cat', 'ver')}
        props.update({
            'header': '1' if c.get('kind') == 'header' else '',
            'alts': '\n'.join(c.get('alts') or []),
            'sub': '\n'.join(x for x in (sub_line(c), ' · '.join(y for y in (c.get('times'), c.get('quality')) if y)) if x),   # no blank first line when there is no show
            'meta2': ' · '.join(x for x in (c.get('times'), c.get('quality')) if x),
            'nextat': c.get('next_at', ''),
            'under': sub_line(c) or t(lv.CAT_NAME.get(c.get('cat'), '')),      # the grey line of a card on the Windows page: what is on, else the kind of channel
            'one': 'true' if notifications_skin.lines_in(name, 40, lp.CARD_W - 12, 4, True) <= 1 else '',   # measured (conservative), not a guess from the length: a name that needs one line
            'long': 'true' if notifications_skin.lines_in(name, 40, lp.CARD_W - 12, 4, True) > 2 else '',               # a very long name: smaller type, up to three lines, still whole
            'rone': 'true' if notifications_skin.lines_in(name, 40, 560, 4, True) <= 1 else '',               # the same for a list row, which is wider
            'one2': 'true' if len(c.get('next', '')) <= 22 else ''})
        item.setProperties({key: value for key, value in props.items() if value})
        out.append(item)
    return out


def sub_line(c):
    """What is on (with its year). The time and picture size go on the next line (property meta2). With no guide the card's "show" is only the picture size: nothing."""
    line = c.get('show') or ''
    return '' if line == (c.get('quality') or '') else line


def mark_opening(xbmcgui, now=None):
    """Say a play is opening (the mark a movie or episode play sets): the app's own background work (a Drive video preparation, an AirPlay preparation, uploads) then waits until the
    picture has played a few seconds (slowdown.py 'buffering'). Owner log 54138604: a channel took 7.5 s to open while a preparation and Drive uploads ran in the same seconds, because
    a Live play set no mark and the work saw an idle phone."""
    import json
    try:
        xbmcgui.Window(10000).setProperty('KodiIOS.Open', json.dumps({'t': time.time() if now is None else now, 'via': 'live'}))
    except Exception:    # noqa: BLE001 - the mark is only a courtesy to the background work
        pass


def _told(item, url):
    """Says what a live playlist is, so Kodi does not ask its server. It asks up to three times, first on its main thread (Application.cpp PlayFile) and then where no Stop
    reaches it (DVDFactoryInputStream.cpp, ContentLookup): with a slow server the whole app stood still, 11 and 23 s after a Stop (Android's test Kodi, 2026-12-31). Told the kind,
    Kodi hands the address straight to ffmpeg, as it does with a playlist anyway, and ffmpeg lets go at once."""
    if live_hls.is_hls(url) and str(url).startswith(('http://', 'https://')):
        item.setMimeType('application/vnd.apple.mpegurl')
        item.setContentLookup(False)


class Held:
    """The phones have no opening card: the list itself stays until the picture is there, and Back on it ends the opening (Page.open_here). It stands where Windows has its card
    (live_opening_ring), so the same code opens the channel."""
    held, over = True, False

    def __init__(self, page, card):
        self.page, self.card, self.cancelled = page, card, False

    def setProperty(self, *_):
        pass

    def close(self):
        if not self.cancelled:      # the picture is there, or Kodi ends: after a Back the list stays
            self.over = True
            self.page.finish()


def _trimmed(card, read, xbmc):
    """Path of a one-quality copy of the channel's master playlist (live_hls.trim), or ''. Kodi opens it as a local file; the pictures still come from the channel's own servers."""
    try:
        text = live_hls.trim(read[0], read[1])
        if not text:
            return ''
        import xbmcvfs
        folder = xbmcvfs.translatePath('special://temp/')
        path = os.path.join(folder, 'live-%s.m3u8' % ''.join(c for c in str(card.get('key', 'channel')) if c.isalnum())[:40])
        with open(path, 'w', encoding='utf-8', newline='\n') as handle:
            handle.write(text)
        xbmc.log('Kodi iOS live: %s: playing a one-quality copy of the playlist' % card.get('label', ''), xbmc.LOGINFO)
        return path
    except Exception as err:  # noqa: BLE001 - the channel simply plays from its own address
        xbmc.log('Kodi iOS live: one-quality copy failed: %s' % err, xbmc.LOGWARNING)
        return ''


PREPARED = {}            # Windows: address -> (time, what to play instead of it), filled by read_ahead while the Live page is open
PREPARED_LIFE = 100      # seconds a read-ahead playlist is trusted (its addresses carry a session)
AHEAD = 8                # channels read ahead, the first ones of the tab


def _prepare(card, xbmc):
    """(address or local playlist file to play first, seconds the read took, why); '' when the channel's own address should play."""
    seen = []
    picked, took, why = live_hls.pick(card['url'], seen=seen)
    if not picked and os.name == 'nt' and not seen and why == 'not an HLS address':
        found = live_hls.sniff(card['url'])       # a redirect address (no .m3u8 in it) that answers with a playlist
        if found:
            seen.append(found)
            picked = live_hls.choose(*found)
            xbmc.log('Kodi iOS live: %s: the address answers with a playlist' % card.get('label', ''), xbmc.LOGINFO)
    if not picked and os.name == 'nt' and seen:
        picked = _trimmed(card, seen[0], xbmc)      # Windows: a master with separate sound tracks is cut to one quality and one sound track (8 playlists became 2)
    return picked, took, why


def read_ahead(cards, xbmc, stop=None):
    """Windows: read and cut the playlists of the first channels on the page now, three at a time, so a tap finds its one-quality playlist ready (read 0.3-1.0 s -> 0).
    A channel is read once per page; failures are silent (the tap reads it as before)."""
    if os.name != 'nt':
        return
    todo = [c for c in cards if c.get('url') and c['url'] not in PREPARED][:AHEAD]
    lock = threading.Lock()

    def work():
        while True:
            with lock:
                if not todo or (stop is not None and stop.is_set()):
                    return
                card = todo.pop(0)
            try:
                picked, took, why = _prepare(card, xbmc)
                if picked:
                    PREPARED[card['url']] = (time.time(), picked)
            except Exception:   # noqa: BLE001
                pass
    for _ in range(3):
        threading.Thread(target=work, daemon=True).start()


_HEARD = []      # play() listens from before the first opening; _walk goes on with it


FAILED_BOX = 'Window.IsActive(okdialog)'
BOX_COMES = 1.0      # seconds after "stopped" in which Kodi's box is up when the stream failed (70 ms in the small Kodi, 2026-12-31)


def _listen(xbmc):
    """Hears how the opening of a channel ended. Kodi tells a script the same for a Stop and for a stream that failed ("stopped"), but a failed one comes with Kodi's own
    "Playback failed" box, a moment later. A stop before the opening began is that of what played before."""
    class Opening(xbmc.Player):
        started, ended, broke = False, 0, False

        def onPlayBackStarted(self):
            self.started, self.ended, self.broke = True, 0, False

        def onPlayBackStopped(self):
            self.ended = time.time() if self.started else 0

        def onPlayBackEnded(self):      # over by itself before the first picture (the tester's second source, 2026-12-31: 13 s waited for nothing)
            self.broke = self.started

        onPlayBackError = onPlayBackEnded

        def how(self):
            """-> 'failed', 'stopped' (by the person), or '' while it is opening or not clear yet."""
            if self.broke:
                return 'failed'
            if not self.ended:
                return ''
            if xbmc.getCondVisibility(FAILED_BOX):
                return 'failed'
            return 'stopped' if time.time() - self.ended >= BOX_COMES else ''
    return Opening()


def play(card, profile, xbmc, xbmcgui, notify, note, ring=None):
    """Start a channel (the Live page is closed by the caller first: Sports does the same, because a modal page left open sits over the video
    while it opens and again when it ends; owner log ed915187, 2026-12-05). Returns what watch() needs."""
    mark_opening(xbmcgui)
    # A master playlist (a menu of qualities) takes Kodi's player about ten seconds to open; one quality of it opens in about one (ISSUE-762). The original
    # address stays the card's address (health, favourites, fallback); `picked` is only what plays first.
    ready = PREPARED.pop(card['url'], None) if os.name == 'nt' else None
    if ready and time.time() - ready[0] < PREPARED_LIFE and (not ready[1] or os.path.isfile(ready[1]) or ready[1].startswith('http')):
        picked, took, why = ready[1], 0.0, 'read ahead %d s ago' % (time.time() - ready[0])
    else:
        picked, took, why = _prepare(card, xbmc)
    xbmc.log('Kodi iOS live: %s: playlist read in %.1f s (%s)' % (card.get('label', ''), took, why), xbmc.LOGINFO)
    item = xbmcgui.ListItem(card['label'], path=picked or card['url'])
    item.setArt({'thumb': card['logo']})
    item.setInfo('video', {'title': card['label']})
    __import__('p2p_leave').first(xbmc)
    if ring is not None and __import__('live_opening_ring').cancelled(ring):      # Back or Stop while the playlist was read: the channel is not opened at all (watch sees it too)
        return card
    _HEARD[:] = [_listen(xbmc)]
    if picked and os.path.isfile(picked):
        # A local playlist file starts through the player's own open call: play(path, listitem) did nothing for it on build 152 (no OpenFile in the log for 12 s).
        import json
        xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Player.Open', 'params': {'item': {'file': picked}}}))
    else:
        _told(item, picked or card['url'])
        xbmc.Player().play(picked or card['url'], item)
    return dict(card, picked=picked) if picked else card


def _walk(card, profile, xbmc, notify, xbmcgui=None, ring=None, again=False):
    """One pass over the channel's addresses (see watch). Returns 'played', 'cancel', 'abort' or 'failed'. When the channel has not started after WAIT_PLAY seconds the other sources of the same channel are tried in turn (WAIT_ALT seconds each); when none starts
    it counts as failed (a few failures hide it) and the person is told.
    A source that Kodi says failed is left at once. again: Try again, the first address is opened here too (else play() has done that)."""
    import live_opening_ring
    monitor = xbmc.Monitor()
    urls = [card['url']] + [u for u in card.get('alts', []) if u and u != card['url']][:3]
    if card.get('picked'):
        urls.insert(1, card['url'])      # the one quality did not start: try the whole menu as it was, before another source
    refreshed = set()
    n = 0
    heard = _HEARD.pop() if _HEARD else _listen(xbmc)
    opened = time.time()
    while n < len(urls):
        url = urls[n]
        if n:
            xbmc.log('Kodi iOS live: %s did not open, trying another source (%d of %d)' % (card.get('label', ''), n + 1, len(urls)), xbmc.LOGINFO)
            live_opening_ring.stage(ring, 1, t('Trying another stream'), t('Stream %d of %d') % (n + 1, len(urls)))
        if n or again:
            if xbmcgui is None:
                import xbmcgui
            item = xbmcgui.ListItem(card['label'], path=url)
            item.setArt({'thumb': card.get('logo', '')})
            item.setInfo('video', {'title': card['label']})
            mark_opening(xbmcgui)
            heard.started, heard.ended, heard.broke = False, 0, False
            _told(item, url)
            xbmc.Player().play(url, item)
        start = time.time()
        while heard.ended or time.time() - start < ((WAIT_PICKED if card.get('picked') else WAIT_PLAY) if not n else WAIT_ALT):
            if monitor.waitForAbort(0.2 if ring is not None or os.name == 'nt' else 1):      # the card, on a phone the list, closes within 0.2 s of the picture, not up to 1 s later
                live_opening_ring.close(ring, xbmc)
                return 'abort'
            live_opening_ring.on_top(ring, xbmc)
            ended = heard.how()
            if live_opening_ring.cancelled(ring) or ended == 'stopped':      # Back or Cancel on the opening card, or Stop: no next source (watch closes the card and brings the channel list back)
                __import__('p2p_leave').stop(xbmc)      # not Player.stop(): Kodi may still be opening, and Python would stand still with it
                if ring is not None:
                    ring.cancelled = True      # a Stop is a Back here: a phone's list stays
                return 'cancel'
            if ended:
                xbmc.log('Kodi iOS live: %s: Kodi could not open it (%.1f s)' % (card.get('label', ''), time.time() - start), xbmc.LOGINFO)
                xbmc.executebuiltin('Dialog.Close(okdialog,true)')      # the card says what happens next
                break
            if xbmc.Player().isPlayingVideo():
                live_opening_ring.close(ring, xbmc)
                xbmc.log('Kodi iOS live: %s opened in %.1f s' % (card.get('label', ''), time.time() - (opened if not n else start)), xbmc.LOGINFO)
                lt.mark_played(profile, {'id': card['key'], 'url': url})
                live_health.record(profile, url, True)
                lv.set_setting(profile, 'last', card['key'])
                lv.set_setting(profile, 'recent', lv.push_recent(lv.get_setting(profile, 'recent', []), card['key']))
                return 'played'
        if n == 0 and card.get('picked'):
            n += 1                       # the address itself was not tried yet, so nothing is recorded against it
            continue
        live_health.record(profile, url, False)
        # A station address that stopped working may only have rotated: read the station page once and try the new address before moving on.
        if url not in refreshed:
            refreshed.add(url)
            new = ''
            try:
                new = live_providers.refresh_station(profile, lt.default_request, url)
            except Exception as err:  # noqa: BLE001 - a failed refresh must never stop playback
                xbmc.log('Kodi iOS live: station refresh failed: %s' % err, xbmc.LOGWARNING)
            if new and new not in urls:
                urls.insert(n + 1, new)
        n += 1
    return 'failed'


FIRST = 'KodiIOS.OpenFirst'      # until when the rows of the page behind wait (plugin.video.kodi.ios.watch default.py)


def _list_next(xbmc, monitor):
    """The channel is over and the list comes back, drawn by this same script (run). It was a new script: Home came up behind the picture, all its rows loaded, and the new
    script had to start Python and read our files among them, 6 to 9 s for a page that takes 0.1 s (tester, 2026-12-31). The rows wait until the list is drawn, 4 s at most. -> True"""
    try:
        __import__('xbmcgui').Window(10000).setProperty(FIRST, str(time.time() + 4))
    except Exception:      # noqa: BLE001
        pass
    for _ in range(20):      # Kodi leaves the full screen picture a moment after the end; the list opens over Home
        if not xbmc.getCondVisibility('Window.IsVisible(fullscreenvideo)') or monitor.waitForAbort(0.1):
            break
    return not monitor.waitForAbort(0.05)


def _back_to_list(xbmc, monitor):
    """-> True when the channel list is drawn again. Windows: while the channel plays, Back (which leaves the full screen picture) stops it and draws the channel list again; before this the channel kept playing behind the Home page.
    Ends when the channel stops by itself or another video takes over."""
    seen, away = False, 0
    if not hasattr(xbmc, 'getCondVisibility'):
        return False
    while not monitor.waitForAbort(0.3):
        if not xbmc.Player().isPlayingVideo():
            if seen and os.name == 'nt':      # Back or Stop in the full screen picture ended the channel: the channel list is drawn again (it used to stop on Home)
                xbmc.log('Kodi iOS live: the channel ended after full screen: back to the channel list', xbmc.LOGINFO)
                return _list_next(xbmc, monitor)
            return False
        if xbmc.getCondVisibility('Window.IsVisible(fullscreenvideo)'):
            seen, away = True, 0
        elif seen:
            away += 1
            if away >= 2:
                xbmc.log('Kodi iOS live: Back from the channel: stopped, back to the channel list', xbmc.LOGINFO)
                __import__('p2p_leave').stop(xbmc)
                return _list_next(xbmc, monitor)
    return False


def watch(card, profile, xbmc, notify, xbmcgui=None, ring=None, reopen=False):
    """Walks the channel's addresses until one plays (_walk). Windows (a ring is shown): "Connecting" while Kodi opens, Cancel or Back stops and returns to the channel list (`reopen`:
    there is one; -> True when run() draws it again), and when nothing starts the card offers Try again and Back instead of a toast. A phone's list stays up instead (Held): nothing is drawn
    again, and its card says why (why_not.live)."""
    import live_opening_ring
    monitor, again, phone = xbmc.Monitor(), False, ring is None or getattr(ring, 'held', False)
    while True:
        live_opening_ring.stage(ring, 2)
        result = _walk(card, profile, xbmc, notify, xbmcgui, ring, again)
        if result == 'played' and not phone and reopen:
            return _back_to_list(xbmc, monitor)
        if result in ('played', 'abort'):
            return False
        if result == 'cancel':
            live_opening_ring.close(ring)
            if reopen:
                return True      # the channel list, never Library
            xbmc.executebuiltin('Dialog.Close(all,true)')
            return False
        try:
            (xbmcgui or __import__('xbmcgui')).Window(10000).clearProperty('KodiIOS.Open')    # nothing opened: the background work is not kept waiting
        except Exception:    # noqa: BLE001
            pass
        __import__('p2p_leave').stop(xbmc)
        lt.mark_failed(profile, {'id': card['key'], 'url': card['url']})
        if phone:
            if os.name == 'nt':      # its opening card could not be drawn: the notice, as always
                notify(t('This channel isn’t working right now.'))
                return False
            try:      # a phone says why, on the card of board mobile-17
                import why_not
                again = why_not.live(card, why_not.live_reason([card['url']] + list(card.get('alts') or [])))
            except Exception as error:      # noqa: BLE001 - the notice as before
                xbmc.log('Kodi iOS live: why card failed: %s' % type(error).__name__, xbmc.LOGWARNING)
                notify(t('This channel isn’t working right now.'))
                return False
            if not again:
                return False
            card = play(dict(card, picked=''), profile, xbmc, xbmcgui or __import__('xbmcgui'), notify, None, ring=ring)
            continue
        live_opening_ring.failed(ring)
        choice = live_opening_ring.wait_choice(ring, monitor)
        if choice == 'retry':
            live_opening_ring.retrying(ring)
            again = True
            continue
        live_opening_ring.close(ring)
        if choice == 'back' and reopen:
            return True
        if choice == 'back':
            xbmc.executebuiltin('Dialog.Close(all,true)')
        return False


def drop_old_stills(profile, xbmc, now=None):
    """The still of a live channel is only true for a few minutes. Kodi keeps a thumbnail until it is removed, so the stills this page asked for (image://video@ a file in live_stills)
    are removed when they are older than STILL_LIFE and the page opens again. Returns how many were removed."""
    import json
    now = time.time() if now is None else now
    last = lv.get_setting(profile, 'frames_at', 0)
    if now - float(last or 0) < STILL_LIFE:
        return 0
    lv.set_setting(profile, 'frames_at', now)
    # The filter belongs INSIDE params. Beside it Kodi ignored it and listed every cached picture, so each Live open (10 min apart) removed the whole picture cache:
    # every poster on Home, Movies and TV downloaded again as it scrolled into view (PC 2026-12-18: Textures13.db held 2 pictures, owner: "rows don't populate quickly").
    reply = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Textures.GetTextures',
                                                       'params': {'properties': ['url'], 'filter': {'field': 'url', 'operator': 'contains', 'value': 'live_stills'}}})))
    removed = 0
    for tex in (reply.get('result') or {}).get('textures', []):
        if 'live_stills' not in (tex.get('url') or ''):
            continue        # never anything but a live still, whatever Kodi returns
        xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Textures.RemoveTexture', 'params': {'textureid': tex['textureid']}}))
        removed += 1
    return removed


def run(args):
    ran = time.time()
    import xbmc
    import xbmcgui
    import xbmcvfs
    profile = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
    live_logos.use(profile)
    mode = args[0] if args else ''
    waiting = []      # something in it: the rows of Home wait for this list

    def notify(text):
        xbmcgui.Dialog().notification(t('Live'), text, xbmcgui.NOTIFICATION_INFO, 4000, False)

    class Page(xbmcgui.WindowXMLDialog):
        # Kodi changes a list without any lock of its own (legacy/Control.cpp) and hands over a tapped row without holding on to it: a tap during a redraw ended Kodi
        # (Android run 51508788945; stock desktop Kodi died of the same within a second, with this lock it did not in 5 million taps). Every change of a list is under
        # `lists`, up to the chosen row, and so is the tap's look at it. Order: `filling` first, then `lists`, never the other way round. Under `lists` no row is made
        # (a tap would wait for them) and nothing waits for the drawing but the tap's own look: reset, addItems and selectItem only post a message.
        lists = threading.RLock()
        opening, wanted, turn = None, None, threading.Lock()      # phones: the channel that opens under this list, and the one tapped meanwhile

        def onInit(self):
            inited = time.time()
            self.data = {}
            self.stop = threading.Event()
            self.filled, self.filling = {}, threading.RLock()
            self.tab, self.cat = 'foryou', ''
            self.setProperty('title', t('Live channels') if mode == 'sports' else t('Live'))
            self.setProperty('sub', t('Loading'))
            self.setProperty('tab', 'foryou')
            try:
                drop_old_stills(profile, xbmc)
            except Exception as error:
                xbmc.log('Kodi iOS live: old stills (%s)' % type(error).__name__, xbmc.LOGWARNING)
            self.setProperty('tabi', '0')
            xbmc.log('Kodi iOS live: stages: run() to onInit %.2f s, onInit set-up %.2f s' % (inited - ran, time.time() - inited), xbmc.LOGINFO)
            self.load()
            self.watch_stills()

        def show(self, props):
            for key, value in props.items():
                if self.getProperty(key) != value:
                    self.setProperty(key, value)

        def load(self):
            def work():
                # Two passes: the channels draw at once with whatever guide is already saved, then the guide is fetched (it can be 4-5 MB) and the page is drawn again if it
                # changed. A slow guide never keeps the page on "Loading".
                worked = time.time()
                guided = any(pl.get('guide') for pl in lt.sources(profile))
                before = None
                if guided and lt.guides_fresh(profile):
                    guided = False      # every guide is saved and fresh: one pass, nothing to fetch (the second pass used to read every guide file again for the same answer)
                if mode != 'sports':
                    try:   # the last answer, drawn at once: the first opening after a launch no longer waits for the lists to be read
                        import live_snapshot
                        kept = live_snapshot.load(profile, lt.load(profile))
                        xbmc.log('Kodi iOS live: stages: sources+snapshot read %.2f s' % (time.time() - worked), xbmc.LOGINFO)
                        if kept:
                            began = time.time()
                            before = kept
                            self.draw(kept)
                            xbmc.log('Kodi iOS live: drawn from the saved answer in %.2f s (%d channels shown)' % (time.time() - began, kept.get('count', 0)), xbmc.LOGINFO)
                    except Exception as error:
                        xbmc.log('Kodi iOS live: saved answer not used (%s)' % type(error).__name__, xbmc.LOGWARNING)
                whole, silent = before is not None, ()      # whole: a complete answer is on the page already, so a part of one is not drawn over it
                for network in ((False, True) if guided else (True,)):
                    began = time.time()
                    reader = lt.Reader(profile, now=time.time(), saved_ok=not network, leave=silent, stopped=self.stop.is_set)
                    while True:      # the lists that have come are drawn, the others join when they are there
                        reader.wait(some=not whole, stopped=self.stop.is_set)
                        if self.stop.is_set():
                            return
                        last = not reader.pending
                        lv.TIMING['read'] = time.time() - began
                        try:
                            if mode == 'sports':
                                data = lt.sports_page(profile, now=time.time(), tz_offset=tz_offset(), network=network and last, reader=reader)
                            else:
                                data = lv.build(profile, now=time.time(), tz_offset=tz_offset(), details=lt.tmdb_details(profile), network=network and last, reader=reader)
                                self.ask_tmdb(data.get('hints', []))
                        except Exception as error:
                            xbmc.log('Kodi iOS live: could not load (%s)' % type(error).__name__, xbmc.LOGWARNING)
                            data = {'state': 'error', 'name': t('your playlist')}
                        if self.stop.is_set():
                            return
                        if last:
                            break
                        if data.get('state') == 'ok' and data != before:
                            before = data
                            self.draw(data)
                            xbmc.log('Kodi iOS live: drawn with %d of %d lists after %.1f s' % (len(reader.answers()), len(reader.lists), time.time() - began), xbmc.LOGINFO)
                    silent = reader.silent()
                    xbmc.log('Kodi iOS live: ' + reader.words(profile), xbmc.LOGINFO)
                    if before is not None and data == before:
                        if network:
                            if mode != 'sports' and not whole:
                                import live_snapshot
                                live_snapshot.save(profile, lt.load(profile), data)
                            return           # nothing changed: the page is already right
                        whole = True
                        continue
                    before, whole = data, data.get('state') == 'ok'
                    self.draw(data)
                    live_logos.warm([c.get('logo') for c in list(data.get('local_news') or []) + list(data.get('favs') or []) + list(data.get('cards') or []) if isinstance(c, dict)], self.logos_saved,
                                    log=lambda text: xbmc.log('Kodi iOS ' + text, xbmc.LOGINFO))
                    try:   # which pictures the page has (owner screenshots, build 1122: station rows showed initials): a count, never an address
                        cards = list(data.get('cards') or []) + list(data.get('local') or [])
                        xbmc.log('Kodi iOS live: pictures: %d of %d cards have a logo address, %d have a still' % (sum(1 for c in cards if isinstance(c, dict) and c.get('logo')), len(cards), sum(1 for c in cards if isinstance(c, dict) and c.get('frame'))), xbmc.LOGINFO)
                    except Exception:
                        pass
                    xbmc.log('Kodi iOS live: page built in %.1f s (%s, %d channels shown of %s; lists read in %.1f s)' % (time.time() - began, 'with the guide fetched' if network else 'from what is saved',
                                                                                                    data.get('count', 0), data.get('total', '?'), lv.TIMING.get('read', 0)), xbmc.LOGINFO)
                    if mode != 'sports':
                        import live_snapshot
                        live_snapshot.save(profile, lt.load(profile), data)
                    if data.get('state') == 'error':
                        return
            threading.Thread(target=work, daemon=True).start()

        def draw(self, data):
            if self.stop.is_set():
                return
            self.data = data
            state = data['state']
            if state == 'error':
                props = {k: t(v) for k, v in ERROR.items()}
                props['err.title'] = t('Can’t load %s') % data.get('name', t('your playlist'))
                return self.show(props)
            if state == 'none' and mode != 'sports':
                return self.show({k: t(v) for k, v in NONE.items()})
            if mode == 'sports':
                there = lambda: self.show({'state': 'ok' if data['cards'] else 'none', 'sub': t('%s · %s sports channels') % (data['name'], thousands(data['count'])), 'tab': 'cat', 'solo': 'true',
                           'solo.title': t('Sports channels'), 'none.title': t('No sports channels'), 'none.text': t('Your playlist has no sports channels right now.')})
                self.fill(lp.CAT_ALL, data['cards'], there)      # until the first channels are there the page says Loading
                return self.rows_may_go()
            if state == 'empty':
                return self.show({'state': 'empty', 'sub': t('%s · %s of %s channels') % (data['name'], '0', thousands(data['total'])), 'empty.title': t('No channels selected'),
                                  'empty.text': t('Your playlist has %s channels. Pick the ones you want to see.') % thousands(data['total'])})
            self.base_sub = (t('%s of %s channels') % (thousands(data['shown']), thousands(data['total'])) if os.name == 'nt' else
                             t('%s · %s of %s channels') % (data['name'], thousands(data['shown']), thousands(data['total'])))
            self.show({'state': 'ok', 'sub': self.base_sub})
            self.paint()
            self.rows_may_go()

        def rows_may_go(self):
            """The list is drawn after a channel (_list_next): the rows behind it need not wait any longer."""
            if waiting:
                del waiting[:]
                xbmcgui.Window(10000).clearProperty(FIRST)

        def paint(self):
            """The page for the chosen tab, from the data already read."""
            data = self.data
            if not data or data.get('state') != 'ok':
                return
            tab = self.tab
            self.show({'tab': tab})
            if tab != 'cat' and getattr(self, 'base_sub', ''):
                self.show({'sub': self.base_sub})       # the count line of the whole playlist, not the last category's
            self.fill_tabs(data)
            if tab == 'foryou':
                self.paint_foryou(data)
            elif tab == 'local':
                self.paint_local(data)
            else:
                cards = data['cats'].get(self.cat, [])
                name = t(lv.CAT_NAME.get(self.cat, ''))
                self.show({'sub': t('%s · %s · %d channel' if len(cards) == 1 else '%s · %s · %d channels') % (data['name'], name, len(cards))})
                self.fill(lp.CAT_ALL, cards)
            ahead = []
            for ident in sorted(self.filled):
                ahead += list(self.filled[ident][0] or [])
            read_ahead(ahead, xbmc, self.stop)      # Windows: the first channels' playlists are cut now, so a tap starts at once

        def tab_keys(self, data):
            """Every tab, in order: For you, Local, then each category that has channels (News always)."""
            out = [('foryou', t('For You') if os.name == 'nt' else t('For you')), ('local', t('Local')), ('cat:news', t(lv.CAT_NAME['news']))]
            out += [('cat:' + key, t(SHORT.get(key, name))) for key, name, _n in data.get('more', [])]
            return out

        def tab_buttons(self, data):
            """Windows: the words of the tabs, which one is on, and the closer row when they would not all fit."""
            keys = self.tab_keys(data)[:TAB_MAX]
            now = 'cat:' + self.cat if self.tab == 'cat' else self.tab
            self.tab_order = [key for key, _name in keys]
            wide = sum(notifications_skin.text_width(name, 38, True) for _key, name in keys) + 74 * (len(keys) - 1)
            props = {'tab.%d' % n: keys[n][1] if n < len(keys) else '' for n in range(TAB_MAX)}
            props['tab.on'] = str(self.tab_order.index(now)) if now in self.tab_order else ''
            props['tabs.tight'] = '1' if wide > TAB_ROOM else ''
            self.show(props)

        def tab_clicked(self, control):
            place = (control - TAB0) % 20
            order = getattr(self, 'tab_order', [])
            if place >= len(order):
                return
            key = order[place]
            self.go('cat', key[4:]) if key.startswith('cat:') else self.go(key)
            self.setFocusId(TAB0 + (control - TAB0) // 40 * 40 + 20 + place)      # the word that was clicked is drawn by its chosen twin now

        def fill_tabs(self, data):
            if os.name == 'nt':
                return self.tab_buttons(data)
            try:
                ctl = self.getControl(lp.TABLIST)
            except Exception:
                return
            now = 'foryou' if self.tab == 'foryou' else 'local' if self.tab == 'local' else 'cat:' + self.cat
            keys = self.tab_keys(data)
            built = []
            for key, name in keys:
                item = xbmcgui.ListItem(name)
                item.setProperty('key', key)
                item.setProperty('on', '1' if key == now else '')
                built.append(item)
            with self.lists:
                ctl.reset()
                ctl.addItems(built)
                for n, (key, _name) in enumerate(keys):
                    if key == now:
                        try:
                            ctl.selectItem(n)
                        except Exception:
                            pass

        def rows_of(self, n, per, cap):
            return str(max(1, min(cap, -(-n // per))))

        def fill_variant(self, first, cap, cards, per=1):
            """A block drawn in 1..cap rows: fill the one control that fits, empty the others."""
            n = int(self.rows_of(len(cards), per, cap))
            for k in range(1, cap + 1):
                self.fill(first + k - 1, cards[:n * per] if k == n else [])
            return str(n)

        def paint_foryou(self, data):
            props = {}
            cont = data.get('continue')
            props['sec.cont'] = '1' if cont else ''
            props['cont.title'] = t('Continue watching')
            self.fill(lp.CONT, [cont] if cont else [])
            recent = (data.get('recent') or []) if os.name == 'nt' else []
            props['sec.quick'] = '1' if recent else ''
            self.fill(QUICK, recent)
            favs = data['favs'][:60 if os.name == 'nt' else 4]      # Windows: seven in view, the arrows show the rest
            props['sec.favs'] = '1' if (favs or os.name == 'nt') else ''
            props['favs.empty'] = '1' if (os.name == 'nt' and not favs) else ''
            props['favs.title'] = t('Your Channels') if os.name == 'nt' else t('Your channels')
            self.fill(lp.FAVS, favs)
            area = data['area']
            props['local.title'] = t('Local news')
            props['local.sub'] = t('Near %s') % area.title() if area else ''
            news = data['local_news'] + data['local_other']
            if area and news:
                props['sec.local'] = 'rows'
                props['n.local'] = self.fill_variant(lp.LOC0, 3, news[:3])
            else:
                props['sec.local'] = 'note'
                props.update(self.local_note(area))
            for k, key in enumerate(lp.CATS):
                cards = data['cats'].get(key, [])
                props['sec.cat.' + key] = '1' if cards else ''
                props['cat.%s.title' % key] = t(lv.CAT_NAME[key])
                self.fill(lp.CAT0 + k, cards[:4 if os.name == 'nt' else 2])      # Windows: four across the wide page
            self.show(props)

        def local_note(self, area):
            if not area:
                return {'local.note.title': t('See your local stations'), 'local.note.text': t('Choose your area and local news, weather and community channels show here.'),
                        'local.note.button': t('Choose your area')}
            return {'local.note.title': t('No local channels found for %s') % area,
                    'local.note.text': t('Your playlist has none we can match to this area. Change the area, or browse News.'), 'local.note.button': t('Change area')}

        def paint_local(self, data):
            area = data['area']
            news, other = data['local_news'], data['local_other']
            props = {'area.line': (t('Local news · %s') % area.title()) if area else t('Local news · no area set'), 'area.button': t('Change') if area else t('Choose')}
            items_ = []
            items_ += news          # the bar above the list is the "Local news" title, so the list starts with the rows
            if other:
                if news:
                    items_.append({'label': t('Weather and community'), 'kind': 'header'})
                items_ += other
            real = [c for c in items_ if c.get('kind') != 'header']
            props['sec.localpage'] = '1' if real else ''
            props['local.empty'] = '' if real else 'true'
            if not real:
                props['local.empty.title'] = t('Pick your area') if not area else t('No local channels for %s') % area
                props['local.empty.text'] = (t('Local news, weather and community channels from your playlist show here.') if not area else
                                             t('None of the channels you show match this area. Edit the channels, or change the area.'))
                props['local.empty.button'] = t('Choose your area') if not area else t('Change area')
            self.show(props)
            self.fill(lp.LOCAL_ALL, [dict(c, label=c.get('label'), show=c.get('show', ''), logo=c.get('logo', '')) for c in items_])

        def wanted(self):
            """The cards whose pictures are fetched, in page order (top to bottom) across the lists the current tab shows, at most STILL_MAX. A touch scroll does not move
            Kodi's focus, so the page cannot tell which cards are on screen at this moment: it fetches down the tab in order, two at a time, and the pictures
            appear as they arrive. What it does not do is fetch the whole playlist."""
            out = []
            for ident in sorted(i for i, (cards, _items) in self.filled.items() if cards):
                if not xbmc.getCondVisibility('Control.IsVisible(%d)' % ident):
                    continue
                out += [(ident, n, c) for n, c in enumerate(self.filled[ident][0][:STILL_MAX]) if c.get('stream')]
                if len(out) >= STILL_MAX:
                    break
            return out[:STILL_MAX]

        def watch_stills(self):
            """With "Show what's on" on: while the page is open, fetch a piece of the streams of the cards at and below the focus (two at a time, each at most once per
            STILL_LIFE) and put the picture on the card where it is: nothing is redrawn, so the scroll position stays."""
            if getattr(self, 'watching', False):
                return
            self.watching, tried = True, {}

            def work():
                import urllib.request
                import web_name
                from concurrent.futures import ThreadPoolExecutor

                def opener(url, headers, timeout):
                    return urllib.request.urlopen(web_name.request(url, headers=headers), timeout=timeout)
                monitor = xbmc.Monitor()
                with ThreadPoolExecutor(max_workers=2) as pool:
                    while not page_wait.idle(self.stop, monitor, 0.8):
                        if self.opening is not None or not self.data.get('settings', {}).get('frames'):      # the line is the channel's
                            continue
                        now = time.time()
                        todo = []
                        for ident, n, c in self.wanted():
                            have = live_still.cached(profile, c['stream'], now)
                            if have:
                                self.put_still(ident, n, have)
                            elif now - tried.get(c['stream'], 0) > live_still.LIFE:
                                tried[c['stream']] = now
                                todo.append((ident, n, c))
                        if todo:
                            done = 0
                            for (ident, n, c), got in zip(todo, pool.map(lambda x: live_still.fetch(profile, x[2]['stream'], opener), todo)):
                                if got and not self.stop.is_set():
                                    self.put_still(ident, n, got)
                                    done += 1
                            xbmc.log('Kodi iOS live: stills %d of %d' % (done, len(todo)), xbmc.LOGINFO)
            threading.Thread(target=work, daemon=True).start()

        def put_still(self, ident, n, path):
            entry = self.filled.get(ident)
            if not entry or n >= len(entry[1]):
                return
            item = entry[1][n]
            art = live_still.art_url(path)
            if item.getArt('fanart') != art:
                item.setArt({'thumb': item.getArt('thumb'), 'icon': item.getArt('icon'), 'fanart': art})

        def ask_tmdb(self, hints):
            """Details for the films and episodes now on: asked from a thread (TMDb Helper), kept, and the page redrawn once when there is something new."""
            if not hints or getattr(self, 'asking', False):
                return
            self.asking = True

            def work():
                import json
                import live_tmdb

                def rpc(directory):
                    reply = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Files.GetDirectory', 'params': {'directory': directory, 'media': 'video',
                                      'properties': ['title', 'year', 'rating', 'plot', 'art', 'runtime', 'genre', 'premiered'], 'limits': {'start': 0, 'end': 5}}})))
                    return (reply.get('result') or {}).get('files') or []
                try:
                    asked = live_tmdb.fill(profile, hints, rpc)
                except Exception as error:
                    xbmc.log('Kodi iOS live: TMDb details (%s)' % type(error).__name__, xbmc.LOGWARNING)
                    asked = 0
                self.asking = False
                if asked and not self.stop.is_set():
                    self.load()
            threading.Thread(target=work, daemon=True).start()

        def fill(self, control_id, cards, ready=lambda: None):
            """The cards in this list. ready(): called when the first of them are there; the rest of a long list joins behind them. The chosen channel stays chosen, by its own key,
            and the focus comes back only when this list had it: Kodi moves it away from a list that is empty for a moment (HOME PC, 2026-12-31: to the Live pill)."""
            try:
                ctl = self.getControl(control_id)
            except Exception:
                return
            with self.filling:
                old, _built = self.filled.get(control_id, (None, ()))
                if old == cards and old is not None:
                    return ready()
                chosen = ctl.getSelectedItem() if old else None
                key = chosen.getProperty('key') if chosen is not None else ''
                place = next((n for n, c in enumerate(cards) if key and str(c.get('key', '')) == key), None)
                if place is None:
                    place = min(max(ctl.getSelectedPosition(), 0), max(len(cards) - 1, 0)) if old else 0
                end = max(STILL_MAX, place + 12)
                built = items(cards[:end], xbmcgui)      # before the old ones go: the list is empty for no longer than Kodi needs
                try:
                    had = bool(old) and self.getFocusId() == control_id
                except Exception:      # noqa: BLE001 - nothing has the focus
                    had = False
                with self.lists:
                    ctl.reset()
                    self.filled[control_id] = (cards, built)
                    if built:
                        ctl.addItems(built)
                        if place:
                            ctl.selectItem(place)
                if built and had:
                    self.setFocusId(control_id)
            ready()
            if len(cards) <= end:
                return
            rest = items(cards[end:], xbmcgui, end)
            with self.filling:
                if self.stop.is_set() or self.filled.get(control_id, (None, None))[1] is not built:      # another tab or a newer answer is in this list by now
                    return
                place = ctl.getSelectedPosition()
                with self.lists:
                    built.extend(rest)
                    ctl.addItems(rest)      # Kodi binds the whole list again and goes back to its first row
                    if place > 0:
                        ctl.selectItem(place)

        def logos_saved(self):
            """The logos that were just saved, on the rows they belong to: nothing is drawn again."""
            with self.filling:
                for cards, built in self.filled.values():
                    for c, item in zip(cards[:STILL_MAX], built):
                        logo = live_logos.local(c.get('logo', ''))
                        if logo != c.get('logo', '') and item.getArt('thumb') != logo:
                            item.setArt({'thumb': logo, 'icon': logo})

        def card_at(self, control_id):
            ctl = self.getControl(control_id)
            with self.lists:
                item = ctl.getSelectedItem()
            if item is None or item.getProperty('kind') == 'header':
                return None
            return {'label': item.getLabel(), 'show': item.getLabel2(), 'logo': item.getArt('thumb'), 'url': item.getProperty('url'), 'key': item.getProperty('key'),
                    'fav': item.getProperty('fav'), 'times': item.getProperty('times'), 'meta2': item.getProperty('meta2'), 'alts': [u for u in item.getProperty('alts').split('\n') if u], 'plot': item.getProperty('plot'), 'poster': item.getProperty('poster'), 'meta': item.getProperty('meta'),
                    'cat': item.getProperty('cat'), 'next': item.getProperty('next'), 'ver': item.getProperty('ver')}

        def watch_now(self, card):
            if os.name == 'nt':
                import tv_busy
                if tv_busy.blocks(card.get('label'), xbmc, xbmcgui):      # a film is on the TV
                    return
            if os.name != 'nt':
                return self.open_here(card)
            import live_opening_ring      # Windows: the opening card at once (the channel's logo, name and programme on now); it closes at the first picture (watch)
            self.ring = live_opening_ring.show(xbmcgui, HERE, card)
            self.stop.set()      # the lists still in the line are not fetched while the channel starts
            self.started = play(card, profile, xbmc, xbmcgui, notify, None, ring=getattr(self, 'ring', None))
            self.finish()
            if self.ring is None:
                xbmc.executebuiltin('Dialog.Close(all,true)')

        def open_here(self, card):
            """A phone: the channel opens while this list stays, so Back has something to end (it was Home without a sign, and no Back: Android, 2026-12-31). A tap on another
            channel ends this opening first."""
            with self.turn:
                now = self.opening
                if now is None:
                    self.wanted, self.opening = card, Held(self, card)
                    threading.Thread(target=self.openings, daemon=True).start()
                elif now.cancelled or now.card.get('url') != card.get('url'):
                    self.wanted, now.cancelled = card, True

        def openings(self):
            try:
                while True:
                    with self.turn:
                        card, self.wanted = self.wanted, None
                        if card is None:
                            self.opening = None
                            return
                        held = self.opening = Held(self, card)
                    del _HEARD[:]
                    started = play(card, profile, xbmc, xbmcgui, notify, None, ring=held)
                    if held.cancelled and not _HEARD:      # Back while its playlist was read: Kodi was asked nothing, and what may play behind the list goes on
                        continue
                    watch(started, profile, xbmc, notify, ring=held, reopen=True)
                    if held.over:
                        return
            finally:
                self.opening = None

        def end_opening(self):
            """-> True when a channel was opening here: it is given up."""
            with self.turn:
                now = self.opening
                if now is None or now.over or now.cancelled and self.wanted is None:
                    return False
                self.wanted, now.cancelled = None, True
                return True

        def menu(self, card):
            """A long press on a channel (a tap plays it at once): add it to Your channels (the row at the top of For you) or take it off, or hide it."""
            import choice_sheet
            fav = bool(card['fav'])
            spec = {'heading': card['label'], 'sub': t('In Your channels') if fav else t('Live'),
                    'rows': [{'label': t('Remove from Your channels') if fav else t('Add to Your channels'), 'tint': 'FF3A3A3C', 'glyph': 'star.png', 'plain': True},
                             {'label': t('Hide this channel'), 'danger': True, 'tint': 'FF4A2523', 'glyph': 'eye-slash.png'}]}
            first = 0
            if os.name == 'nt':        # Windows (design round 4): Watch now heads the menu
                spec['rows'].insert(0, {'label': t('Watch now'), 'tint': 'FF3A3A3C', 'glyph': 'play.png', 'plain': True})
                first = 1
            choice = choice_sheet.choose(spec)
            channel = {'id': card['key'], 'url': card['url']}
            if first and choice == 0:
                self.watch_now(card)
            elif choice == first:
                lt.toggle(profile, 'fav', channel)
                self.load()
            elif choice == first + 1:
                lt.toggle(profile, 'hidden', channel)
                self.load()

        def go(self, tab, cat=''):
            if (tab, cat) != (self.tab, self.cat):
                with self.filling:
                    self.filled.pop(lp.CAT_ALL, None)      # another group: from its top, whatever was chosen in the last one
            self.tab, self.cat = tab, cat
            self.paint()

        def ask_area(self):
            area = self.data.get('area', '')
            text = xbmcgui.Dialog().input(t('Your area: a city, town or state'), defaultt=area, type=xbmcgui.INPUT_ALPHANUM)
            if text is None or text.strip() == area:
                return
            lv.set_setting(profile, 'area', text.strip())
            self.load()

        def edit(self, start=''):
            xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,live_edit%s)' % (',' + start if start else ''))
            self.finish()

        def back(self):
            if self.end_opening():
                return
            if self.tab != 'foryou' and mode != 'sports':
                self.go('foryou')
            else:
                self.finish()

        def onAction(self, action):
            code = action.getId()
            # Holding a channel opens its menu and never means Back; the second action of the same press does nothing (favourites_page.onAction, ISSUE-322).
            if code in LONG or code == 10:
                if self.getFocusId() in LISTS:
                    card = self.card_at(self.getFocusId())
                    if card is not None:
                        if time.time() - getattr(self, 'menu_done', 0) >= 1.5:
                            self.menu(card)
                        self.menu_done = time.time()
                        return
            if code in BACK_KEYS:
                self.back()

        def onClick(self, control):
            if control == lp.BACK:
                self.back()
            elif control == lp.REFRESH:
                self.setProperty('sub', t('Updating…'))
                self.load()
            elif control == SEARCH:
                self.edit('channels')
            elif control == lp.EDIT or control == lp.CHOOSE:
                self.edit()
            elif control == lp.RETRY:
                self.setProperty('sub', t('Loading'))
                self.load()
            elif control in (lp.CHECK, lp.ADD):
                xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,accounts_page)')
            elif control in (lp.AREA, lp.AREA2, 9125):
                self.ask_area()
            elif os.name == 'nt' and TAB0 <= control < TAB0 + 80:
                self.tab_clicked(control)
            elif control == lp.TABLIST:
                ctl = self.getControl(lp.TABLIST)
                with self.lists:
                    item = ctl.getSelectedItem()
                key = item.getProperty('key') if item else ''
                if key.startswith('cat:'):
                    self.go('cat', key[4:])
                elif key:
                    self.go(key)
            elif control == lp.SEE_LOCAL:
                self.go('local')
            elif lp.SEE_CAT0 <= control < lp.SEE_CAT0 + len(lp.CATS):
                self.go('cat', lp.CATS[control - lp.SEE_CAT0])
            elif control in LISTS:
                card = self.card_at(control)
                if card and time.time() - getattr(self, 'menu_done', 0) >= 1.5:   # a long press can also arrive as a click: it opened the menu, not a play
                    self.watch_now(card)

        def finish(self):
            self.end_opening()
            self.stop.set()
            self.close()

    while True:      # again after a channel: its list comes back at once (_list_next)
        try:
            page = Page(lp.WINDOW, HERE, 'Default', '1080i')
        except RuntimeError:
            xbmcvfs.listdir(os.path.join(xbmcvfs.translatePath('special://skin/'), 'portrait') + '/')
            page = Page(lp.WINDOW, HERE, 'Default', '1080i')
        page.doModal()
        if hasattr(page, 'stop'):
            page.stop.set()
        started = getattr(page, 'started', None)
        ring = getattr(page, 'ring', None)
        del page
        if not started or not watch(started, profile, xbmc, notify, ring=ring, reopen=ring is not None):
            return
        ran, waiting[:] = time.time(), [True]


if __name__ == '__main__':
    run(sys.argv[1:])

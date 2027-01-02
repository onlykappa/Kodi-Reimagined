"""One line in Kodi's log for each send to a TV (Sir, 2026-12-28: many tests, "every real send writes one line"), so results are read from the log and not remembered.

Only the fixed words below and numbers are written: no title, address, host, file name or TV name. Whatever else is handed in becomes ''."""
import json
import re
import time
import urllib.parse

WAYS = ('airplay', 'roku', 'chromecast', 'dlna')
SOURCES = ('debrid', 'drive', 'file', 'live', 'phone', 'web')      # phone: only this phone can open it; web: any other link (a free file host cannot be told from another site)
FORMATS = ('MKV', 'MP4', 'M4V', 'MOV', 'AVI', 'WEBM', 'TS', 'M2TS', 'HLS')
SUBS = ('off', 'download', 'own')                                  # what Kodi showed: a downloaded file, or a track inside the video
OUTCOMES = ('playing', 'failed', 'unknown', 'aborted')             # unknown: the TV took the link and does not say more
REASONS = ('refused', 'not_started', 'no_answer', 'phone_only', 'site_only', 'error', 'slow', 'no_tv', 'stopped')      # stopped: it played, then ended within the first moments
SUB_WHY = ('no_file', 'format', 'unknown')                         # why the chosen subtitle was not handed over
DEBRID = ('real-debrid.com', 'alldebrid.com', 'debrid.it', 'torbox.app', 'premiumize.me', 'energycdn.com')


def _word(value, words):
    return value if value in words else ''


def source_of(playing, live=False):
    link = str(playing or '').split('|', 1)[0]
    try:
        import cast_ready
        if cast_ready.item_id(link):
            return 'drive'
    except Exception:
        pass
    if live:
        return 'live'
    parts = urllib.parse.urlsplit(link)
    if parts.scheme not in ('http', 'https'):
        return 'file'
    host = (parts.hostname or '').lower()
    if host in ('127.0.0.1', 'localhost', '::1', '0.0.0.0'):
        return 'phone'
    return 'debrid' if any(host == name or host.endswith('.' + name) for name in DEBRID) else 'web'


def format_of(playing):
    found = re.search(r'\.([a-z0-9]{2,4})$', urllib.parse.urlsplit(str(playing or '').split('|', 1)[0]).path.lower())
    name = found.group(1).upper() if found else ''
    return _word('HLS' if name == 'M3U8' else name, FORMATS)


def subtitle(xbmc):
    """What Kodi shows right now: off, download, own; '' when it does not say."""
    try:
        def ask(method, **params):
            return json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params}))).get('result')
        player = next(one['playerid'] for one in ask('Player.GetActivePlayers') if one.get('type') == 'video')
        import tv_subtitle
        found = tv_subtitle.chosen(ask('Player.GetProperties', playerid=player, properties=['subtitleenabled', 'currentsubtitle', 'subtitles']))
        return '' if found['why'] else found['kind']
    except Exception:
        return ''


class Send:
    """Made when the person has chosen the TV; end() writes the line. Only the first end() counts."""

    def __init__(self, xbmc, way, playing, live=False):
        self.xbmc, self.began, self.over, self.first = xbmc, time.monotonic(), False, None
        self.fields = {'way': _word(way, WAYS), 'source': source_of(playing, live), 'format': format_of(playing), 'headers': '|' in str(playing or ''),
                       'sub': _word(subtitle(xbmc), SUBS), 'sub_sent': False, 'sub_why': ''}

    def subtitle(self, handed):
        """What airplay.send_subtitles did, {'kind', 'sent', 'why'}; None changes nothing."""
        if handed:
            self.fields.update(sub=_word(handed.get('kind'), SUBS), sub_sent=bool(handed.get('sent')), sub_why=_word(handed.get('why'), SUB_WHY))

    def playing(self):
        """The TV said so now; the line itself waits until it is clear that it stays."""
        self.first = round(time.monotonic() - self.began, 1)

    def end(self, outcome, reason=''):
        if self.over:
            return
        self.over = True
        outcome = _word(outcome, OUTCOMES) or 'failed'
        try:
            import diagnostics
            diagnostics.event(lambda text: self.xbmc.log(text, self.xbmc.LOGINFO), 'tv', 'send', outcome=outcome, reason=_word(reason, REASONS),
                              first_s=self.first if self.first is not None else round(time.monotonic() - self.began, 1) if outcome == 'playing' else None, **self.fields)
        except Exception:      # a line that cannot be written never stops a send
            pass


def reason_of(error):
    """The fixed word for an error of a send."""
    import urllib.error
    if getattr(error, 'reason_word', ''):
        return error.reason_word
    if isinstance(error, urllib.error.HTTPError):
        return 'refused'
    return 'no_answer' if isinstance(error, OSError) else 'not_started' if isinstance(error, RuntimeError) else 'error'

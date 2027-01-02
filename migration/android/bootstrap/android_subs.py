"""Android: the subtitle a person chose goes along to a Roku or a Chromecast (Play on TV). The TV reads the film from the internet, and this one small file from the phone.

Which file it is, its time shift and its writing are the shared code's answer (airplay.send_subtitles asks Kodi for AirPlay; here it hands over to Taken).
Only a file can go: Kodi does not give out the text of a track inside the film, and these TVs take no picture subtitle. A Roku takes one .srt (Media Assistant's
videoSubs), a Chromecast WebVTT, and only when the FILM's server allows it too (CORS): without that leave it would not play the film at all, so the server is
asked first and the film goes alone. A subtitle never stops a film: whatever goes wrong here, the film is sent without it.

The file has an address nobody can guess, only that TV gets it, and it is gone when the TV has read it. Added by scripts/android_payload.py; not in the iPhone app."""
import re
import socketserver
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer

READ_WAIT = 15          # seconds the file stays for a TV that plays and has not read it yet
AFTER = 3               # seconds it stays after that: some ask twice
ORIGIN = 'https://www.gstatic.com'      # where a Chromecast's own player comes from
CODES = {'pb': 'pt-BR', 'zt': 'zh-TW'}  # subtitle_match's two languages with a country
TIMES = re.compile(r'^\s*((?:\d+:)?\d{1,2}:\d{2}[.,]\d{1,3})\s*-->\s*((?:\d+:)?\d{1,2}:\d{2}[.,]\d{1,3})')
_now = [None]


def _clock(text, mark):
    rest, _, thousandth = text.replace(',', '.').partition('.')
    parts = [int(p) for p in rest.split(':')]
    return '%02d:%02d:%02d%s%s' % (*([0] * (3 - len(parts)) + parts), mark, thousandth.ljust(3, '0'))


def converted(data, ending):
    """The lines of a SubRip or WebVTT file as '.srt' or '.vtt' bytes, None when it has none. Colours, places and other marks a TV would show as text are left out; italic, bold and
    underline are in both ways of writing."""
    out, mark = [], '.' if ending == '.vtt' else ','
    for block in re.split(r'\n\s*\n', data.decode('utf-8-sig', 'replace').replace('\r\n', '\n').replace('\r', '\n')):
        lines = block.split('\n')
        at = next((n for n, line in enumerate(lines) if TIMES.match(line)), None)
        if at is None or re.match(r'\s*NOTE\b', lines[0]):
            continue
        said = re.sub(r'\{\\[^}]*\}', '', '\n'.join(line.strip() for line in lines[at + 1:] if line.strip()))
        said = re.sub(r'<(?!/?[ibu]>)[^<>\n]*>', '', said).strip()
        if said:
            when = TIMES.match(lines[at])
            out.append('%d\n%s --> %s\n%s\n' % (len(out) + 1, _clock(when.group(1), mark), _clock(when.group(2), mark), said))
    return (('WEBVTT\n\n' if ending == '.vtt' else '') + '\n'.join(out)).encode('utf-8') if out else None


class Taken:
    """Stands where AirPlay's framework stands: takes what airplay.send_subtitles hands over."""
    ordinal, path, language = -1, '', ''

    def kodi_airplay_subtitles(self, ordinal, path, language):
        self.ordinal, self.path, self.language = ordinal, path.decode('utf-8'), language.decode('utf-8')


class _Server(socketserver.ThreadingMixIn, HTTPServer):
    daemon_threads = True


class File:
    """One subtitle on the home Wi-Fi: only for `tv` (its address), only under this random path."""

    def __init__(self, data, ending, phone, tv):
        self.read, self.tried = 0.0, False
        self.path = '/%s/subtitle%s' % (uuid.uuid4().hex, ending)
        owner, kind = self, 'text/vtt; charset=utf-8' if ending == '.vtt' else 'application/x-subrip; charset=utf-8'

        class Handler(BaseHTTPRequestHandler):
            timeout = 10

            def log_message(self, *args):
                pass

            def answer(self, body):
                mine = self.client_address[0] == tv and self.path == owner.path
                self.send_response(200 if mine else 404)
                if mine:
                    owner.tried = True
                    self.send_header('Content-Type', kind)
                    self.send_header('Access-Control-Allow-Origin', '*')
                    self.send_header('Cache-Control', 'no-store')
                self.send_header('Content-Length', str(len(data) if mine else 0))
                self.end_headers()
                if mine and body:
                    self.wfile.write(data)
                    owner.read = time.monotonic()

            def do_GET(self):
                self.answer(True)

            def do_HEAD(self):
                self.answer(False)

        self.server = _Server((phone, 0), Handler)
        self.url = 'http://%s:%d%s' % (phone, self.server.server_port, self.path)
        threading.Thread(target=self.server.serve_forever, kwargs={'poll_interval': 0.1}, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()


class _Allowed(urllib.request.HTTPRedirectHandler):
    """Every server on the way must give the leave, not only the last."""

    def redirect_request(self, request, answer, code, message, headers, link):
        if headers.get('Access-Control-Allow-Origin') != '*':
            raise urllib.error.HTTPError(link, code, 'no leave', headers, answer)
        return super().redirect_request(request, answer, code, message, headers, link)


def film_allows(url, opener=None):
    """Whether the film's own server lets a Chromecast read the film once a subtitle comes along. Not sure counts as no."""
    try:
        asked = urllib.request.Request(url, headers={'Range': 'bytes=0-1', 'Origin': ORIGIN})
        with (opener or urllib.request.build_opener(_Allowed()).open)(asked, timeout=6) as answer:
            return (answer.headers.get('Access-Control-Allow-Origin') or '').strip() in ('*', ORIGIN)
    except Exception:
        return False


def ready(xbmc, dialog, cast, tv, url, line=None):
    """Just before the link goes out: puts the chosen subtitle where this TV can read it. `line`: the send's line in the log. Tells the person when a chosen one stays behind.
    Nothing here may stop the film: the page calls it before its own try, so every error ends here and the film goes alone."""
    try:
        _ready(xbmc, dialog, cast, tv, url, line)
    except Exception as error:
        try:
            close()
            xbmc.log('Kodi iOS Play on TV: subtitle left out (%s)' % type(error).__name__, xbmc.LOGWARNING)
        except Exception:
            pass


def _ready(xbmc, dialog, cast, tv, url, line):
    close()
    handed, why = None, ''
    try:
        import airplay
        import xbmcvfs
        taken = Taken()
        handed = airplay.send_subtitles(taken, xbmc, xbmcvfs)
        if handed and handed['kind'] != 'off':
            why = _put(taken, cast, tv, url)
    except Exception as error:
        why = type(error).__name__
    if not handed or handed['kind'] == 'off':
        return
    sent = _now[0] is not None
    xbmc.log('Kodi iOS Play on TV: subtitle for %s: %s' % (tv['kind'], 'ready' if sent else 'stays here (%s)' % (handed.get('why') or why)), xbmc.LOGINFO)
    if line:
        line.subtitle(dict(handed, sent=sent))
    if not sent:
        import android_tv
        dialog.notification('Play on TV', android_tv.say(android_tv.LEFT_HERE), 'info', 5000)


def _put(taken, cast, tv, url):
    """'' when the file is ready for the TV, else a word for the log."""
    if tv['kind'] not in ('roku', 'chromecast'):
        return 'kind of TV'
    if taken.ordinal != -2:
        return 'inside the film' if taken.ordinal >= 0 else 'not found'
    if not taken.path.lower().endswith(('.srt', '.vtt')):
        return 'picture'
    with open(taken.path, 'rb') as f:
        ending = '.vtt' if tv['kind'] == 'chromecast' else '.srt'
        data = converted(f.read(), ending)
    if not data:
        return 'no lines'
    phone = cast.phone_address()
    if not phone or not cast.home_address(phone) or not cast.home_address(tv['host']):
        return 'not on the home Wi-Fi'
    if tv['kind'] == 'chromecast' and not film_allows(url):
        return 'the film\'s server'
    _now[0] = File(data, ending, phone, tv['host'])
    _now[0].language = taken.language.split('|', 1)[0]
    return ''


def post(send):
    """cast.http_post for the Roku: the link for Media Assistant also names the subtitle. The old "Play on Roku" has no word for it."""
    def sent(link):
        if _now[0] and '/launch/' in link and '/15985' not in link:
            link += '&videoSubs=' + urllib.parse.quote(_now[0].url, safe='')
        return send(link)
    return sent


def load(message):
    """A Chromecast's LOAD with the subtitle in it, on from the start."""
    if _now[0]:
        import subtitle_match
        code = subtitle_match.language(getattr(_now[0], 'language', ''))
        message['media']['tracks'] = [{'trackId': 1, 'type': 'TEXT', 'subtype': 'SUBTITLES', 'name': 'Kodi', 'trackContentId': _now[0].url, 'trackContentType': 'text/vtt',
                                       'language': CODES.get(code, code) or 'und'}]
        message['activeTrackIds'] = [1]
    return message


def wait(xbmc):
    """The TV plays: the file stays until it is read, a few seconds at most."""
    if not _now[0]:
        return
    file, monitor, began = _now[0], xbmc.Monitor(), time.monotonic()
    while time.monotonic() - began < READ_WAIT and not (file.read and time.monotonic() - file.read >= AFTER):
        if monitor.waitForAbort(0.5):
            break
    xbmc.log('Kodi iOS Play on TV: the TV %s the subtitle' % ('read' if file.read else 'asked for but did not read' if file.tried else 'never asked for'), xbmc.LOGINFO)


def close():
    file, _now[0] = _now[0], None
    if file:
        file.close()

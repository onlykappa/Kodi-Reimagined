"""Download a hosted file (Sir, 2026-12-30: "downloads for hosted would be sick and easy!"): a person without a debrid service presses Download, sees the same quality card as for Stream
and the film is saved on this device by the queue that is there already (pc_downloads.py). The search is Stream's own (hosted_sources), called, not copied.

What is special about these files: their link runs out (a fresh one of the SAME file is taken, another file starts from the beginning), a web page may stand where the film was (the first
bytes and the length are looked at), and a site may ask us to wait (then it is left alone until its time). The link is kept only in the job, never logged. No Kodi imports. Python 3.8."""
import re
import time
import urllib.error
import urllib.parse
import urllib.request

import device_words
import own_pipeline
import web_name
from reimagined_words import t

KEYS = ('hosted', 'site', 'name', 'quality', 'size', 'bytes', 'url', 'headers', 'ref')
OTHERS = 2      # files kept for the case that the chosen one is dead: three in all (download_fallback.TOTAL)
ALWAYS_HERE = 'Free hosted files are always saved here'


class Gone(Exception):
    """The file is not there any more, and no fresh link was found."""


def item_of(found):
    """What a job keeps of a verified file; always every key, so the next file replaces the one before it whole."""
    size = int(found.get('size') or 0)
    return {'hosted': True, 'site': str(found.get('site') or ''), 'name': str(found.get('name') or ''), 'quality': own_pipeline.bucket_of(found.get('quality')),
            'size': size / float(1 << 30), 'bytes': size, 'url': found.get('url') or '', 'headers': dict(found.get('headers') or {}), 'ref': found.get('ref')}


def with_others(files, chosen):
    """The chosen file with the ones to fall back on: the same quality first, then the next one down, never a better (bigger) one than was asked for."""
    order = own_pipeline.BUCKETS
    first = order.index(own_pipeline.bucket_of(chosen.get('quality')))
    rest = [(order.index(own_pipeline.bucket_of(f.get('quality'))), n, f) for n, f in enumerate(files) if f.get('url') != chosen.get('url')]
    rest = sorted((entry for entry in rest if entry[0] >= first), key=lambda entry: entry[:2])
    return dict(item_of(chosen), alternates=[item_of(f) for _, _, f in rest[:OTHERS]])


# ---- pressing Download ------------------------------------------------------------------------------------------------------------------------------

def first(profile=None):
    """True when hosted files are the whole route (nobody signed in, P2P off): they are asked before anything else."""
    try:
        import free_http
        return free_http.route(profile, has_debrid=False) == 'free'
    except Exception:      # noqa: BLE001 - a state that cannot be read asks nobody
        return False


def searched(profile=None):
    """True when hosted files are the whole route and at least one provider is on: after an empty search there is nothing else to look at, and nothing to ask."""
    try:
        import hosted_providers
        return first(profile) and not hosted_providers.all_off(profile)
    except Exception:      # noqa: BLE001
        return False


def start(values, request, choose, how, cancel, deps, profile, notice):
    """Search, card, queue. -> True: handled (queued, or the person closed the card). False: no hosted file, the usual answer follows."""
    import hosted_shelf
    import own_play
    log = deps.get('log')
    try:
        begin = deps.get('hosted')
        if begin is None:
            import hosted_sources
            begin = lambda asked: hosted_sources.start(asked, cancel=cancel, log=log, has_debrid=False)
        scan = begin(dict(request, to_save=True))
        if scan is None:
            return False
        scan.shelf.takes = savable
        own_play.card_line(how, deps, own_play.HOSTED_LINE)
        found = scan.wait(own_play.hosted_sources_wait(), check=cancel)
        if found and not savable(found):      # the sources go on for one that can be saved
            scan.shelf.add(found)
            scan.shelf.asked.set()
            found = found if scan.shelf.any_box(cancel) else None
        if not found:
            scan.stop()
            own_pipeline.line(log, 'download hosted result=%s' % ('canceled' if cancel() else 'none'))
            return bool(cancel())
        try:
            scan.shelf.add(found)
            rank = lambda items: own_pipeline.rank(items, episode=request.get('media_type') == 'episode', fit=deps.get('fit'))
            rows = hosted_shelf.Rows(scan.shelf, rank)
            answer = choose(rows) if choose else ''
            if answer == own_pipeline.CANCEL or cancel():
                own_pipeline.line(log, 'download hosted result=canceled at=quality')
                return True
            chosen = hosted_shelf.chosen(rows, answer)['file']
            item = with_others(list(scan.shelf.files), chosen)
        finally:
            scan.stop()      # nothing more is asked
        queue(profile, item, request, notice)
        own_pipeline.line(log, 'download hosted result=queued quality=%s size=%.1f others=%d' % (item['quality'], item['size'], len(item['alternates'])))
        return True
    except Exception as error:      # noqa: BLE001
        own_pipeline.line(log, 'download hosted result=failed why=error:%s' % type(error).__name__)
        return False


class Season(object):
    """Several episodes of one season as hosted files, for own_download.run_season: every episode is searched, one card asks for the quality, and each episode gets its file."""
    workers = 2      # episodes searched at the same time: every search asks the same few sites
    OTHERS = 8.0     # seconds the other qualities of an episode are waited for once its first file is there

    def __init__(self, cancel, deps, profile):
        self.cancel, self.deps, self.profile = cancel, deps, profile

    def look(self, request):
        """-> the verified files of one episode, best first ([]: none)."""
        import hosted_shelf
        import own_play
        begin = self.deps.get('hosted')
        if begin is None:
            import hosted_sources
            begin = lambda asked: hosted_sources.start(asked, cancel=self.cancel, log=self.deps.get('log'), has_debrid=False)
        try:
            scan = begin(dict(request, to_save=True))
            if scan is None:
                return []
            scan.shelf.takes = savable
            try:
                found = scan.wait(own_play.hosted_sources_wait(), check=self.cancel)
                if not found:
                    return []
                shelf = scan.shelf
                shelf.add(found)
                shelf.asked.set()
                end = time.monotonic() + self.OTHERS
                while shelf.missing() and shelf.looking() and time.monotonic() < end and not self.cancel():
                    time.sleep(0.1)
                return own_pipeline.rank([hosted_shelf.row(item) for item in list(shelf.files)], episode=True, fit=self.deps.get('fit'))
            finally:
                scan.stop()
        except Exception as error:      # noqa: BLE001 - one episode that fails does not end the others
            own_pipeline.line(self.deps.get('log'), 'download season hosted episode failed why=error:%s' % type(error).__name__)
            return []

    def usable(self, rows):
        return list(rows)

    def pick(self, rows, wanted, episode=True):
        """-> (row, quality, another one than asked?). The quality asked for, else the next one down, and a bigger one only when there is nothing else."""
        order = own_pipeline.BUCKETS
        if not wanted:
            return rows[0], rows[0]['quality'], False
        ask = order.index(wanted)
        best = min(rows, key=lambda row: (order.index(row['quality']) < ask, abs(order.index(row['quality']) - ask)))
        return best, best['quality'], best['quality'] != wanted

    def ready(self, rows, row):
        return with_others([other['file'] for other in rows], row['file'])

    def queue(self, item, request, quality):
        return queue(self.profile, item, request, None)

    def instead(self):
        """The words for a season that is saved here although another place was chosen."""
        import own_download
        return ' \u00b7 ' + t(ALWAYS_HERE) if own_download._destination(own_download.state_dir(self.profile), None, None, 'episode') != 'pc' else ''


def queue(profile, item, request, notice):
    """Into the one list, on this device also when Drive or Premiumize is chosen; the notice says so then."""
    import own_download
    folder = own_download.state_dir(profile)
    movie = request.get('media_type') == 'movie'
    title = (request.get('title') if movie else request.get('show_title') or request.get('title')) or ''
    season, episode = ('', '') if movie else tuple('' if request.get(name) is None else str(request[name]) for name in ('season', 'episode'))      # season 0: the specials
    kind = 'movie' if movie else 'episode'
    elsewhere = own_download._destination(folder, None, None, kind) != 'pc'
    return own_download._to_pc(folder, item, request, kind, title, season, episode, notice, instead=t(ALWAYS_HERE) if elsewhere else '')


# ---- when its turn comes (pc_downloads_worker) --------------------------------------------------------------------------------------------------------

def open_url(url, headers=None, start=0):
    """pc_downloads' way to open a file, with the rules hosted files have: public addresses only, on every redirect too."""
    import hosted_sources
    import pc_downloads
    if not hosted_sources.public(url):
        raise Gone('not a public address')
    wait = hosted_sources.file_host_wait(url)
    if wait:
        raise pc_downloads.Waits(time.time() + wait)
    safe = urllib.parse.quote(url, safe=":/?&=%#@+,;~!*()'[]$")
    asked = dict(headers or {}, **({'Range': 'bytes=%d-' % start} if start else {}))
    try:
        return urllib.request.build_opener(hosted_sources._Redirects).open(web_name.request(safe, headers=asked), timeout=60)
    except urllib.error.HTTPError as error:
        until = pc_downloads.wait_of(error)
        if until:      # for every download from there, not for this one alone
            for asked_of in {url, error.geturl() or url}:
                hosted_sources.wait_for_file_host(asked_of, until - time.time())
        raise


def _look(item, fetch):
    """One byte of the stored link -> True: still this very file. Raises Waits when its site asks for a wait, OSError when nobody answers."""
    import hosted_sources
    import pc_downloads
    import stremio_source
    url = item.get('url')
    if not url:
        return False
    wait = hosted_sources.file_host_wait(url)
    if wait:
        raise pc_downloads.Waits(time.time() + wait)
    answer = fetch(url, headers=dict(item.get('headers') or {}), byte_range='bytes=0-0')
    wait = stremio_source.limited_for(answer)
    if wait:
        hosted_sources.wait_for_file_host(url, wait)
        raise pc_downloads.Waits(time.time() + wait)
    if not answer.get('status'):
        raise OSError('no answer: %s' % (answer.get('reason') or answer.get('error') or 'unknown'))
    size = re.search(r'/(\d+)$', (answer.get('headers') or {}).get('content-range', ''))
    return answer['status'] == 206 and bool(size) and int(size.group(1)) == item.get('bytes')


def link(item, request, last=True, fetch=None, again=None, search=None, cancel=None):
    """-> the address to fetch, with its headers: the stored one while it is good, else a fresh one of the same file, else (`last`: no other file is left) what a new search finds."""
    import hosted_sources
    fetch = fetch or hosted_sources.default_fetch
    if _look(item, fetch):
        return hosted_sources.play_url(item)
    again = again or getattr(hosted_sources, 'again', None)
    fresh = again(item['ref'], request) if again and item.get('ref') else None
    if fresh and fresh.get('url') and int(fresh.get('size') or 0) == item.get('bytes'):
        return hosted_sources.play_url(fresh)
    fresh = (search or _search)(item, request, cancel) if last else None
    if not fresh:
        raise Gone('no fresh link')
    item.update(item_of(fresh))      # the job keeps the file it goes on with (pc_downloads.run_one)
    return hosted_sources.play_url(fresh)


def _search(item, request, cancel=None):
    """The whole search once more: the same file when it is there, else one of the same quality. One whose link was taken away (the host refused the file itself): another file first."""
    import hosted_sources
    scan = hosted_sources.start(dict(request, to_save=True), cancel=cancel, has_debrid=False)
    if scan is None:
        return None
    try:
        found = scan.wait(hosted_sources.SCAN_SECONDS)
    finally:
        scan.stop()
    files = [f for f in [found] + list(found.get('alternatives') or []) if savable(f)] if found else []
    files = [f for f in files if own_pipeline.bucket_of(f.get('quality')) == item.get('quality')]
    same = [f for f in files if f.get('size') == item.get('bytes')]
    others = [f for f in files if f not in same]
    return next(iter(same + others if item.get('url') else others + same), None)


STARTS = (b'\x1a\x45\xdf\xa3',                  # Matroska, WebM
          b'\0\0\1\xba', b'\0\0\1\xb3',          # MPEG, VOB: a DVD's film. Laptop's list 227: a whole film of 5.7 GB was refused, its .mpg starts like this
          b'\x30\x26\xb2\x75\x8e\x66\xcf\x11',   # WMV
          b'FLV\x01')
BOXES = (b'ftyp', b'moov', b'mdat', b'free', b'wide')      # MP4, MOV
IMAGE = re.compile(r'(?i)\.(?:iso|img|nrg|mdf)$')          # a whole disc: no film file, and nothing here can read into it


def is_video(head):
    """The first bytes of a film file: Matroska / WebM, MP4 / MOV, AVI, MPEG / VOB, WMV, FLV, Ogg with a picture, or a transport stream (TS, and M2TS with its 4 bytes more per packet)."""
    return head.startswith(STARTS) or head[4:8] in BOXES or (head[:4] == b'RIFF' and head[8:12] == b'AVI ') \
        or (head[:4] == b'OggS' and any(word in head[:4096] for word in (b'\x80theora', b'BBCD\0', b'OVP80'))) \
        or any(len(head) > at + 2 * step and head[at:at + 1] == head[at + step:at + step + 1] == head[at + 2 * step:at + 2 * step + 1] == b'\x47' for at, step in ((0, 188), (4, 192)))


def unsavable(request, found):
    """For the sources: this search is for a download (`to_save`), and this file cannot be saved. Left out before it is checked, or one server's two looks go to it (test Kodi, 2026-12-31:
    a disc image beside a good file, "No sources found")."""
    return bool((request or {}).get('to_save')) and not savable(found)


def savable(found):
    """Is this a file the download would take? What judge() refuses anyway is not offered: a disc image by its name, or one whose first bytes are known already (8 are enough to say no)."""
    names = (str(found.get('name') or ''), urllib.parse.unquote(urllib.parse.urlsplit(str(found.get('url') or '')).path))
    head = found.get('head') or b''
    return not any(IMAGE.search(name.strip()) for name in names) and \
        (len(head) < 8 or is_video(head) or head[:4] in (b'RIFF', b'OggS') or b'\x47' in (head[:1], head[4:5]))


def judge(request, known=None):
    """-> look(first bytes, size, last bytes): raises WrongFile when this cannot be the film. An unknown length says nothing."""
    import hosted_length
    import hosted_sources
    import pc_downloads
    known = known or hosted_length.Known(request)

    def look(head, size, tail=b''):
        if not is_video(head):
            raise pc_downloads.WrongFile('not a video')
        if size < hosted_sources.MIN_BYTES:
            raise pc_downloads.WrongFile('too small')
        wrong = hosted_length.wrong(hosted_length.of_file(head, tail), known.seconds(), known.kind)
        if wrong:
            raise pc_downloads.WrongFile('too ' + wrong)
    return look

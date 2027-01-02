"""The file of "Report a problem" (phone: board v1.5/mobile-13, PC: board v1.2/settings-31): what goes in, how it is packed, where it is saved. What must stay out is report_privacy.py's.
Plain Python: the page (report_page.py) passes in what only Kodi knows. Nothing here asks the network and nothing is sent."""
import errno
import json
import os
import re
import time
import zipfile

import file_lock
import report_privacy as privacy
from notifications_skin import text_width
from reimagined_words import t

VERSION = '1.5'
FOLDER = 'Kodi reports'
INSIDE = 'kodi-report.txt'
LOG_BYTES = 8 * 1024 * 1024      # of each log, the newest part
OLD, NEW, ABOUT, FAILING = 'The log: the run before', 'The log: this run', 'The version', 'Failing providers'      # the file is always in English, for whoever helps
SECTIONS = (OLD, NEW, ABOUT, FAILING)


class Unclean(Exception):
    """The finished text still has something private in it: it is not saved, shown or shared."""


# ---- what goes in ------------------------------------------------------------------------------------------------------------------------------------------------------------
def read_log(path):
    try:
        with open(path, 'rb') as handle:
            handle.seek(0, 2)
            handle.seek(max(0, handle.tell() - LOG_BYTES))
            return handle.read().decode('utf-8', 'replace')
    except OSError:
        return ''


REASONS = {'refuses': 'Refused this phone', 'blocked': 'Refused this phone', 'vpn': 'Refused the VPN', 'no-answer': 'Did not answer', 'changed': 'The site changed',
           'setup': 'Needs setup', 'broken': 'No source for the test title', 'failed': 'Could not be reached', 'empty': 'No source for the test title',
           'no-match': 'No source for the test title', 'no-seeders': 'No source for the test title', 'no-stream': 'No source for the test title'}
FAILS = ('blocked', 'broken', 'failed', 'vpn')


def failing(rows):
    """[(name, reason in English)] of the providers that are on and fail. `rows`: the provider modules' own rows."""
    out = []
    for row in rows:
        if not row.get('off') and row.get('state') in FAILS:
            verdict = (row.get('record') or {}).get('verdict') or ''
            name = re.sub(r'\.[a-z]{2,6}$', '', str(row['name']))      # "Name.to" is a web address
            if name not in [n for n, _ in out]:
                out.append((name, REASONS.get(verdict) or REASONS[row['state']]))
    return out


def provider_rows(profile):
    """What the last checks said; a list that cannot be read is left out."""
    import provider_results
    out = []
    try:
        import stream_providers
        out += stream_providers.rows(profile)
    except Exception as error:      # noqa: BLE001
        _quiet('torrent sites', error)
    try:
        import hosted_providers
        out += hosted_providers.rows(provider_results.folder_of(profile))
    except Exception as error:      # noqa: BLE001
        _quiet('hosted files', error)
    try:
        import own_providers
        import own_sources
        out += own_providers.rows(own_sources.EXTRACTORS, profile)
    except Exception as error:      # noqa: BLE001
        _quiet('sports', error)
    return out


def _quiet(what, error):
    import quiet
    quiet.note('report %s' % what, error)


TITLE_KEYS = ('title', 'showtitle', 'tvshowtitle', 'originaltitle', 'original_title', 'episode_title', 'english_title', 'show', 'movie')
ADDONS = ('service.kodi.ios.bootstrap', 'plugin.video.kodi.ios.watch')
ASKS = (('VideoLibrary.GetMovies', 'movies', ['title', 'originaltitle']), ('VideoLibrary.GetTVShows', 'tvshows', ['title', 'originaltitle']),
        ('VideoLibrary.GetEpisodes', 'episodes', ['title', 'originaltitle', 'showtitle']), ('VideoLibrary.GetMusicVideos', 'musicvideos', ['title']))


def known_titles(profile, ask=None, addons=ADDONS):
    """The films, shows and episodes this phone knows: Kodi's library and the app's own files. They are only used to find them in the text."""
    out = set()

    def walk(value):
        if isinstance(value, dict):
            for key, inside in value.items():
                if key in TITLE_KEYS and isinstance(inside, str):
                    out.add(inside)
                else:
                    walk(inside)
        elif isinstance(value, (list, tuple)):
            for inside in value:
                walk(inside)

    for addon in addons:
        for where, _, files in os.walk(os.path.join(str(profile), 'addon_data', addon)):
            for name in files:
                path = os.path.join(where, name)
                try:
                    if name.endswith('.json') and os.path.getsize(path) < 12 * 1024 * 1024:
                        with open(path, encoding='utf-8') as handle:
                            walk(json.load(handle))
                except (OSError, ValueError, RecursionError):
                    continue
    for method, _, wanted in ASKS if ask else ():
        try:
            walk(json.loads(ask(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': {'properties': wanted}}))).get('result') or {})
        except (ValueError, AttributeError):
            continue
    try:      # the titles of the checks
        import hosted_providers
        import stream_providers
        walk([hosted_providers.FILMS, hosted_providers.POPULAR, [s for _, s in stream_providers.SAMPLES], list(stream_providers.MORE.values())])
    except Exception as error:      # noqa: BLE001
        _quiet('test titles', error)
    return out


def system_line(info, android, kind=''):
    """'iOS 18.2 · iPhone' or 'Android 15 · phone' out of Kodi's own words; never the phone's own name, which often is a person's."""
    found = re.search(r'\b(Android|\w{1,4}OS)\b\D{0,12}(\d+(?:\.\d+)*)', str(info or ''))      # the system's own name for itself
    model = re.match(r'iP[A-Za-z]+', str(kind or ''))      # the maker's word for it: iPad13,1 is an iPad
    phone = model[0] if model and not android else 'phone'
    return '%s %s \u00b7 %s' % (found[1], found[2], phone) if found else phone


# ---- the report ----------------------------------------------------------------------------------------------------------------------------------------------------------------
class Report:
    """Its finished lines (with marks where something was taken out) by section, and how many lines were left out whole."""

    def __init__(self, sections, left, titles):
        self.sections, self.left, self.titles = sections, left, titles

    def text(self):
        """The file, checked as it stands. Unclean when anything private is in it."""
        out = ['Kodi Reimagined: a problem', '']
        for name, lines in self.sections:
            out += [name] + ['  ' + privacy.bare(line) for line in lines] + ['']
        out.append('Left out because it could not be checked: %d %s' % (self.left, 'line' if self.left == 1 else 'lines'))
        text = '\n'.join(out) + '\n'
        check(text, self.titles)
        return text


FIXED = SECTIONS + ('Kodi Reimagined: a problem', 'Not in this file: it could not be read.')


def check(text, titles):
    """The last look at the finished text, line by line. Raises Unclean with the kinds found, never with the words."""
    found = set()
    for line in text.splitlines():
        if line.strip() not in FIXED:
            found.update(privacy.faults(line, titles))
    if found:
        raise Unclean(', '.join(sorted(found)))


def make(logs, about, providers, titles, phrases):
    """logs: (the run before, this run) as text. about: lines. providers: failing()'s. titles: names of films and shows to look for."""
    names = {name.casefold() for name, _ in providers}
    titles = privacy.Titles(x for x in titles if str(x).casefold() not in names)
    sections, left = [], 0
    for name, text in zip((OLD, NEW), logs):
        if not text:
            sections.append((name, ['Not in this file: it could not be read.']))
            continue
        lines, gone = privacy.log_lines(text, phrases)
        lines, more = privacy.finish(lines, titles)
        left += gone + more
        sections.append((name, lines))
    for name, lines in ((ABOUT, list(about)), (FAILING, ['%s: %s' % row for row in providers] or ['None are failing right now'])):
        lines, more = privacy.finish(lines, titles)
        left += more
        sections.append((name, lines))
    return Report(sections, left, titles)


# ---- the file --------------------------------------------------------------------------------------------------------------------------------------------------------------
def folder(home, android):
    if android:
        return '/storage/emulated/0/Download/' + FOLDER
    import updates
    return str(updates.updates_folder(home).with_name(FOLDER))


def place(android):
    """Where it is, in the words of the phone."""
    return '%s \u203a %s' % (t('Downloads'), FOLDER) if android else 'Files \u203a Kodi \u203a ' + FOLDER


def free_name(where, now):
    day = time.strftime('%Y-%m-%d', time.localtime(now))
    name, n = 'kodi-report-%s.zip' % day, 2
    while os.path.exists(os.path.join(where, name)):
        name, n = 'kodi-report-%s-%d.zip' % (day, n), n + 1
    return name


def inside(path):
    with zipfile.ZipFile(path) as pack:
        if pack.namelist() != [INSIDE]:
            raise Unclean('another file')
        return pack.read(INSIDE).decode('utf-8')


def save(report, where, now=None):
    """Packs it and looks at what was really written before the file gets its name -> its path."""
    text = report.text()
    os.makedirs(where, exist_ok=True)
    path = os.path.join(where, free_name(where, time.time() if now is None else now))
    part = path + '.part'
    try:
        with zipfile.ZipFile(part, 'w', zipfile.ZIP_DEFLATED) as pack:
            pack.writestr(INSIDE, text)
        check(inside(part), report.titles)
        file_lock.replace(part, path)
    finally:
        if os.path.exists(part):
            os.remove(part)
    return path


def trouble(error):
    """Why it was not saved: 'room' | 'folder' | 'private' | 'other'. A full disk has a number of its own in Windows."""
    if isinstance(error, OSError) and (error.errno in (errno.ENOSPC, getattr(errno, 'EDQUOT', errno.ENOSPC)) or getattr(error, 'winerror', None) in (39, 112)):
        return 'room'
    if isinstance(error, PermissionError) or _refused(error):
        return 'folder'
    return 'private' if isinstance(error, Unclean) else 'other'


def _refused(error):
    """Windows' Controlled folder access says "not found" (2) for a file or folder that is being made, although the folder it goes into is there (Videos on a PC, 2026-12-30)."""
    return isinstance(error, FileNotFoundError) and bool(error.filename) and error.filename2 is None and os.path.isdir(os.path.dirname(os.path.abspath(str(error.filename))))


def why(error):
    """(the red card's line, what to do) when it was not saved, in a phone's words."""
    kind = trouble(error)
    if kind == 'room':
        return t('There is no room left on this phone.'), t('Free some space, then try again.')
    if kind == 'folder':
        return t('Kodi may not use the folder.'), t('Let Kodi use your files, then try again.')
    if kind == 'private':
        return t('Something private could not be taken out.'), t('So the file was not kept.')
    return t('Something went wrong on this phone.'), t('Try again in a moment.')


def size_words(count):
    return '%d KB' % max(1, round(count / 1024)) if count < 1024 * 1024 else '%.1f MB' % (count / 1048576)


# ---- what is in it, for the page --------------------------------------------------------------------------------------------------------------------------------------------
TAGS = {privacy.TITLE: 'a title', privacy.ADDRESS: 'an address', privacy.KEY: 'a key', privacy.OTHER: 'left out'}
CAPS = {OLD: 'The log \u00b7 the run before', NEW: 'The log \u00b7 this run', ABOUT: 'The version', FAILING: 'Failing providers'}


def wrapped(line, width, size, say=t):
    """The lines one line of the file needs on the page. What was taken out is one word that is never cut in two."""
    words = [w for w in line.replace('[', '(').replace(']', ')').split(' ') if w]
    wide = lambda text: text_width(privacy.MARK.sub(lambda m: say(TAGS[m[1]]), text), size)
    out, now = [], ''
    for word in words:
        while wide(word) > width and not privacy.MARK.search(word):      # a very long word: in pieces
            cut = next(n for n in range(len(word) - 1, 0, -1) if wide(word[:n]) <= width)
            out, now, word = out + ([now] if now else []) + [word[:cut]], '', word[cut:]
        if now and wide(now + ' ' + word) > width:
            out, now = out + [now], word
        else:
            now = now + ' ' + word if now else word
    return out + [now] if now else out


def view(report, width, size):
    """[{'kind': cap | text | pad, 'pos', 'label'}] of the page "In the file"."""
    report.text()      # what is shown is looked at too
    out = []
    for name, lines in report.sections:
        say = str if name in (OLD, NEW) else t      # the log is English, so what stands in its lines is too: one language, as in the file
        body = [part for line in lines for part in wrapped(t(line) if name == FAILING and line in TRANSLATED else line, width, size, say)]
        out.append({'kind': 'cap', 'pos': '', 'label': t(CAPS[name])})
        rows = [''] + body + ['']
        for n, text in enumerate(rows):
            out.append({'kind': 'text', 'pos': 'first' if not n else 'last' if n == len(rows) - 1 else 'mid', 'label': coloured(text, say)})
        out.append({'kind': 'pad', 'pos': '', 'label': ''})
    notes = [t('Grey words show what was taken out. They are shown here so you can see it.')]
    if report.left:
        notes.append(t('%d lines were left out because Kodi could not check them.') % report.left)
    for note in notes:
        out += [{'kind': 'note', 'pos': '', 'label': part} for part in wrapped(note, width, size)]
    return out


TRANSLATED = ('None are failing right now',)


def coloured(text, say=t):
    return privacy.MARK.sub(lambda m: '[COLOR FF8E8E93]%s[/COLOR]' % say(TAGS[m[1]]), text)

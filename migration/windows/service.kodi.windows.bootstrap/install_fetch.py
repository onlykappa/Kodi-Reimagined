"""A missing part's zip from the place the add-on itself names (install help, board addon-windows-07). Host-tested (scripts/test_install_fetch.py). Python 3.8.

Only after the person said yes to that place. The place is install_reason.proven_site's address: nothing is guessed and no addresses are built in. Only a shared code
site with a public file list can be searched (GitHub); anything else is "not found", and the card asks for the file instead. https only, and the zip must be the
add-on that was asked for."""
import json
import os
import re
import shutil
import tempfile
import zipfile
from urllib.parse import quote, urlsplit

LIMIT = 20 * 1024 * 1024       # a repository or helper add-on is far smaller
TIMEOUT = 20
HOSTS = ('api.github.com', 'raw.githubusercontent.com')
ENTRIES, UNPACKED = 3000, 200 * 1024 * 1024       # a zip that unpacks past these is refused before anything reads it


def github_repository(address):
    """(owner, repository) from a https://github.com/<owner>/<repository> address, else None."""
    parts = urlsplit(address)
    if parts.scheme != 'https' or (parts.hostname or '') not in ('github.com', 'www.github.com'):
        return None
    words = parts.path.strip('/').split('/')
    if len(words) < 2 or not all(re.match(r'^[\w.\-]+$', w) and w.strip('.') for w in words[:2]):
        return None
    name = words[1][:-4] if words[1].endswith('.git') else words[1]
    return words[0], name


def _number(version):
    return [int(n) for n in re.findall(r'\d+', version)]


def meets(version, minimum):
    return not minimum or _number(version) >= _number(minimum)


def newest_zip(paths, part, minimum=''):
    """The path of <part>-<version>.zip with the highest version that meets `minimum` among a repository's files, else None."""
    pattern = re.compile(r'(?:^|/)%s-(\d[\w.+~\-]*)\.zip$' % re.escape(part))
    found = [(match.group(1), path) for path, match in ((p, pattern.search(p)) for p in paths) if match and meets(match.group(1), minimum)]
    return max(found, key=lambda item: _number(item[0]))[1] if found else None


def _allowed(url):
    parts = urlsplit(url)
    return parts.scheme == 'https' and parts.hostname in HOSTS


def read_https(url):
    """The bytes at a GitHub address, never more than LIMIT. A redirect to anywhere else, or to plain http, is refused."""
    from urllib.request import Request, urlopen
    if not _allowed(url):
        raise ValueError('not allowed')
    with urlopen(Request(url, headers={'User-Agent': 'Kodi'}), timeout=TIMEOUT) as answer:
        if not _allowed(answer.geturl()):
            raise ValueError('not allowed')
        data = answer.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError('too large')
    return data


def locate(address, part, minimum='', read=read_https):
    """The https address of the part's zip in the named repository, else None: not there, a list cut short, a refusal (rate limit, 404) or an unclear answer all mean
    "not found". Raises OSError only when the site cannot be reached."""
    from urllib.error import HTTPError
    where = github_repository(address)
    if not where:
        return None
    try:
        tree = json.loads(read('https://api.github.com/repos/%s/%s/git/trees/HEAD?recursive=1' % where).decode('utf-8'))
        if tree.get('truncated'):
            return None
        path = newest_zip([str(entry.get('path', '')) for entry in tree['tree']], part, minimum)
    except HTTPError:      # the server answered; before OSError, of which it is a kind
        return None
    except (ValueError, KeyError, TypeError, AttributeError):
        return None
    return 'https://raw.githubusercontent.com/%s/%s/HEAD/%s' % (where + (quote(path),)) if path else None


def reasonable(path):
    """Whether a zip is safe to open further: not too many files, not unpacking to something huge."""
    try:
        with zipfile.ZipFile(path) as z:
            entries = z.infolist()
    except (OSError, zipfile.BadZipFile):
        return False
    return len(entries) <= ENTRIES and sum(e.file_size for e in entries) <= UNPACKED


def download(url, part, folder, inspect, minimum='', read=read_https):
    """The zip saved in `folder`, checked: a single plain add-on of a sensible size whose id is `part` and whose own version meets `minimum`. None when it is not that.
    inspect: zip_install.inspect."""
    data = read(url)
    os.makedirs(folder, exist_ok=True)
    target = os.path.join(folder, '%s.zip' % re.sub(r'[^\w.\-]', '_', part))
    with open(target, 'wb') as out:
        out.write(data)
    info = inspect(target) if reasonable(target) else {}
    if info.get('ok') and info.get('id') == part and meets(info.get('version', ''), minimum):
        return target
    os.remove(target)
    return None


class OldKept(OSError):
    """An installed add-on could not be put back; its only copy is in .kept, which is left on disk."""

    def __init__(self, kept):
        OSError.__init__(self, 'the installed add-on could not be put back')
        self.kept = kept


def put_back(old, target, wait=None):
    """Move the old add-on back, a few times: an antivirus or an open file holds a folder for a moment. True when it is back."""
    import time
    for attempt in range(5):
        try:
            os.rename(old, target)
            return True
        except OSError:
            (wait or time.sleep)(0.2 * (attempt + 1))
    return False


def unpack_whole(path, folder, addons, unpack, wait=None):
    """Unpack an add-on zip so that it is there completely or not at all: into a temporary folder beside the add-ons folder, then moved into place. An add-on already
    installed stays as it was when anything fails. unpack: zip_install.unpack. The add-on's folder."""
    if not reasonable(path):
        raise ValueError('zip too large')
    staging = tempfile.mkdtemp(prefix='kr-install-', dir=os.path.dirname(os.path.normpath(addons)))
    keep = False
    try:
        unpacked = unpack(path, folder, os.path.join(staging, 'new'))
        target, old = os.path.join(addons, folder), os.path.join(staging, 'old')
        had = os.path.isdir(target)
        if had:
            os.rename(target, old)
        try:
            os.rename(unpacked, target)
        except OSError:
            if had and not put_back(old, target, wait):
                keep = True      # never delete the last copy
                raise OldKept(old)
            raise
        return target
    finally:
        if not keep:
            shutil.rmtree(staging, ignore_errors=True)

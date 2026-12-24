"""A missing part's zip from the place the add-on itself names (install help, board addon-windows-07). Host-tested (scripts/test_install_fetch.py). Python 3.8.

Only after the person said yes to that place. The place is install_reason.proven_site's address: nothing is guessed and no addresses are built in. Only a shared code
site with a public file list can be searched (GitHub); anything else is "not found", and the card asks for the file instead. https only, and the zip must be the
add-on that was asked for."""
import json
import os
import re
import zipfile
from urllib.parse import quote, urlsplit

LIMIT = 20 * 1024 * 1024       # a repository or helper add-on is far smaller
TIMEOUT = 20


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


def newest_zip(paths, part):
    """The path of <part>-<version>.zip with the highest version among a repository's files, else None."""
    pattern = re.compile(r'(?:^|/)%s-(\d[\w.+~\-]*)\.zip$' % re.escape(part))
    found = [(match.group(1), path) for path, match in ((p, pattern.search(p)) for p in paths) if match]
    return max(found, key=lambda item: _number(item[0]))[1] if found else None


def read_https(url):
    """The bytes at an https address, never more than LIMIT, never by way of plain http."""
    from urllib.request import Request, urlopen
    if urlsplit(url).scheme != 'https':
        raise ValueError('not https')
    with urlopen(Request(url, headers={'User-Agent': 'Kodi'}), timeout=TIMEOUT) as answer:
        if urlsplit(answer.geturl()).scheme != 'https':
            raise ValueError('not https')
        data = answer.read(LIMIT + 1)
    if len(data) > LIMIT:
        raise ValueError('too large')
    return data


def locate(address, part, read=read_https):
    """The https address of the part's zip in the named repository, else None. Raises OSError when the site cannot be reached."""
    where = github_repository(address)
    if not where:
        return None
    tree = json.loads(read('https://api.github.com/repos/%s/%s/git/trees/HEAD?recursive=1' % where).decode('utf-8'))
    path = newest_zip([entry.get('path', '') for entry in tree.get('tree', [])], part)
    return 'https://raw.githubusercontent.com/%s/%s/HEAD/%s' % (where + (quote(path),)) if path else None


def download(url, part, folder, inspect, read=read_https):
    """The zip saved in `folder`, checked: a single plain add-on whose id is `part`. None when it is not that. inspect: zip_install.inspect."""
    data = read(url)
    os.makedirs(folder, exist_ok=True)
    target = os.path.join(folder, '%s.zip' % re.sub(r'[^\w.\-]', '_', part))
    with open(target, 'wb') as out:
        out.write(data)
    info = inspect(target)
    if info.get('ok') and info.get('id') == part and zipfile.is_zipfile(target):
        return target
    os.remove(target)
    return None

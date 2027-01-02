"""The rules of the files browser page (files_browser.py): turning a directory listing into rows, and the words. Plain Python, tested without Kodi."""
import urllib.parse

EMPTY = 'Nothing here yet.'
EMPTY_FAILED = "Couldn't open this folder. Go back and try again."


def size_text(size):
    try:
        value = float(size)
    except (TypeError, ValueError):
        return ''
    if value >= 1e9:
        return '%.1f GB' % (value / 1e9)
    if value >= 5e5:
        return '%d MB' % round(value / 1e6)
    return ''


def rows(files):
    """[{name, file, kind ('folder'|'video'), detail}] from Files.GetDirectory's `files`: folders first (each group in the order given), a row with no name or path dropped."""
    out = []
    for entry in files or []:
        name = str(entry.get('label') or '').strip()
        path = entry.get('file') or ''
        if not name or not path:
            continue
        folder = entry.get('filetype') == 'directory'
        out.append({'name': name, 'file': path, 'kind': 'folder' if folder else 'video', 'detail': '' if folder else size_text(entry.get('size'))})
    return [r for r in out if r['kind'] == 'folder'] + [r for r in out if r['kind'] != 'folder']


def with_query(path, text):
    """The plugin path with &query=<text> (Google Drive's _search)."""
    return path + ('&' if '?' in path else '?') + urllib.parse.urlencode({'query': text})


def command(title, path, search=False):
    """The RunScript that opens the browser on `path`."""
    return 'RunScript(service.kodi.ios.bootstrap,files_browser,%s,%s%s)' % (title.replace(',', ' '), urllib.parse.quote(path, safe=''), ',search' if search else '')

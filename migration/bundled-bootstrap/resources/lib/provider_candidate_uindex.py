"""Owner-approved UIndex public-list reader.

Public HTML captured 2026-12-28. Metadata only, Python 3.8 standard library.
Featured catalog entries are metadata, not torrent source rows.
"""
from html.parser import HTMLParser
from urllib.parse import parse_qs, quote_plus, urlsplit



class Rows(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows, self.row, self.cell, self.text = [], None, '', []

    def handle_starttag(self, tag, attributes):
        import independent_sites as sites
        attrs = dict(attributes)
        if tag == 'tr':
            self.row = {}
        if self.row is None:
            return
        if tag == 'td':
            self.cell, self.text = attrs.get('class', ''), []
        if tag == 'a':
            href = attrs.get('href', '')
            if href.startswith('magnet:?'):
                digest = next((value[9:] for value in parse_qs(urlsplit(href).query).get('xt', [])
                               if value.lower().startswith('urn:btih:')), '')
                self.row['torrent_hash'] = sites._hash(digest)
            if 'uk-link' in attrs.get('class', '').split():
                self.row['name'] = attrs.get('title', '').strip()

    def handle_data(self, data):
        if self.row is not None:
            self.text.append(data)

    def handle_endtag(self, tag):
        import independent_sites as sites
        if self.row is None:
            return
        if tag == 'td':
            value = ''.join(self.text).strip()
            if self.cell == 'c-seed':
                try:
                    self.row['seeders'] = int(value.replace(',', ''))
                except ValueError:
                    self.row['seeders'] = 0
            elif self.cell == 'c-size':
                self.row['size'] = sites._size(value)
            self.cell, self.text = '', []
        if tag == 'tr':
            if self.row.get('name') and self.row.get('torrent_hash'):
                self.row.setdefault('size', 0)
                self.row['seeders_known'] = 'seeders' in self.row
                self.row.setdefault('seeders', 0)
                self.row['origin_sites'] = ['UIndex']
                self.rows.append(self.row)
            self.row = None


def unique(rows):
    best = {}
    for row in rows:
        key = row['torrent_hash'].lower()
        if key not in best or row.get('seeders', 0) > best[key].get('seeders', 0):
            best[key] = row
    return list(best.values())


class Featured(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.rows, self.current = [], None

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == 'a' and 'fm-card' in attrs.get('class', '').split():
            href = attrs.get('href', '')
            if href.startswith('/search.php?'):
                title = parse_qs(urlsplit(href).query).get('search', [''])[0]
                self.current = {'name': title, 'path': href}

    def handle_endtag(self, tag):
        if tag == 'a' and self.current:
            self.rows.append(self.current)
            self.current = None


class UIndex:
    name, host = 'uindex', 'https://uindex.org'
    public_lists = True
    paths = ('/', '/top.php', '/top.php?t=1y', '/top.php?t=all')

    def applies(self, request):
        return request.get('media_type') in ('movie', 'episode')

    def plan(self, request):
        category = '7' if request.get('anime') else ('2' if request.get('media_type') == 'episode' else '1')
        if request.get('media_type') in ('movie', 'episode'):
            return [self.host + '/', self.host + '/top.php?c=' + category,
                    self.host + '/top.php?c=' + category + '&t=1y',
                    self.host + '/top.php?c=' + category + '&t=all']
        return [self.host + path for path in self.paths]

    def parse(self, text, request):
        if not isinstance(text, str) or ('searchform' not in text and 'uk-link' not in text):
            raise ValueError('Unexpected UIndex page')
        parser = Rows()
        parser.feed(text)
        return unique(parser.rows)

    def collect(self, get, request):
        rows = []
        for url in self.plan(request):
            rows.extend(self.parse(get(url), request))
        return unique(rows)

    def check_recent(self, get, request):
        rows = self.collect(get, request)
        return rows, lambda row: rows, 'Public homepage, weekly, yearly and all-time lists; local matching'

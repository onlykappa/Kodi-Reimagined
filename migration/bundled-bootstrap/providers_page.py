"""RunScript(service.kodi.ios.bootstrap,providers_page[,<scraper key>]): Settings > Providers (IOSProviders.xml, IOSProvider.xml in settings_page.py). With no key: our own scrapers as rows (tile, name,
what they covered or found, status), the totals and Check all; with a key: that scraper (on/off, check it, the numbers of its last check). Every number comes from
own_providers: the scraper list is own_sources.EXTRACTORS, the results are the stored results of checks the owner started, and the switch is the one the Sports
search reads. A check runs only when asked. Built on IOSSkinList.xml (title / switch / button rows), the same page Skin Settings uses.
Mockup: docs/design/providers-mockups.html (the page here is the plain list version of it: no capsules yet, see docs/PROGRESS.md)."""
import os
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'resources', 'lib'))
import own_providers as op
import stream_providers as sp
from reimagined_words import day_month, t

BACK = (9, 10, 92, 110)
LIST = 9310
PAUSE = 1.5          # seconds between two sites in Check all
LABELS = {'working': 'Working', 'listing': 'Listing works', 'broken': 'No stream', 'blocked': 'Blocked', 'failed': 'Needs a look',
          'unchecked': 'Not checked', 'off': 'Off', 'checking': 'Checking', 'waiting': 'Waiting'}


def ago(then, now):
    """'Today, 4:12 PM' style words for the last check; the clock is the phone's."""
    if not then:
        return t('Never')
    when = time.localtime(then)
    clock = time.strftime('%I:%M %p', when).lstrip('0')
    if time.strftime('%Y%m%d', when) == time.strftime('%Y%m%d', time.localtime(now)):
        return t('Today, ') + clock
    day = day_month(when)
    return (time.strftime('%b %d', when).replace(' 0', ' ') if day.endswith(time.strftime(' %b', when)) else day) + ', ' + clock      # English keeps 'Mar 4'


def line_of(row, now):
    """The second line of a row: what the last check really found, or nothing to claim."""
    record, state = row['record'], row['check']
    if state == 'unchecked':
        return t('Not checked yet')
    base = {'working': t('%d of %d gave a stream') % (record.get('playable', 0), record.get('tried', 0)),
            'listing': t('%d listed, none on now') % record.get('listed', 0),
            'broken': t('%d on now, no stream') % record.get('on', 0)}.get(state, '')
    return base or ago(record.get('at'), now)       # the time is in the totals line and on the provider's own page: a long line here is cut off by the status


def summary(listed, now):
    tot = op.totals(listed)
    stamps = [r['record'].get('at') for r in listed if r['record'].get('at')]
    parts = [t('%d working') % tot['working'], t('%d need a look') % tot['attention'], t('%d not checked') % tot['unchecked']]
    if tot['listing']:
        parts.insert(1, t('%d listed only') % tot['listing'])
    if tot['off']:
        parts.append(t('%d off') % tot['off'])
    last = (t('Last check: %s.') % ago(max(stamps), now)) if stamps else t('Nothing has been checked yet.')
    return t('%d provider: %s. %s Checks run only when you tap Check.' if tot['all'] == 1 else '%d providers: %s. %s Checks run only when you tap Check.') % (tot['all'], ', '.join(parts), last)


TINTS = ('FF2F6FDE', 'FF8E55E0', 'FFC73B3B', 'FF1F8F5A', 'FFC27A1C', 'FF2A93A8', 'FF6E6E73', 'FFB0486B')
TONE = {'working': 'ok', 'listing': 'dim', 'broken': 'warn', 'blocked': 'warn', 'failed': 'warn', 'unchecked': 'dim', 'off': 'dim'}
SLOTS = 28
FACTS = 5


def initials(name):
    """Two letters for the tile: the capitals of the name (StreamsCenter -> SC), else its first two letters."""
    caps = ''.join(c for c in name if c.isupper())
    return (caps[:2] if len(caps) >= 2 else name[:2]).upper()


def tint_of(key):
    return TINTS[sum(ord(c) for c in key) % len(TINTS)]


def covers_of(record):
    """What the site was seen to list at the last check (the leagues its games named); '' before any check."""
    out = ''
    for league in record.get('leagues') or []:      # short names first come, as many as fit one line (a long one would be cut off)
        if len(league) <= 12 and not any(c.isdigit() or c == ':' for c in league) and len(out) + len(league) + 2 <= 24:
            out += (', ' if out else '') + league
    return out


def positions(count):
    return ['only'] if count == 1 else ['first'] + ['mid'] * (count - 2) + ['last']


def stream_line(row, now):
    rec = row['record']
    if row['state'] == 'off':
        return t('Not used for streaming')
    if row['check'] == 'unchecked':
        return t(sp.COVERS.get(row['key'], 'Not checked yet'))
    if row['check'] == 'working':
        return t('%d sources found') % rec.get('found', 0)
    return t({'blocked': 'Refused this phone', 'broken': 'No source for the test title'}.get(row['check'], 'Needs a look'))


def slots_of(rows, tab):
    """[(heading, None) | (None, row)] in page order: streaming rows come under their group heading, sports rows are one list."""
    if tab != 'streaming':
        return [(None, r) for r in rows]
    out, seen = [], None
    for r in rows:
        if r['group'] != seen:
            seen = r['group']
            out.append((seen.upper(), None))
        out.append((None, r))
    return out


def list_properties(rows, now, state, tab='sports'):
    """Window properties for IOSProviders.xml: only what is known."""
    streaming = tab == 'streaming'
    tot = (sp if streaming else op).totals(rows)
    stamps = [r['record'].get('at') for r in rows if r['record'].get('at')]
    foot = (t('Last full check: %s. ') % ago(max(stamps), now).lower() if stamps else t('Nothing has been checked yet. ')) + t('Providers are checked only when you tap Check. Nothing runs on its own.')
    if tot['off']:
        foot = t('%d turned off. ') % tot['off'] + foot
    props = {'tab': tab, 'list.title': t('FOR MOVIES AND TV') if streaming else t('BUILT IN'),
             'lead': t('Where Kodi looks for streams and downloads.') if streaming else t('Where Kodi looks for live sports.'), 'n.total': str(tot['all']), 'n.working': str(tot['working']), 'n.attention': str(tot['attention']),
             'n.unchecked': str(tot['unchecked'] + tot['listing']), 'foot': foot, 'count': str(len(rows)),
             'running': '1' if state['running'] else '', 'run.title': '', 'run.note': '', 'run.bar': ''}
    doing = state['doing']
    if state['running']:
        props['run.title'] = t('Checking %d of %d') % (doing.get('n', 1), doing.get('of', 1)) if doing else t('Checking')
        props['run.note'] = t('One at a time, with a short pause between sites, so none of them is hammered. You can leave this page; the check carries on.')
        props['run.bar'] = str(max(1, min(10, int(round(10.0 * doing.get('n', 1) / max(1, doing.get('of', 1)))))))
    slots = slots_of(rows, tab)
    shapes, run = {}, []
    for i, (head, r) in enumerate(slots + [(1, None)]):         # a heading (or the end) closes the run of rows before it
        if r is not None:
            run.append(i)
            continue
        for j, pos in zip(run, positions(len(run)) if run else []):
            shapes[j] = pos
        run = []
    for n in range(1, SLOTS + 1):
        head, r = slots[n - 1] if n <= len(slots) else (None, None)
        k = 'prov.%d.' % n
        props[k + 'head'] = t(head.title()).upper() if head and t(head.title()) != head.title() else head or ''
        if r is None:
            for name in ('name', 'sub', 'initial', 'tint', 'status', 'tone', 'pos'):
                props[k + name] = ''
            continue
        checking = doing.get('key') == r['key']
        if streaming:
            sub = stream_line(r, now)
        else:
            covers = covers_of(r['record']) if r['state'] in ('working', 'listing') else ''
            sub = t('Kodi does not ask it') if r['state'] == 'off' else (covers or line_of(r, now))
        props.update({k + 'name': r['name'], k + 'initial': initials(r['name']), k + 'tint': tint_of(r['key']), k + 'pos': shapes[n - 1], k + 'sub': sub,
                      k + 'status': t('Checking') if checking else t(LABELS.get(r['state'], 'Needs a look')), k + 'tone': 'dim' if checking else TONE.get(r['state'], 'warn')})
    return props


def stream_detail_properties(row, now, state, key):
    """The same page for a movie and TV provider: the switch decides whether streaming asks it; downloads get their own switch when Elementum is replaced."""
    rec = row['record']
    props = {'name': row['name'], 'initial': initials(row['name']), 'tint': tint_of(row['key']), 'head.status': t(LABELS.get(row['state'], 'Needs a look')),
             'head.tone': TONE.get(row['state'], 'warn'), 'covers': t(sp.COVERS.get(row['key'], 'Movies and TV')), 'on': '' if row['off'] else '1',
             'switch.label': t('Use for streaming'), 'busy': '1' if state['running'] in (key, 'all') else '',
             'when': ago(rec['at'], now).upper() if rec.get('at') else '', 'note': rec.get('reason', '') if row['check'] != 'working' else ''}
    facts = []
    if rec.get('at'):
        facts.append((t('Tested with'), t({'movie': 'A film', 'episode': 'A TV episode', 'anime': 'An anime episode'}.get(rec.get('sample'), 'A title'))))
        facts.append((t('Sources found'), str(rec.get('found', 0))))
        if rec.get('first'):
            facts.append((t('First source in'), '%.1f s' % rec['first']))
    props['facts'] = str(len(facts)) if facts else ''
    for n in range(1, FACTS + 1):
        label, value = facts[n - 1] if n <= len(facts) else ('', '')
        props['fact.%d.label' % n], props['fact.%d.value' % n] = label, value
    if not rec.get('at'):
        props['note'] = t('Not checked yet. A check asks the provider for one well-known title, like a browser would, and stops. It never runs by itself.')
    return props


def detail_properties(row, now, state, key):
    rec = row['record']
    props = {'name': row['name'], 'initial': initials(row['name']), 'tint': tint_of(row['key']), 'head.status': t(LABELS.get(row['state'], 'Needs a look')),
             'head.tone': TONE.get(row['state'], 'warn'), 'covers': covers_of(rec), 'on': '' if row['off'] else '1', 'switch.label': t('Use this provider'), 'busy': '1' if state['running'] in (key, 'all') else '',
             'when': ago(rec['at'], now).upper() if rec.get('at') else '', 'note': rec.get('reason', '') if row['state'] != 'working' else ''}
    facts = []
    if rec.get('at'):
        facts.append((t('Games'), t('%d listed%s') % (rec.get('listed', 0), t(', %d on now') % rec.get('on', 0) if rec.get('dated', True) else '')))
        if rec.get('tried'):
            facts.append((t('Playable'), t('%d of %d tried') % (rec.get('playable', 0), rec['tried'])))
        if rec.get('first'):
            facts.append((t('First stream in'), '%.1f s' % rec['first']))
    props['facts'] = str(len(facts)) if facts else ''
    for n in range(1, FACTS + 1):
        label, value = facts[n - 1] if n <= len(facts) else ('', '')
        props['fact.%d.label' % n], props['fact.%d.value' % n] = label, value
    if not rec.get('at'):
        props['note'] = t('Not checked yet. A check opens the site a few times, like a browser would, and stops. It never runs by itself.')
    return props


def make_fetch():
    import own_sources
    return lambda url, headers=None: own_sources.real_fetch(url, headers, own_sources.STEP)


def run_check(extractor, fetch, profile, now=None):
    """Check one scraper and store what came back. Never raises."""
    record = op.check(extractor, fetch, now=now)
    data = op.load(profile)
    off = sp.is_off(data.get(extractor.key, {}), extractor.key)
    record['off'] = off
    data[extractor.key] = record
    op.save(profile, data)
    return record


def run(key=''):
    import xbmc
    import xbmcgui
    import own_sources

    profile = op.profile_dir()
    extractors = [e() for e in own_sources.EXTRACTORS]
    stream = key.startswith('stream:')
    key = key[7:] if stream else key
    state = {'running': '', 'stop': False, 'doing': {}, 'tab': 'streaming' if not key else 'sports'}

    def adapters():
        import independent_sites
        return {a.name: a for a in independent_sites.SIMPLE + (independent_sites.Leet(),)}

    def listed(tab=None):
        return sp.rows(profile) if (tab or state['tab']) == 'streaming' else op.rows(extractors, profile)

    def start(keys, tab):
        """Check these providers one at a time in a background thread; the page refreshes as each finishes."""
        if state['running'] or not keys:
            return
        if tab == 'streaming':
            import torrent_gate
            if not torrent_gate.ask():      # checking a torrent site is a torrent search: the P2P or VPN card, and no check
                return
        state['running'], state['stop'] = 'all' if len(keys) > 1 else keys[0], False

        def work():
            import torrent_gate
            fetch = make_fetch()
            try:
                for n, k in enumerate(keys):
                    if state['stop']:
                        break
                    state['doing'] = {'key': k, 'n': n + 1, 'of': len(keys)}
                    if tab == 'streaming':
                        if not torrent_gate.may_search():      # the VPN went: the earlier results stay as they are
                            break
                        record = sp.check(adapters()[k], independent_fetch())
                        data = sp.load(profile)
                        record['off'] = sp.is_off(data.get(k, {}), k)
                        data[k] = record
                        sp.save(profile, data)
                    else:
                        run_check(next(e for e in extractors if e.key == k), fetch, profile)
                    if len(keys) > 1 and n + 1 < len(keys):
                        time.sleep(PAUSE)
            finally:
                state['running'], state['doing'] = '', {}

        threading.Thread(target=work, daemon=True).start()

    window = 'IOSProvider.xml' if key else 'IOSProviders.xml'
    store = lambda: sp.file_stamp(profile) if state['tab'] == 'streaming' or stream else op.path(profile)

    class Page(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.stopped = False
            self.shown = {}
            self.rows = []
            self.slots = []
            self.fill()
            threading.Thread(target=self.watch, daemon=True).start()

        def watch(self):
            """Redraw while a check runs and once more when it ends, so rows show results as they arrive."""
            seen = None
            while not self.stopped:
                target = store()
                stamp = os.path.getmtime(target) if os.path.exists(target) else 0
                snapshot = (state['running'], tuple(sorted(state['doing'].items())), stamp, state['tab'])
                if snapshot != seen:
                    seen = snapshot
                    try:
                        self.fill()
                    except Exception:
                        pass
                # PC #119 T129 (Windows only): the rows are invisible until fill() has written their properties, so the default control (9611) could not take focus when the page opened,
                # no control held focus, and Up, Down and the wheel (mapped to them) did nothing. Focus goes to the first row as soon as there is one and nothing is focused.
                try:
                    if os.name == 'nt' and not self.stopped and self.getFocusId() == 0:
                        first = 9611 if key else next((9611 + i for i, k in enumerate(self.slots) if k), None)
                        if first and (key or self.shown.get('prov.%d.name' % (first - 9610))):
                            self.setFocusId(first)
                except Exception:
                    pass
                xbmc.sleep(500)

        def fill(self):
            now = time.time()
            if key:
                rows = sp.rows(profile) if stream else op.rows(extractors, profile)
                row = next((r for r in rows if r['key'] == key), None)
                if row is None:
                    self.close()
                    return
                props = (stream_detail_properties if stream else detail_properties)(row, now, state, key)
            else:
                rows = listed()
                props = list_properties(rows, now, state, state['tab'])
                self.slots = [r['key'] if r else None for _, r in slots_of(rows, state['tab'])]
            for name, value in props.items():
                if self.shown.get(name) != value:         # a property is written only when it changed (each write takes Kodi's graphics lock)
                    self.setProperty(name, value)
            self.shown = props
            self.rows = rows

        def onAction(self, action):
            if action.getId() in BACK:
                self.stopped = True
                self.close()

        def onClick(self, control):
            if control == 9001:
                self.stopped = True
                self.close()
            elif not key and control in (9101, 9102):
                state['tab'] = 'streaming' if control == 9101 else 'sports'
                self.fill()
            elif not key and control == 9690:
                start([r['key'] for r in self.rows if not r['off']], state['tab'])
            elif not key and control == 9691:
                state['stop'] = True
            elif not key and 9611 <= control <= 9610 + len(self.slots) and self.slots[control - 9611]:
                prefix = 'stream:' if state['tab'] == 'streaming' else ''
                xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,providers_page,%s%s)' % (prefix, self.slots[control - 9611]))
            elif key and control == 9611:
                row = next(x for x in (sp.rows(profile) if stream else op.rows(extractors, profile)) if x['key'] == key)
                (sp if stream else op).set_off(profile, key, not row['off'])
                self.fill()
            elif key and control == 9612:
                start([key], 'streaming' if stream else 'sports')

    page = Page(window, HERE, 'Default', '1080i')
    page.doModal()
    del page


def independent_fetch():
    import independent_search
    return independent_search.default_fetch


if __name__ == '__main__':
    run(sys.argv[1] if len(sys.argv) > 1 else '')

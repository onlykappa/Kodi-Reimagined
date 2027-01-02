"""Windows: the pick card (IOSWinPick.xml, drawn by migration/windows/ui/pickcard.py) for the download path.

season(...)   board download-1: which season? -> the row index, or -1 (Close / Back)
episodes(...) board download-3: tick episodes -> the list of ticked row indexes, or None (Close / Back)
versions(...) board download-5: which quality covers the season -> the row index, or -1
Each returns None-like (-1 / None) when cancelled and raises when the card cannot open, so a caller can log it and take the best choice (never Kodi's plain list).
Plain Python 3.8. xbmcgui is imported when a card opens.
"""
from reimagined_words import t
WINDOW = 'IOSWinPick.xml'
HEADER, PRIMARY, CLOSE_BESIDE, CLOSE_ALONE, LIST_WITH, LIST_WITHOUT = 9801, 9802, 9803, 9804, 9810, 9811
BACK_KEYS = (9, 10, 92, 110, 216, 247, 257, 275, 61467, 61448)


def season_rows(seasons, have=None):
    """[(season number, episodes aired, episodes owned or None, aired?)] -> rows for the card (board 1): 'All downloaded', 'Have 3 of 10', '10 episodes', 'Not aired yet'."""
    rows = []
    for number, total, owned, aired in seasons:
        if not aired:
            rows.append({'label': t('Season %s') % number, 'detail': t('Not aired yet'), 'kind': 'dim', 'ok': False})
        elif owned and total and owned >= total:
            rows.append({'label': t('Season %s') % number, 'detail': t('All downloaded'), 'kind': 'done', 'ok': True})
        elif owned:
            rows.append({'label': t('Season %s') % number, 'detail': t('Have %d of %d') % (owned, total), 'kind': 'warn', 'ok': True})
        else:
            rows.append({'label': t('Season %s') % number, 'detail': '%d episodes' % total if total else '', 'kind': '', 'ok': True})
    return rows


def first_open(rows):
    """The first row that is selectable and not fully owned (the board: 'Starts on the first season you don't fully have')."""
    for i, row in enumerate(rows):
        if row.get('ok', True) and row.get('kind') != 'done':
            return i
    for i, row in enumerate(rows):
        if row.get('ok', True):
            return i
    return 0


def select_all_state(rows, ticked):
    """-> (every not-yet-owned row is ticked, so the header reads 'Select none')."""
    want = [i for i, row in enumerate(rows) if not row.get('owned')]
    return bool(want) and all(i in ticked for i in want)


def primary_text(count):
    return t('Download %d') % count if count else t('Download')


def _show(mode, title, sub, rows, poster='', note='', header='', primary='', start=0, loader=None, loading=None, failed=None):
    """Open the card. With `loader` (a function returning the rows, or raising) the card opens at once saying `loading`, fills itself when the rows arrive, and on a failure says `failed`
    with Try again and Close (boards download-1 and 3, loading and failed screens). Returns the answer; `state['rows']` holds the loaded rows for the caller."""
    loading = loading or t('Loading\u2026')
    failed = failed or t('This could not be loaded. Check your internet and try again.')
    import threading
    import xbmcgui
    import xbmcaddon
    state = {'result': None, 'ticked': set(), 'rows': rows or [], 'done': False}
    multi = mode == 'episodes'

    class Card(xbmcgui.WindowXMLDialog):
        def _props(self, **values):
            for key, value in values.items():
                self.setProperty('Pick.' + key, value or '')

        def onInit(self):
            self._props(poster=poster, title=title, sub=sub, note=note, header='', primary='', count='0', message='')
            self.items = []
            self.list_id = LIST_WITHOUT
            if loader is None:
                self._fill()
            else:
                self._load()

        def _load(self):
            self._props(message=loading, header='', primary='', count='0')
            try:
                self.getControl(LIST_WITH).reset()
                self.getControl(LIST_WITHOUT).reset()
                self.setFocusId(CLOSE_ALONE)
            except Exception:
                pass

            def work():
                try:
                    got = loader()
                    if got is None:
                        raise ValueError('nothing to show')
                    state['rows'] = got
                    problem = False
                except Exception:
                    problem = True
                if state['result'] is not None or state['done']:
                    return
                if problem:
                    self._props(message=failed, primary=t('Try again'), count='1', header='')
                    try:
                        self.setFocusId(PRIMARY)
                    except Exception:
                        pass
                else:
                    self._props(message='')
                    self._fill()
            threading.Thread(target=work, daemon=True).start()

        def _fill(self):
            data = state['rows']
            self._props(header=header, primary=primary, count='0')
            self.items = []
            for row in data:
                item = xbmcgui.ListItem(label=row.get('label', ''), label2=row.get('detail', ''))
                item.setProperty('lead', row.get('lead', ''))
                item.setProperty('kind', row.get('kind', ''))
                item.setProperty('ticks', '1' if multi else '0')
                item.setProperty('tick', '0')
                self.items.append(item)
            self.list_id = LIST_WITH if header else LIST_WITHOUT
            control = self.getControl(self.list_id)
            control.addItems(self.items)
            at = start(data) if callable(start) else start
            try:
                control.selectItem(min(max(at, 0), max(len(data) - 1, 0)))
                self.setFocusId(self.list_id if data else (PRIMARY if primary else CLOSE_ALONE))
            except Exception:
                pass

        def _refresh(self):
            ticked = state['ticked']
            for i, item in enumerate(self.items):
                item.setProperty('tick', '1' if i in ticked else '0')
            self.setProperty('Pick.count', str(len(ticked)))
            self.setProperty('Pick.primary', primary_text(len(ticked)))
            if header:
                self.setProperty('Pick.header', t('Select none') if select_all_state(state['rows'], ticked) else t('Select all'))

        def onClick(self, control):
            data = state['rows']
            if control in (CLOSE_BESIDE, CLOSE_ALONE):
                state['result'] = None
                state['done'] = True
                self.close()
            elif control == PRIMARY and self.getProperty('Pick.message'):
                self._load()                  # Try again
            elif control == PRIMARY:
                state['result'] = sorted(state['ticked'])
                state['done'] = True
                self.close()
            elif control == HEADER:
                if select_all_state(data, state['ticked']):
                    state['ticked'] = set()
                else:
                    state['ticked'] = set(i for i, row in enumerate(data) if not row.get('owned'))
                self._refresh()
            elif control == self.list_id:
                position = self.getControl(self.list_id).getSelectedPosition()
                if position < 0 or position >= len(data) or not data[position].get('ok', True):
                    return
                if multi:
                    state['ticked'] ^= {position}
                    self._refresh()
                else:
                    state['result'] = position
                    state['done'] = True
                    self.close()

        def onAction(self, action):
            if action.getId() in BACK_KEYS:
                state['result'] = None
                state['done'] = True
                self.close()

    home = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
    Card(WINDOW, home, 'Default', '1080i').doModal()
    state['done'] = True
    return state['result'], state['rows']


def season(title, rows, poster=''):
    """Board 1. rows from season_rows(). -> season row index or -1."""
    answer, _ = _show('season', t('Download which season?'), title, rows, poster, start=first_open(rows))
    return -1 if answer is None else answer


def episodes(title, season_number, rows, poster=''):
    """Board 3. rows: {'label': 'The letter', 'lead': '4', 'detail': 'Downloaded' or '', 'kind': 'done' or '', 'owned': bool}. -> ticked row indexes or None."""
    for row in rows:
        row.setdefault('ok', True)
    sub = t('%s \u00b7 Season %s') % (title, season_number) + (t(' \u00b7 %d episodes') % len(rows) if len(rows) > 12 else '')
    return _show('episodes', t('Select episodes'), sub, rows, poster, header=t('Select all'), primary=t('Download'), start=first_open(rows))[0]


def versions(title, season_number, rows, poster='', note=None, foot=''):
    """Board 5. rows: {'label': '1080p', 'lead': 'ALL 10', 'detail': '10 of 10 episodes', 'kind': 'ok'|'warn'|'dim', 'ok': bool}. -> row index or -1."""
    note = t('No full-season pack found. These get each episode separately.') if note is None else note
    start = 0
    for i, row in enumerate(rows):
        if row.get('ok') and row.get('kind') == 'ok':
            start = i
            break
    else:
        start = first_open(rows)
    answer, _ = _show('versions', t('Which quality for the season?'), t('%s \u00b7 Season %s') % (title, season_number), rows, poster, note=note, start=start)
    return -1 if answer is None else answer


def season_loading(title, loader, poster=''):
    """Board 1 with its loading and failed screens. `loader()` -> rows from season_rows(), raising when the seasons cannot be had. -> (row index or -1, the rows)."""
    answer, rows = _show('season', t('Download which season?'), title, None, poster, start=first_open, loader=loader, loading=t('Loading seasons\u2026'),
                         failed=t('The seasons could not be loaded. Check your internet and try again.'))
    return (-1 if answer is None else answer), rows


def episodes_loading(title, season_number, loader, poster=''):
    """Board 3 with its loading and failed screens. `loader()` -> episode rows (see episodes()). -> (ticked indexes or None, the rows)."""
    def fill():
        rows = loader()
        for row in rows:
            row.setdefault('ok', True)
        return rows
    sub = t('%s \u00b7 Season %s') % (title, season_number)
    return _show('episodes', t('Select episodes'), sub, None, poster, header=t('Select all'), primary=t('Download'), start=first_open, loader=fill, loading=t('Loading episodes\u2026'),
                 failed=t('The episodes could not be loaded. Check your internet and try again.'))

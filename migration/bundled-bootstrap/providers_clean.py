"""The Providers window of boards settings-27 and settings-29 (Windows): one card on the left, one clean list on the right. providers_view.py says what each screen
holds; this file draws it, keeps the stack of screens (Back goes one up) and does what a press asks. Nothing is checked unless the owner presses a button.

Controls: 9001 back, 50 the card's menu, 71 its button, 60 the home rows, 72/73 the two link tiles, 61 a long list, 62 three rows with View all (70) and facts,
63 five rows with View all (74)."""
import os
import threading
import time

import providers_board as board
import providers_view as view
import providers_page as pp
import backup_links
import backup_providers as bp
import hosted_providers as hp
import link_check
import own_providers as op
import provider_results
import stream_providers as sp
from reimagined_words import t

WINDOW = 'IOSProvidersPage.xml'
# The window draws its own line icons (providerspages.py), one per name a screen can ask for.
PICTURE = ('shield', 'no', 'spin', 'arrows', 'film', 'ball', 'tv', 'link', 'clock', 'wrench')
FACTS = 4
LISTS = {'home': 60, 'full': 61, 'three': 62, 'five': 63}
PAGE = 7             # rows of the long list on screen at once


def start_key(argument):
    """The window's first screen from the RunScript argument the older pages used."""
    kind, _, ident = argument.partition(':')
    if kind == 'section':
        return {'debrid': 'list:debrid:', 'hosted': 'list:hosted:', 'sports': 'list:sports:', 'live': 'live', 'attention': 'list:all:r'}.get(ident, '')
    if kind in ('stream', 'hosted', 'sports'):
        return 'p:%s:%s' % ('debrid' if kind == 'stream' else kind, ident)
    return ''


def shape_of(screen):
    key = screen['key']
    if not key:
        return 'home'
    if key.startswith(('p:', 'link:')):
        return 'three'
    return 'five' if key == 'history' else 'full'


def covers(section, row):
    if section == 'debrid':
        return pp.covers(row['key'])
    if section == 'hosted':
        return t(row['kind'])
    return pp.covers_of(row['record']) or t('Sports')


def film_url(title):
    parts = title.split(':')
    base = 'plugin://plugin.video.themoviedb.helper/?info=details&tmdb_type=%s&tmdb_id=%s' % ('movie' if parts[0] == 'movie' else 'tv', parts[1])
    return base


def run(argument=''):
    import xbmc
    import xbmcgui
    import check_mark
    import own_sources
    import provider_starter

    profile = op.profile_dir()
    here = os.path.dirname(os.path.abspath(__file__))
    provider_starter.take(profile, os.path.join(here, provider_starter.FILE))
    folder = board.folder_of(profile)
    extractors = [e() for e in own_sources.EXTRACTORS]
    state = {'running': '', 'stop': False, 'doing': {}, 'offline': False, 'order': (), 'repaired': '', 'note': '', 'links_left': None}
    start, names = board.runner(profile, folder, extractors, state)

    def world():
        ctx, now = board.context(profile), time.time()
        data = board.gather(profile, extractors)
        state['elsewhere'] = not state['running'] and board.busy()
        known = {k: v for (_, k), v in names().items()}
        return {'data': data, 'state': state, 'now': now, 'folder': folder, 'profile': profile, 'names': known,
                'state_of': board.state_of, 'row_line': lambda s, r: board.row_line(s, r, ctx, now), 'covers': covers,
                'what': lambda s, r: board.row_line(s, r, ctx, now), 'repaired': provider_results.has_repair(profile, now),
                'own_repairs': provider_results.fixed_today(profile, now)}

    def off():
        out = set(sp.off_keys(profile))
        if not hp.is_on('archive', folder):
            out.add('archive')
        return out

    def check_links(title='', link='', only=None):
        """One link (its film's sites are asked), or title by title through the ones waiting longest; `only`: the links of the provider whose page this is."""
        import torrent_gate
        if state['running']:
            return
        if board.busy():
            state['note'] = t('A check is still running')
            return
        state.update(running='link' if title else 'links', stop=False, doing={}, note='', began=time.monotonic())

        def stopped():
            return state['stop'] or check_mark.halted(board._home())

        def work():
            try:
                with torrent_gate.pressed():      # Check links / Check this link: the sites are asked whatever debrid, P2P or the VPN say
                    ask_links()
            finally:
                state['running'], state['doing'] = '', {}

        def ask_links():
            if title:
                got = link_check.check_title(folder, title, off=off(), stop=stopped)
                state['note'] = '' if link in got else t('Its sites did not answer. Nothing was changed.')
            else:
                result = link_check.run(folder, off=off(), only=only, stop=stopped, progress=lambda n, of: state.update(doing={'n': n + 1, 'of': of}))
                state['links_left'] = result['left']

        check_mark.hold(board._home(), threading.Thread(target=work, daemon=True))

    class Page(xbmcgui.WindowXMLDialog):
        def onInit(self):
            if getattr(self, 'stack', None) is None:
                self.stack, self.stopped = [start_key(argument)], False
                self.places, self.want = {}, {}
                threading.Thread(target=self.watch, daemon=True).start()
            self.shown, self.lists, self.screen = {}, {}, None
            self.lock = getattr(self, 'lock', None) or threading.RLock()
            self.fill(focus=True)

        # ---- drawing ----------------------------------------------------------------------------------------------------------------------------------------
        def fill(self, focus=False):
            with self.lock:
                screen = view.build(world(), self.stack[-1])
                while screen is None and len(self.stack) > 1:      # what it named is gone
                    self.stack.pop()
                    screen = view.build(world(), self.stack[-1])
                loaded = len(self.lists.get(61, ()))
                if screen.get('pager') is not None and loaded > len(screen['items']):      # a long list read further keeps its length, so the ring keeps its place
                    provider, chosen = screen['pager']
                    screen['items'] = view.link_rows(folder, 0, loaded, provider, chosen)[1]
                self.screen = screen
                shape = shape_of(screen)
                props = {'shape': shape, 'title': screen['title'], 'tone': screen['tone'], 'icon': screen['icon'] if screen['icon'] in PICTURE else 'shield',
                         'head': screen['head'], 'tall': '1' if len(screen['head']) > 24 else '', 'sub': screen['sub'], 'bar': screen['bar'], 'button': screen['button'][1] if screen['button'] else '',
                         'cap': screen['cap'], 'note': screen['note'], 'view': screen['view'][1] if screen['view'] else '',
                         'factcap': screen['factcap'],
                         'facts': '1' if screen['facts'] else '', 'items': '1' if (screen['items'] or screen['rows']) else '', 'menu': '1' if screen['menu'] else ''}
                for n in range(FACTS):
                    label, value = screen['facts'][n] if n < len(screen['facts']) else ('', '')
                    props['fact.%d.label' % (n + 1)], props['fact.%d.value' % (n + 1)] = label, value
                for n, tile in enumerate(screen['tiles'] or ((), ()), 1):
                    props['tile.%d.n' % n], props['tile.%d.label' % n] = tile[2:] if tile else ('', '')
                for name, value in props.items():
                    if self.shown.get(name) != value:      # each write takes Kodi's graphics lock
                        self.setProperty(name, value)
                self.shown.update(props)
                self.put(50, screen['menu'])
                self.put(LISTS[shape], screen['rows'] if shape == 'home' else screen['items'])
                self.position()
                if focus:
                    self.aim()

        def put(self, ident, items):
            """Fill a list, only when it changed, and keep the ring on the same row."""
            signature = [tuple(sorted(i.items())) for i in items]
            held = self.lists.get(ident)
            if held is not None and signature == held[:len(signature)] and (len(held) == len(signature) or len(held) > len(signature) and self.screen.get('pager') is not None):
                return      # unchanged; a long list may already hold later pages
            control = self.getControl(ident)
            asked = self.want.pop(ident, None)      # another screen's row: its top, or where Back left it
            at = control.getSelectedPosition() if asked is None else asked
            control.reset()
            count = max(len(items), self.screen['total']) if self.screen.get('pager') is not None and ident == 61 else len(items)      # a long list's last row is its real end
            control.addItems([self.item(i, place(n, count)) for n, i in enumerate(items)])
            if items and (at > 0 or asked is not None):
                control.selectItem(min(at, len(items) - 1))
            self.lists[ident] = signature

        def item(self, data, at):
            made = xbmcgui.ListItem(label=data['label'], label2=data['sub'])
            made.setProperty('tone', data['tone'])
            made.setProperty('word', data['word'])
            made.setProperty('action', data['action'])
            made.setProperty('at', at)
            made.setProperty('tint', 'bl' if data['word'] == 'arrows' or data['tone'] == 'bl' else 'gy')
            if ident_icon(data['word']):
                made.setProperty('icon', data['word'])
                made.setProperty('word', '')
            return made

        def position(self):
            """'1 TO 7 OF 52' above a long list, and the next page of links when the ring comes near the end of what is loaded."""
            screen = self.screen
            if not screen or shape_of(screen) != 'full':
                return
            control = self.getControl(61)
            loaded, total = control.size(), screen['total']
            at = max(0, control.getSelectedPosition())
            if screen.get('pager') is not None and loaded < total and at > loaded - 3 * PAGE:
                provider, chosen = screen['pager']
                more = view.link_rows(folder, loaded, backup_links.PAGE, provider, chosen)[1]
                if more:
                    control.addItems([self.item(i, place(loaded + n, total)) for n, i in enumerate(more)])
                    self.lists[61] += [tuple(sorted(i.items())) for i in more]
            first = xbmc.getInfoLabel('Container(61).CurrentItem')
            row = xbmc.getInfoLabel('Container(61).Position')
            top = max(1, int(first or 1) - int(row or 0)) if total else 0
            text = t('%d TO %d OF %d') % (top, min(total, top + PAGE - 1), total) + ' \u00b7 ' + t('SCROLL FOR MORE') if total > PAGE else screen.get('cap', '')
            if self.shown.get('cap') != text:
                self.setProperty('cap', text)
                self.shown['cap'] = text

        def aim(self):
            shape = shape_of(self.screen)
            if self.screen['rows'] or self.screen['items']:
                self.setFocusId(LISTS[shape])
            elif self.screen['button']:
                self.setFocusId(71)
            elif self.screen['menu']:
                self.setFocusId(50)
            else:
                self.setFocusId(9001)

        def watch(self):
            seen, looked = None, 0
            while not self.stopped:
                if time.monotonic() - looked > 20:
                    looked = time.monotonic()
                    threading.Thread(target=lambda: state.update(offline=not pp.online()), daemon=True).start()
                snapshot = (state['running'], str(state['doing']), len(state.get('outcomes') or ()), board.stamp(profile), board.busy())
                try:
                    if seen is not None and snapshot != seen:
                        self.fill()
                    elif seen is not None and not self.stopped:
                        with self.lock:
                            self.position()
                    if not self.stopped and self.screen and self.getFocusId() == 0:
                        self.aim()
                    seen = snapshot
                except Exception as error:      # noqa: BLE001
                    xbmc.log('providers: %s' % type(error).__name__, xbmc.LOGWARNING)
                xbmc.sleep(400)

        # ---- presses ----------------------------------------------------------------------------------------------------------------------------------------
        def leave(self):
            self.stopped = True
            self.close()

        def back(self):
            if len(self.stack) > 1:
                self.stack.pop()
                self.lists = {}
                self.want = self.places.pop(self.stack[-1], {})
                self.fill(focus=True)
            else:
                self.leave()

        def go(self, key, same=False):
            if same:
                self.stack[-1] = key
            else:
                self.places[self.stack[-1]] = {i: max(0, self.getControl(i).getSelectedPosition()) for i in (61, 62, 63)}
                self.stack.append(key)
            self.want = {61: 0, 62: 0, 63: 0}
            self.lists = {}
            state['note'] = ''
            self.fill(focus=not same)

        def onAction(self, action):
            if action.getId() in pp.BACK:
                self.back()

        def onClick(self, control):
            with self.lock:      # the watching thread must not refill a list while the press reads which row it was
                self.pressed(control)

        def pressed(self, control):
            screen = self.screen
            if screen is None:
                return
            if control == 9001:
                return self.back()
            if control == 71 and screen['button']:
                return self.act(screen['button'][0])
            if control in (70, 74) and screen['view']:
                return self.act(screen['view'][0])
            if control in (72, 73) and screen['tiles']:
                return self.act(screen['tiles'][control - 72][0])
            if control in (50,) + tuple(LISTS.values()):
                chosen = self.getControl(control).getSelectedItem()
                if chosen is not None and chosen.getProperty('action'):
                    self.act(chosen.getProperty('action'))

        def act(self, action):
            kind, _, rest = action.partition(':')
            here_key = self.stack[-1]
            what, _, more = here_key.partition(':')
            if kind == 'go':
                return self.go(rest)
            if kind == 'here':
                return self.go(rest, same=True)
            if kind == 'stop':
                state['stop'] = not board.pressed_twice(state) or state['stop']
                return
            if kind == 'halt':
                board.halt()
                return
            if kind == 'done':
                return self.back()
            if kind in ('check', 'recheck'):
                if state['offline']:
                    return
                if what == 'list':
                    section, _, chosen = more.partition(':')
                    found = view.providers(world(), section)
                    items = [(s, row['key']) for s, row, tone in found if not row['off'] and (not chosen or tone == chosen)]
                else:
                    items = board.checkable(board.gather(profile, extractors), board.context(profile))
                start(items, repair=kind == 'recheck')
                if kind == 'recheck' and state['running']:
                    return self.go('repair')
            elif kind in ('checkone', 'repair', 'switch'):
                section, _, key = more.partition(':')
                if kind == 'switch':
                    self.toggle(section, key)
                elif not state['offline']:
                    start([(section, key)], repair=kind == 'repair')
            elif kind == 'live':
                board.set_live(folder, rest, next(r for r in board.live_rows(folder) if r['key'] == rest)['off'])
            elif kind == 'checklinks':
                check_links(only=screen_provider(here_key))
            elif kind == 'checklink':
                check_links(*more.partition('|')[::2])
            elif kind == 'remove':
                if xbmcgui.Dialog().yesno(t('Remove from history'), t('Remove this link from this device?')):
                    backup_links.remove(folder, more.partition('|')[2])
                    return self.back()
            elif kind == 'film':
                url = film_url(more.partition('|')[0])
                self.leave()
                xbmc.executebuiltin('ActivateWindow(Videos,%s,return)' % url)
                return
            self.fill()

        def toggle(self, section, key):
            data = board.gather(profile, extractors)
            row = next(r for r in data[section] if r['key'] == key)
            if row.get('backup'):
                bp.set_off(profile, key, not row['off'])
            elif section == 'debrid':
                sp.set_off(profile, key, not row['off'])
            elif section == 'hosted':
                hp.set_off(folder, key, not row['off'])
            else:
                op.set_off(profile, key, not row['off'])

    page = Page(WINDOW, here, 'Default', '1080i')
    page.doModal()
    page.stopped = True
    del page


def screen_provider(key):
    """The provider a list of links belongs to; None for all of them."""
    parts = key.split(':')
    return parts[2] if parts[0] == 'links' else None


def place(n, count):
    """Where a row sits, so the first and last can follow the card's round corners."""
    if count == 1:
        return 'only'
    return 'first' if not n else 'last' if n == count - 1 else 'mid'


def ident_icon(word):
    """The home rows name their picture in the word column."""
    return word in PICTURE

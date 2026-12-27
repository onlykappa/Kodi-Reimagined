"""RunScript(service.kodi.ios.bootstrap,live_edit): the channel chooser behind Live › Edit (live_edit_page.py draws it; owner-approved mockup 2026-12-08).
Searches every channel of the playlist, switches the main-channel packs (ABC, CNN, Fox, Discovery ...) and whole categories, ticks single channels, hides the ones that do not work.
Every change is saved at once (live_view.set_chosen) and the Live page shows it the next time it opens."""
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'resources', 'lib'))
import live_edit_page as ep  # noqa: E402
import live_tv as lt  # noqa: E402
import live_view as lv
import notifications_skin  # noqa: E402
from reimagined_words import t, thousands

BACK_KEYS = (9, 10, 92, 110)
SHOWN_AT_ONCE = 400      # the "All channels" list: a long list is built in one go, so keep it to what a person scrolls; search narrows it


def model(profile, request=lt.default_request, now=None):
    """The catalog plus what the page needs to answer a tap: {'name', 'channels', 'total', 'on' (set of keys), 'settings'}."""
    cat = lv.catalog(profile, request, now)
    cat['on'] = {c['key'] for c in cat['channels'] if c['on']}
    return cat


def pack_rows(cat):
    """[(title, sub, meta, state)] for the six quick picks: state 'on' when any of its channels shows."""
    rows = []
    for pid, name, sub, _aliases in ((p[0], t(p[1]), t(p[2]), p[3]) for p in lv.PACKS):
        members = [c for c in cat['channels'] if c['pack'] == pid]
        on = sum(1 for c in members if c['key'] in cat['on'])
        found = t('%d found') % len(members) if members else t('Not in your playlist')
        rows.append((name, sub, '%s · %s' % (found, t('Choose individually')) if members else found, 'on' if on else ''))
    return rows


def cat_rows(cat):
    rows = []
    for key, name in ((k, t(n)) for k, n in lv.CATS):
        members = [c for c in cat['channels'] if c['cat'] == key]
        on = sum(1 for c in members if c['key'] in cat['on'])
        sub = t('%s channels · %s') % (thousands(len(members)), t('%s shown') % thousands(on) if on else t('none shown'))
        rows.append((name, sub, 'on' if on else ''))
    return rows


def toggle_group(cat, members):
    """Switch a whole group: off when anything in it shows, else on. Returns the keys now showing."""
    keys = {c['key'] for c in members}
    if keys & cat['on']:
        cat['on'] -= keys
    else:
        cat['on'] |= keys
    return cat['on']


def list_for(cat, query='', pack=''):
    """The channel list: search results, one pack, or A–Z. Each item is a card-like dict."""
    if query:
        chans = lv.search(cat['channels'], query)
    elif pack:
        chans = [c for c in cat['channels'] if c['pack'] == pack]
    else:
        chans = sorted(cat['channels'], key=lambda c: c['display'].lower())[:SHOWN_AT_ONCE]
    return chans


def run(args):
    import xbmc
    import xbmcgui
    import xbmcvfs
    profile = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')

    class Page(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.etab, self.query, self.pack = (2 if args[:1] == ['channels'] else 0), '', ''     # the search icon on the Windows Live page opens All channels
            self.cat = model(profile)
            self.paint()

        def props(self, values):
            for key, value in values.items():
                if self.getProperty(key) != value:
                    self.setProperty(key, value)

        def save(self):
            lv.set_chosen(profile, self.cat['on'])

        def paint(self):
            cat = self.cat
            shown = len(cat['on'])
            props = {'sub': t('%s of %s shown on the Live page') % (thousands(shown), thousands(len(cat['channels']))), 'etab': str(self.etab), 'search.has': '1' if self.query else '',
                     'drill': self.pack, 'search.text': self.query or t('Search %s channels') % thousands(len(cat['channels'])), 'dead.on': 'on' if cat['settings'].get('hide_dead', True) else '', 'frames.on': 'on' if cat['settings'].get('frames') else ''}
            for i, (title, sub, meta, state) in enumerate(pack_rows(cat)):
                props.update({'pack.%d.title' % i: title, 'pack.%d.sub' % i: sub, 'pack.%d.meta' % i: meta, 'pack.%d.on' % i: state})
            for i, (title, sub, state) in enumerate(cat_rows(cat)):
                props.update({'cat.%d.title' % i: title, 'cat.%d.sub' % i: sub, 'cat.%d.on' % i: state})
            chans = list_for(cat, self.query, self.pack) if (self.query or self.pack or self.etab == 2) else []
            if self.query or self.pack:
                on = all(c['key'] in cat['on'] for c in chans) and bool(chans)
                head = t('Search') if self.query else t(lv.PACK_NAME.get(self.pack, ''))
                props.update({'sum.text': t('%d result' if len(chans) == 1 else '%d results') % len(chans) if self.query else '%s · %s' % (head, t('%d found') % len(chans)),
                              'sum.button': t('Hide all') if on else t('Show all')})
            props['none.title'] = t('No channels match “%s”') % self.query if self.query and not chans else ''
            props['none.text'] = t('Check the spelling, or try a shorter word.') if self.query and not chans else ''
            self.props(props)
            self.fill(chans)
            self.shown = chans

        def fill(self, chans):
            ctl = self.getControl(ep.CHANS)
            ctl.reset()
            out = []
            for c in chans:
                item = xbmcgui.ListItem(c['display'], ' · '.join(x for x in (t(lv.CAT_NAME[c['cat']]), c.get('quality') or '', t('%d sources') % c['ver'] if c['ver'] > 1 else '') if x))
                item.setArt({'thumb': c.get('logo', '')})
                item.setProperty('initials', lt.initials(c['display']))
                item.setProperty('on', 'true' if c['key'] in self.cat['on'] else '')
                item.setProperty('dead', 'true' if c.get('dead') else '')
                item.setProperty('key', c['key'])
                item.setProperty('one', 'true' if notifications_skin.lines_in(c['display'], 40, 480, 4, True) <= 1 else '')
                out.append(item)
            ctl.addItems(out)

        def ask(self):
            text = xbmcgui.Dialog().input(t('Search channels'), defaultt=self.query, type=xbmcgui.INPUT_ALPHANUM)
            if text is not None:
                self.query = text.strip()
                self.pack = ''
                self.paint()

        def leave(self):
            self.close()
            xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,live)')

        def onAction(self, action):
            if action.getId() in BACK_KEYS:
                self.back()

        def back(self):
            if self.query or self.pack:
                self.query, self.pack = '', ''
                self.paint()
            else:
                self.leave()

        def onClick(self, control):
            cat = self.cat
            if control == ep.BACK:
                self.back()
            elif control == ep.RESET:
                lv.reset_choice(profile)
                self.cat = model(profile)
                self.paint()
            elif control == ep.SEARCH:
                self.ask()
            elif control == ep.CLEAR:
                self.query = ''
                self.paint()
            elif ep.TAB0 <= control < ep.TAB0 + 3:
                self.etab, self.query, self.pack = control - ep.TAB0, '', ''
                self.paint()
            elif ep.PACKSW0 <= control < ep.PACKSW0 + ep.PACKS:
                pid = lv.PACKS[control - ep.PACKSW0][0]
                members = [c for c in cat['channels'] if c['pack'] == pid]
                if not members:
                    # Owner (2026-12-09, "the buttons that are grey don't turn on"): nothing in the lists matches, so the switch had nothing to switch and said nothing.
                    xbmcgui.Dialog().notification(t(lv.PACK_NAME.get(pid, 'Channels')), t('None of these are in your channel lists. Add a playlist that has them in Settings › Accounts.'),
                                                  xbmcgui.NOTIFICATION_INFO, 5000, False)
                    return
                toggle_group(cat, members)
                self.save()
                self.paint()
            elif ep.PACK0 <= control < ep.PACK0 + ep.PACKS:
                pid = lv.PACKS[control - ep.PACK0][0]
                if any(c['pack'] == pid for c in cat['channels']):
                    self.pack = pid
                    self.paint()
            elif ep.CATSW0 <= control < ep.CATSW0 + ep.CATS:
                key = lv.CATS[control - ep.CATSW0][0]
                toggle_group(cat, [c for c in cat['channels'] if c['cat'] == key])
                self.save()
                self.paint()
            elif control == ep.DEAD:
                lv.set_setting(profile, 'hide_dead', not cat['settings'].get('hide_dead', True))
                cat['settings'] = lv.settings(profile)
                self.paint()
            elif control == ep.FRAMES:
                lv.set_setting(profile, 'frames', not cat['settings'].get('frames', False))
                cat['settings'] = lv.settings(profile)
                self.paint()
            elif control == ep.SUMBTN:
                members = getattr(self, 'shown', [])
                keys = {c['key'] for c in members}
                if keys <= cat['on']:
                    cat['on'] -= keys
                else:
                    cat['on'] |= keys
                self.save()
                self.paint()
            elif control == ep.CHANS:
                item = self.getControl(ep.CHANS).getSelectedItem()
                if item is not None:
                    key = item.getProperty('key')
                    if key in cat['on']:
                        cat['on'].discard(key)
                    else:
                        cat['on'].add(key)
                    self.save()
                    item.setProperty('on', 'true' if key in cat['on'] else '')
                    self.props({'sub': t('%s of %s shown on the Live page') % (thousands(len(cat['on'])), thousands(len(cat['channels'])))})

    try:
        page = Page(ep.WINDOW, HERE, 'Default', '1080i')
    except RuntimeError:
        xbmcvfs.listdir(os.path.join(xbmcvfs.translatePath('special://skin/'), 'portrait') + '/')
        page = Page(ep.WINDOW, HERE, 'Default', '1080i')
    page.doModal()
    del page


if __name__ == '__main__':
    run(sys.argv[1:])

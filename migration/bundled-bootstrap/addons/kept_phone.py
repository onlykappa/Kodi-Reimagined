"""Settings > Reimagined settings > Pre-integrated add-ons on a phone (RunScript(...,addons_page,kept); board v1.5/mobile-23 screens 5 and 6; the page is
addons_phone_page.kept_page, the list phone_kept_addons.py). It only shows: no switch, no Update, no Uninstall."""
import os

import addons_phone_page as look
import phone_kept_addons as kept
from reimagined_words import t

BACK_KEYS = (9, 10, 92, 110)


def how_many(number):
    return t('%d add-on' if number == 1 else '%d add-ons') % number


def facts(one):
    """"Carlos Guzman · Version 1.6.8\""""
    return ' · '.join(x for x in (one['author'], t('Version %s') % one['version']) if x)


def changes(folder):
    """What the add-on says about its versions: its changelog file, or the news in its addon.xml."""
    try:
        with open(os.path.join(folder, 'changelog.txt'), encoding='utf-8', errors='replace') as source:
            text = source.read().strip()
        if text:
            return text
    except OSError:
        pass
    import xml.etree.ElementTree as ET
    try:
        return next((n.text.strip() for n in ET.parse(os.path.join(folder, 'addon.xml')).getroot().iter('news') if (n.text or '').strip()), '')
    except (OSError, ET.ParseError):
        return ''


def has_settings(folder):
    return os.path.isfile(os.path.join(folder, 'resources', 'settings.xml'))


def show():
    import xbmc
    import xbmcaddon
    import xbmcgui
    found = kept.here(xbmc)

    def folder(ident):
        try:
            return xbmcaddon.Addon(ident).getAddonInfo('path')
        except RuntimeError:
            return ''

    class Page(xbmcgui.WindowXMLDialog):
        one, started, place = None, False, 0

        def onInit(self):
            if self.started:
                return
            self.started = True
            rows = self.getControl(look.KEPT)
            rows.reset()
            for entry in found:
                item = xbmcgui.ListItem(entry['name'], t('Version %s') % entry['version'])
                item.setArt({'icon': entry['icon']})
                rows.addItem(item)
            self.setProperty('kp.count', str(len(found)))
            self.listing()

        def listing(self):
            self.one = None
            self.setProperty('kp.page', 'list')
            xbmc.sleep(50)      # Kodi refuses a list that is not drawn yet
            self.setFocusId(look.KEPT if found else look.BACK)
            if found:
                self.getControl(look.KEPT).selectItem(self.place)

        def detail(self, place):
            self.place, self.one = place, found[place]
            for key, value in (('name', self.one['name']), ('icon', self.one['icon']), ('facts', facts(self.one)), ('needs', how_many(len(self.one['needs']))),
                               ('sets', '1' if has_settings(folder(self.one['id'])) else '')):
                self.setProperty('kp.' + key, value)
            self.setProperty('kp.page', 'one')
            xbmc.sleep(50)
            self.setFocusId(look.OPEN)

        def back(self):
            if self.one:
                self.listing()
            else:
                self.close()

        def onClick(self, ident):
            if ident == look.BACK:
                self.back()
            elif ident == look.KEPT and found:
                self.detail(max(0, self.getControl(look.KEPT).getSelectedPosition()))
            elif not self.one:
                return
            elif ident == look.OPEN:
                self.close()
                xbmc.executebuiltin('RunAddon(%s)' % self.one['id'])
            elif ident == look.CONFIGURE:
                xbmc.executebuiltin('Addon.OpenSettings(%s)' % self.one['id'])
            elif ident == look.KEPT_NEEDS:
                names = [kept.details(xbmc, i).get('name') or i for i in self.one['needs']]
                xbmcgui.Dialog().textviewer('%s · %s' % (self.one['name'], t('Dependencies')), '\n'.join(names))
            elif ident == look.KEPT_NEWS:
                xbmcgui.Dialog().textviewer('%s · %s' % (self.one['name'], t('Changelog')), changes(folder(self.one['id'])) or t('This add-on has no changelog.'))

        def onAction(self, action):
            if action.getId() in BACK_KEYS:
                self.back()

    page = Page(look.KEPT_PAGE, xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'Default', '1080i')
    page.doModal()
    del page

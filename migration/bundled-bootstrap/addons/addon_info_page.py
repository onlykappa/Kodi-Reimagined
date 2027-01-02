"""portrait/DialogAddonInfo.xml: one add-on on a phone (board v1.5/mobile-22 screen 3, approved by Sir; Kodi's own dialog underneath).

Kodi drives the dialog through fixed control ids and writes their labels and enabled state, so each one stays as a
1x1 invisible button (Fuse does the same). The drawn rows only read their state and press them with SendClick:

    6  Install / Uninstall   (its label is "Uninstall" while the add-on is installed)
    7  Enable / Disable      (its label is "Disable" while the add-on is enabled)
    8  Update                9  Settings        10 Dependencies     12 Open / Run / Use     13 Auto-update   14 Versions

Page: a card with the add-on, Open (or Install), Configure and Update side by side, one card with the switches, Dependencies and Changelog, and Uninstall. Under it stays what the page had
before and the board does not show: versions, the description and the facts. An add-on that comes with the app has no switch, no Update and no Uninstall (board mobile-23 screen 6).
"""
import addons_phone_page as look
import phone_kept_addons
from reimagined_words import t
RADIUS_CARD = 43          # the boards' cards
ROW = 140
GAP = 14
PAD = 43

UNINSTALL = 'String.IsEqual(Control.GetLabel(6),$LOCALIZE[24037])'
INSTALLED = UNINSTALL
ENABLED = 'String.IsEqual(Control.GetLabel(7),$LOCALIZE[24021])'
UPDATE = 'Control.IsVisible(8)'   # Kodi shows button 8 only when the add-on has an update (and hides 14, Versions, then)
HAS_DATE = '!String.IsEmpty(ListItem.AddonLastUpdated) | !String.IsEmpty(ListItem.AddonInstallDate)'
VERSION = '$INFO[ListItem.AddonVersion]'
# install_progress.py copies Kodi's hidden install box into these Home properties while an add-on installs.
HOME = 'Window(Home).Property(%s)'
INSTALLING = '!String.IsEmpty(%s) + String.IsEqual(%s,ListItem.Label)' % (HOME % 'Addon.Install.Name', HOME % 'Addon.Install.Name')
NOT_INSTALLING = '![%s]' % INSTALLING
STAGES = ('Downloading', 'Checking the download', 'Adding what it needs', 'Installing')


def spacer(h, visible=''):
    return '<control type="image"><height>%d</height>%s<texture /></control>' % (h, '<visible>%s</visible>' % visible if visible else '')


def carrier(id):
    """The real control Kodi writes its label and state into: 1x1, drawn as nothing."""
    return ('<control type="button" id="%d"><left>0</left><top>0</top><width>1</width><height>1</height><label></label>'
            '<texturefocus /><texturenofocus /></control>') % id


KEPT = '[%s]' % ' | '.join('String.IsEqual(ListItem.Property(Addon.ID),%s)' % i for i in phone_kept_addons.LOCKED)
NEEDS = '$INFO[Window(Home).Property(KodiIOS.Addons.Needs)]'


def joined(p, rows):
    """One card of rows that may each be missing: every row carries its own piece of the card, rounded when nothing shows above or under it.
    rows: [(condition, xml of the row)]"""
    w, out = p.WIDTH - 2 * p.SIDE, ''
    for n, (shown, xml) in enumerate(rows):
        none = lambda others: '[%s]' % ' + '.join('![%s]' % c for c, _ in others) if others else 'true'
        ends = none(rows[:n]), none(rows[n + 1:])
        out += ('<control type="group"><width>%d</width><height>%d</height>%s<control type="group"><left>%d</left>' % (p.WIDTH, look.ROW, look.see(shown), p.SIDE) +
                look.rounded_back(p, w, look.ROW, p.SURFACE, ends) + (p.image(look.PAD, 0, w - look.PAD, 2, p.MEDIA + 'white.png', p.SEP, look.see('!' + ends[0])) if n else '') +
                xml + '</control></control>')
    return out


def entry(p, ident, name, click, value='', switch=''):
    """A row without a tile: the name, then a switch, or a value and a chevron."""
    w, h, pad = p.WIDTH - 2 * p.SIDE, look.ROW, look.PAD
    xml = ('<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>%s<onclick>%s</onclick></control>' %
           (ident, w, h, p.settings_page.highlight(p, w, h), click)) + p.label(pad, 0, w - 2 * pad - 400, h, '[B]%s[/B]' % name, 'p_sub', p.WHITE)
    if switch:
        return xml + ''.join(p.image(w - pad - 130, (h - 58) // 2, 130, 58, p.MEDIA + picture, p.WHITE, look.see(shown)) for picture, shown in (('toggle_on.png', switch), ('toggle_off.png', '![%s]' % switch)))
    return xml + p.label(w - pad - 54 - 380, 0, 380, h, value, 'p_foot', p.GREY, 'right') + p.icon(w - pad - 34, (h - 34) // 2, 34, 'chevron-right.png', p.DIM)


def info_card(p, rows, visible=''):
    """About: label left, value right, in one rounded card (rows = [(label, info)])."""
    w = p.WIDTH - 2 * p.SIDE
    h = ROW * len(rows)
    inner = ''
    for i, (name, info) in enumerate(rows):
        y = i * ROW
        if i:
            inner += p.image(PAD, y, w - PAD, 2, p.MEDIA + 'white.png', p.SEP)
        inner += (p.label(PAD, y, 300, ROW, name, 'p_body', p.WHITE) +
                  p.label(PAD + 300, y, w - 2 * PAD - 300, ROW, info, 'p_body', p.GREY, 'right', '<scroll>false</scroll>'))
    return ('<control type="group"><width>%d</width><height>%d</height>%s' % (p.WIDTH, h + GAP, '<visible>%s</visible>' % visible if visible else '') +
            '<control type="group"><left>%d</left>' % p.SIDE + p.surface(0, 0, w, h, 'card43.png', p.SURFACE, RADIUS_CARD) + inner + '</control></control>')


def text_block(p, heading, info, visible=''):
    """A heading and its full text: grows with the text, so the page (not a box) scrolls."""
    w = p.WIDTH - 2 * p.SIDE
    vis = '<visible>%s</visible>' % visible if visible else ''
    head = ('<control type="group"><width>%d</width><height>80</height>%s' % (p.WIDTH, vis) +
            p.label(p.SIDE + 20, 0, w - 40, 70, heading, 'p_h3', p.GREY) + '</control>')
    body = ('<control type="textbox"><left>%d</left><width>%d</width><height>auto</height><font>p_sub</font>'
            '<textcolor>FFD1D1D6</textcolor><align>left</align><autoscroll>false</autoscroll><label>%s</label>%s</control>') % (
        p.SIDE + 20, w - 40, p.e(info), vis)
    return head + body + spacer(40, visible)


def page_body(p):
    w = p.WIDTH - 2 * p.SIDE
    M = p.MEDIA
    pad, tx = look.PAD, look.PAD + look.TILE + 30
    update = '%s + ![%s]' % (UPDATE, KEPT)
    facts = '$INFO[ListItem.AddonCreator,, · ]$INFO[ListItem.AddonType,, · ]' + VERSION
    states = ((look.YELLOW, 'Update ready', '%s + %s + %s' % (NOT_INSTALLING, INSTALLED, update)), (p.GREY, 'Comes with the app', '%s + %s' % (INSTALLED, KEPT)),
              (p.GREY, 'Not installed', '%s + ![%s]' % (NOT_INSTALLING, INSTALLED)), (p.ACCENT, 'Installing', INSTALLING))
    room = w - tx - 370 - pad
    hero = ('<control type="group"><width>%d</width><height>%d</height><control type="group"><left>%d</left>' % (p.WIDTH, 180 + 30, p.SIDE) + p.surface(0, 0, w, 180, 'card43.png', p.SURFACE, 43) +
            p.surface(pad, 43, look.TILE, look.TILE, 'tile100.png', 'FF0F0F10', 28) + p.image(pad, 43, look.TILE, look.TILE, '$INFO[ListItem.Icon]', p.WHITE, '', '>keep', M + 'tile100.png') +
            p.label(tx, 34, room, 60, '[B]$INFO[ListItem.Label][/B]', 'p_sub', p.WHITE, 'left', '<scroll>true</scroll>') +
            p.label(tx, 94, w - tx - pad, 50, facts, 'p_foot', p.GREY, 'left', '<scroll>true</scroll>') +
            ''.join(p.label(w - pad - 370, 34, 370, 60, text, 'p_foot', color, 'right', '<scroll>false</scroll>' + look.see(shown)) for color, text, shown in states) + '</control></control>')
    # Open, or Install while it is not here; then Configure and Update side by side (one alone takes the whole width).
    tall, half = look.BUTTON, (w - 26) // 2
    opens = '%s + %s + Control.IsEnabled(12)' % (NOT_INSTALLING, INSTALLED)
    installs = '%s + ![%s] + Control.IsEnabled(6)' % (NOT_INSTALLING, INSTALLED)
    sets, updates = '%s + Control.IsEnabled(9)' % NOT_INSTALLING, '%s + %s' % (NOT_INSTALLING, update)
    bar_row = lambda shown, inner: ('<control type="group"><width>%d</width><height>%d</height>%s<control type="group"><left>%d</left>' % (p.WIDTH, tall + 26, look.see(shown), p.SIDE) +
                                    inner + '</control></control>')
    actions = (bar_row(opens, look.button(p, 9112, 0, 0, w, 'Open', 'SendClick(12)', 'white')) + bar_row(installs, look.button(p, 9106, 0, 0, w, 'Install', 'SendClick(6)</onclick><onclick>RunScript(service.kodi.ios.bootstrap,addons_page,installing,$INFO[ListItem.Property(Addon.ID)],$INFO[ListItem.Label])', 'white')) +
               bar_row('[%s] | [%s]' % (sets, updates),
                       look.button(p, 9109, 0, 0, half, 'Configure', 'SendClick(9)', 'grey', '[%s] + [%s]' % (sets, updates)) +
                       look.button(p, 9119, 0, 0, w, 'Configure', 'SendClick(9)', 'grey', '[%s] + ![%s]' % (sets, updates)) +
                       look.button(p, 9118, half + 26, 0, half, 'Update', 'SendClick(8)', 'grey', '[%s] + [%s]' % (sets, updates)) +
                       look.button(p, 9108, 0, 0, w, 'Update', 'SendClick(8)', 'grey', '![%s] + [%s]' % (sets, updates))))
    actions += ('<control type="group"><width>%d</width><height>76</height>%s' % (p.WIDTH, look.see('%s + %s' % (INSTALLED, KEPT))) +
                p.label(p.SIDE + 14, 0, w - 28, 50, 'Updates with Kodi Reimagined', 'p_foot', p.GREY) + '</control>')
    # Stages and one thin bar while this add-on installs (Kodi's hidden install box, install_progress.py).
    stage = HOME % 'Addon.Install.Stage'
    pct = HOME % 'Addon.Install.Percent'
    line = 84
    stage_h = len(STAGES) * line + 120
    sx = PAD
    stages = ''
    for n, name in enumerate(STAGES):
        y = 24 + n * line
        done, now = 'Integer.IsGreater(%s,%d)' % (stage, n), 'Integer.IsEqual(%s,%d)' % (stage, n)
        stages += (p.icon(sx - 4, y + (line - 60) // 2, 60, 'circle-check.png', 'FF30D158', '<visible>%s</visible>' % done) +
                   p.icon(sx - 4, y + (line - 60) // 2, 60, 'circle-regular.png', p.ACCENT, '<visible>%s</visible>' % now) +
                   p.icon(sx - 4, y + (line - 60) // 2, 60, 'circle-regular.png', 'FF636366', '<visible>![%s] + ![%s]</visible>' % (done, now)) +
                   p.label(sx + 76, y, w - 2 * PAD - 76, line, name, 'p_body', p.WHITE, 'left',
                           '<scroll>false</scroll><visible>%s | %s</visible>' % (done, now)) +
                   p.label(sx + 76, y, w - 2 * PAD - 76, line, name, 'p_body', p.GREY, 'left',
                           '<scroll>false</scroll><visible>![%s] + ![%s]</visible>' % (done, now)))
    bar_y = 24 + len(STAGES) * line + 16
    # The bar: a grey track and a blue fill in 5 % steps (Home properties are not a number Kodi's progress control reads).
    track_w = w - 2 * PAD
    bar = p.image(sx, bar_y, track_w, 10, M + 'dot.png', '33FFFFFF', '', border='5')
    for k in range(1, 21):
        bar += p.image(sx, bar_y, max(10, track_w * k // 20), 10, M + 'dot.png', 'FF0A84FF',
                       '<visible>Integer.IsGreater(%s,%d) + !Integer.IsGreater(%s,%d)</visible>' % (pct, (k - 1) * 5, pct, k * 5), border='5')
    install_card = ('<control type="group"><width>%d</width><height>%d</height><visible>%s</visible>' % (p.WIDTH, stage_h + GAP + 30, INSTALLING) +
                    '<control type="group"><left>%d</left><top>30</top>' % p.SIDE + p.surface(0, 0, w, stage_h, 'card43.png', p.SURFACE, 43) +
                    stages + bar +
                    p.label(sx, bar_y + 14, w - 2 * PAD, 56, '$INFO[%s]%%' % pct, 'p_foot', p.GREY, 'left') + '</control></control>')
    auto = ('<control type="radiobutton" id="13"><left>0</left><top>0</top><width>%d</width><height>%d</height>'
            '<label>[B]Auto-update[/B]</label><font>p_sub</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor>'
            '<align>left</align><aligny>center</aligny><textoffsetx>%d</textoffsetx><radioposx>%d</radioposx><radioposy>%d</radioposy>'
            '<radiowidth>130</radiowidth><radioheight>58</radioheight>%s'
            '<textureradioonfocus>%stoggle_on.png</textureradioonfocus><textureradioonnofocus>%stoggle_on.png</textureradioonnofocus>'
            '<textureradioofffocus>%stoggle_off.png</textureradioofffocus><textureradiooffnofocus>%stoggle_off.png</textureradiooffnofocus>'
            '</control>') % (w, look.ROW, p.WHITE, p.WHITE, pad, w - pad - 130, (look.ROW - 58) // 2, p.settings_page.highlight(p, w, look.ROW), M, M, M, M)
    rows = install_card + joined(p, [
        ('Control.IsEnabled(7) + ![%s]' % KEPT, entry(p, 9107, 'Enabled', 'SendClick(7)', switch=ENABLED)),
        ('Control.IsEnabled(13) + ![%s]' % KEPT, auto),
        ('Control.IsEnabled(10)', entry(p, 9110, 'Dependencies', 'SendClick(10)', NEEDS)),
        ('!String.IsEmpty(ListItem.AddonNews)', entry(p, 9115, 'Changelog', 'RunScript(service.kodi.ios.bootstrap,addon_changelog)', 'What changed')),
        ('Control.IsEnabled(14) + Control.IsVisible(14) + ![%s]' % KEPT, entry(p, 9114, 'Versions', 'SendClick(14)', VERSION))])
    uninstall = spacer(26) + bar_row('%s + Control.IsEnabled(6) + ![%s]' % (UNINSTALL, KEPT), look.button(p, 9161, 0, 0, w, 'Uninstall', 'SendClick(6)', 'red'))
    about = [(t('Author'), '$INFO[ListItem.AddonCreator]'), (t('Category'), '$INFO[ListItem.AddonType]'), (t('Version'), VERSION)]
    about_date = about + [(t('Updated'), '$VAR[Label_AddonInfo_LastUpdated]')]
    about_xml = (spacer(30) + '<control type="group"><width>%d</width><height>80</height>' % p.WIDTH +
                 p.label(p.SIDE + 20, 0, w - 40, 70, t('About'), 'p_h3', p.GREY) + '</control>' +
                 info_card(p, about_date, HAS_DATE) + info_card(p, about, '![%s]' % HAS_DATE.replace(' | ', '] + ![')))
    controls = ''.join(carrier(i) for i in (6, 7, 8, 9, 10, 12, 14))
    lst = ('<control type="grouplist" id="9400"><left>0</left><top>0</top><width>%d</width><bottom>0</bottom><orientation>vertical</orientation>'
           '<itemgap>0</itemgap><usecontrolcoords>true</usecontrolcoords>' % p.WIDTH +
           spacer(look.TOP + 10) + hero + actions + rows + uninstall + spacer(30) +
           text_block(p, t('Description'), '$INFO[ListItem.AddonDescription]', '!String.IsEmpty(ListItem.AddonDescription)') + about_xml + spacer(260) + '</control>')
    return controls, lst


def window(p, original):
    """portrait/DialogAddonInfo.xml. Fuse's landscape include is dropped; the dialog keeps its type and Kodi's ids."""
    controls, lst = page_body(p)
    header = look.head(p, [('$INFO[ListItem.Label]', '')], '<ondown>9400</ondown>')
    body = '<controls>' + p.backdrop() + controls + lst + header + '</controls>'
    return p.window('<window type="dialog" />', body, '9001',
                    '<animation effect="fade" start="0" end="100" time="160">WindowOpen</animation>'
                    '<onload>RunScript(service.kodi.ios.bootstrap,addons_page,needs,$INFO[ListItem.Property(Addon.ID)])</onload>')

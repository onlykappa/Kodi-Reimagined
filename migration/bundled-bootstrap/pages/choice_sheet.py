"""The choice sheet (owner-approved mockup round 3, boards 13-15): a bottom sheet in the Navigation menu's style.

One window for every picker that used Kodi's plain select box ("How would you like to watch", "Pick a quality", a
season's menu and its qualities). The card grows upward from a fixed bottom edge (a vertical grouplist aligned to
its bottom), so it is always as tall as its content; Cancel is its own capsule under it.

spec = {'art': image, 'badge': 'MOVIE · 2014', 'art_title': 'The Maze Runner',
        'heading': 'The Maze Runner', 'sub': 'Pick a quality · 25 versions found',
        'rows': [{'label', 'detail', 'tag', 'tag_kind' ('best'|'warn'|''), 'tint', 'glyph', 'cover' (0-100 or None)}],
        'link': 'Show All 25 Links', 'foot': 'Your choice is remembered ...'}
choose(spec) -> row index, len(rows) for the link row, -1 for Cancel/Back.
Other add-ons (the watch add-on, the version picker) open it through load(); without it they keep Kodi's box.
"""
import os, sys   # this file is also loaded straight from disk (another add-on, the page builders)
if os.path.dirname(os.path.abspath(__file__)) not in sys.path:
    sys.path.append(os.path.dirname(os.path.abspath(__file__)))
from reimagined_words import t
WINDOW = 'IOSChoiceSheet.xml'
MAX_ROWS = 8
ROW0, LINK, CANCEL, DIM = 9811, 9830, 9840, 9099
PRIM0 = 9930        # a main action (a white capsule): 9930-9937, one id per row
INSET = 28          # sheet v2: the grouped cards sit this far in from the sheet's edge
HERO = 104          # the header tile
TALL0 = 9850        # the same rows when they wrap: one id range per form (title 1-3 lines x detail 1-2 lines), 10 apart
BACK_KEYS = (9, 10, 92, 110)
SIDE = 32           # the sheet's distance from the screen's sides
ROW_H = 176
SWITCH_ROOM = 110   # ISSUE-307: the extra width a switch takes over a chevron
# Owner (2026-11-14): no text is cut off with "…". A row whose title or detail does not fit on one line wraps: the title on
# up to three lines, the detail on two, the row as tall as its lines (TITLE_LINE per title line, DETAIL_LINE per detail line).
# Characters per line (rig renders 2026-11-14 and 2026-11-15, Inter on the 1080-unit canvas): a title beside a tile 24, minus 5 for a chip,
# plus 5 without a tile; a detail beside a tile 42, plus 6 without.
FIT_TITLE, FIT_DETAIL = 24, 42   # ISSUE-348: a 27-letter bold title ("Pause uploads and try again") was cut at 24
TITLE_LINE, DETAIL_LINE = 62, 46


def lines(text, per_line):
    """How many lines a text wraps to at word boundaries (at least 1)."""
    count, used = 1, 0
    for word in str(text or '').split():
        need = len(word) + (1 if used else 0)
        if used and used + need > per_line:
            count, used = count + 1, len(word)
        else:
            used += need
    return count


def shape(row):
    """(title lines 1-3, detail lines 1-2) for a row."""
    title_fit = FIT_TITLE - (5 if row.get('tag') else 0) + (0 if row.get('tint') else 5)
    detail_fit = FIT_DETAIL + (0 if row.get('tint') else 6)
    if row.get('switch') is not None:   # ISSUE-307: a switch is wider than a chevron, so its row's text wraps sooner
        title_fit, detail_fit = title_fit - 6, detail_fit - 8
    return min(3, lines(row.get('label'), title_fit)), min(2, lines(row.get('detail'), detail_fit)) if row.get('detail') else 0


FORMS = [(t, d) for t in (1, 2, 3) for d in (1, 2)]


def tall_height(title_lines, detail_lines=2):
    return 28 + TITLE_LINE * title_lines + 8 + DETAIL_LINE * detail_lines + 30


def form(row):
    """The wrapped form's number (1-6, FORMS) for a row that does not fit on one line, else ''."""
    t, d = shape(row)
    return str(FORMS.index((t, max(1, d))) + 1) if (t > 1 or d > 1) else ''
ART_H = 420


def pos(grouped, index):
    """A row's place in the grouped card: only / first / mid / last (primary rows are not in the card)."""
    if index not in grouped:
        return ''
    at = grouped.index(index)
    return 'only' if len(grouped) == 1 else 'first' if at == 0 else 'last' if at == len(grouped) - 1 else 'mid'


def properties(spec):
    """Window properties for a spec (pure; tested without Kodi)."""
    rows = list(spec.get('rows') or [])[:MAX_ROWS]
    props = {'art': spec.get('art') or '', 'badge': spec.get('badge') or '', 'art_title': spec.get('art_title') or '',
             'heading': spec.get('heading') or '', 'sub': spec.get('sub') or '', 'link': spec.get('link') or '',
             'foot': spec.get('foot') or '', 'rows': str(len(rows)),
             # 'capsule': the button is a grey capsule with white text (Add a service, owner-approved mockup 2026-12-06); otherwise blue text
             'button': ('[COLOR FFFFFFFF]%s[/COLOR]' % (spec.get('button') or t('Cancel'))) if spec.get('capsule') else (spec.get('button') or t('Cancel')),
             'capsule': 'true' if spec.get('capsule') else '',
             'switches': 'true' if any(r.get('switch') is not None for r in rows) else '',
             # a plain choice list (settings pickers, owner 2026-11-29): a blue checkmark on the current row, no arrows, no Cancel (tap outside or Back closes it)
             'checks': 'true' if spec.get('check') else '',
             # sheet v2 (owner-approved mockup docs/design/sheets-v2-mockups.html): a header tile (a tint and glyph, or a logo) and a status chip
             'hero.tint': spec.get('tile_tint') or '', 'hero.glyph': glyph_path(spec.get('tile_glyph')), 'hero.art': spec.get('tile_art') or '',
             'hero.letter': spec.get('tile_letter') or '',
             'chip': spec.get('chip') or '', 'chip.kind': spec.get('chip_kind') or ''}
    grouped = [i for i, r in enumerate(rows) if not r.get('primary')]
    for n in range(1, MAX_ROWS + 1):
        row = rows[n - 1] if n <= len(rows) else {}
        cover = row.get('cover')
        props.update({'row.%d.label' % n: row.get('label') or '', 'row.%d.detail' % n: row.get('detail') or '',
                      'row.%d.tall' % n: form(row) if n <= len(rows) else '',
                      'row.%d.tag' % n: row.get('tag') or '', 'row.%d.tag_kind' % n: row.get('tag_kind') or '',
                      'row.%d.tint' % n: row.get('tint') or '', 'row.%d.glyph' % n: glyph_path(row.get('glyph')),
                      # a service's own logo, over the tile (which stays behind it as the stand-in while the picture is missing)
                      'row.%d.logo' % n: 'special://skin/extras/portrait/brand_%s.png' % row['logo'] if row.get('logo') else '',
                      # G3 (owner-approved bell sheet): a real switch instead of the chevron; 'on' / 'off', '' for none
                      'row.%d.switch' % n: '' if row.get('switch') is None else ('on' if row.get('switch') else 'off'),
                      # a read-only row (the sign-in code): no chevron, and a tap does nothing
                      'row.%d.inert' % n: 'true' if row.get('inert') else '',
                      # sheet v2: 'primary' is the one white capsule, 'danger' a red row; pos is the row's place in the grouped card
                      'row.%d.kind' % n: 'primary' if row.get('primary') else ('danger' if row.get('danger') else ''),
                      'row.%d.pos' % n: pos(grouped, n - 1) if row and not row.get('primary') else '',
                      'row.%d.color' % n: 'FFFF453A' if row.get('danger') else 'FFFFFFFF',
                      'row.%d.status' % n: row.get('status') or ('none' if row.get('danger') or row.get('plain') else ''),   # an action that opens no page has no chevron
                      'row.%d.letter' % n: row.get('letter') or '',
                      'row.%d.check' % n: 'true' if row.get('current') else '',
                      # the coverage bar in tenths (0-10); '' hides it
                      'row.%d.cover' % n: '' if cover is None else str(max(0, min(10, int(round(float(cover) / 10.0)))))})
    return props


def tall(row):
    """True when a row's title or detail would not fit on one line (it then wraps, never "…")."""
    title, detail = shape(row)
    return title > 1 or detail > 1


def result(control, rows, link):
    """The answer for a tapped control: a row index, len(rows) for the link, -1 otherwise."""
    if ROW0 <= control < ROW0 + min(rows, MAX_ROWS):
        return control - ROW0
    if PRIM0 <= control < PRIM0 + min(rows, MAX_ROWS):
        return control - PRIM0
    for k in range(len(FORMS)):
        if TALL0 + 10 * k <= control < TALL0 + 10 * k + min(rows, MAX_ROWS):
            return control - TALL0 - 10 * k
    if control == LINK and link:
        return rows
    return -1


def glyph_path(name):
    """A row tile's glyph: an icon name ('trash.png') becomes the skin's icon path (rig render, 2026-11-14: the tiles
    drew as bare coloured squares because the image control was given the bare name)."""
    name = str(name or '')
    return name if not name or '://' in name or name.startswith(('/', '$')) else 'special://skin/extras/icons/' + name


def choose(spec, xbmcgui=None, xbmc=None, path=None, toggle=None):
    import os
    if xbmcgui is None:
        import xbmcgui
    if xbmc is None:
        import xbmc
    props = properties(spec)
    rows, link = int(props['rows']), bool(props['link'])

    class Sheet(xbmcgui.WindowXMLDialog):
        def onInit(self):
            self.answer = -1
            for key, value in props.items():
                self.setProperty(key, value)
            try:
                first = TALL0 + 10 * (int(props['row.1.tall']) - 1) if props.get('row.1.tall') else ROW0   # FORMS index
                self.setFocusId(first if rows else (LINK if link else CANCEL))
            except Exception:
                pass

        def onClick(self, control):
            index = result(control, rows, link)
            if 0 <= index < rows and props.get('row.%d.inert' % (index + 1)):
                return                      # a read-only row: the sheet stays as it is
            if toggle is not None and 0 <= index < rows and props.get('row.%d.switch' % (index + 1)):
                # A switch row flips in place: the sheet stays open and only the switch moves (G3).
                try:
                    state = toggle(index)
                except Exception:
                    state = None
                if state is not None:
                    self.setProperty('row.%d.switch' % (index + 1), 'on' if state else 'off')
                    props['row.%d.switch' % (index + 1)] = 'on' if state else 'off'
                return
            self.answer = index
            self.close()

        def onAction(self, action):
            if action.getId() in BACK_KEYS:
                self.answer = -1
                self.close()

    sheet = Sheet(WINDOW, path or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                  'Default', '1080i')
    try:
        sheet.doModal()
        return getattr(sheet, 'answer', -1)
    finally:
        del sheet


def load():
    """This module from another add-on (None when the bootstrap add-on or its sheet is not there)."""
    try:
        import importlib.util
        import os
        import xbmcaddon
        here = xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path')
        source = os.path.join(here, 'resources', 'lib', 'choice_sheet.py')
        if not os.path.isfile(source):
            return None
        spec = importlib.util.spec_from_file_location('kodi_ios_choice_sheet', source)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.HOME = here
        return module
    except Exception:
        return None


def window(p):
    """portrait/IOSChoiceSheet.xml (p: the portrait module)."""
    W = p.WIDTH - 2 * SIDE
    P = lambda k: '$INFO[Window().Property(%s)]' % k
    has = lambda k: '!String.IsEmpty(Window().Property(%s))' % k
    is_ = lambda k, v: 'String.IsEqual(Window().Property(%s),%s)' % (k, v)
    card = p.SURFACE          # the sheet (v2); the grouped cards are SURFACE2
    grp = p.SURFACE2
    Wc = W - 2 * INSET
    kind_is = lambda n, v: is_('row.%d.kind' % n, v)
    slab = lambda h, extra='': p.image(0, 0, W, h, p.MEDIA + 'white.png', card, extra)

    def block(h, inner, visible=''):
        vis = '<visible>%s</visible>' % visible if visible else ''
        return '<control type="group"><width>%d</width><height>%d</height>%s%s%s</control>' % (W, h, vis, slab(h), inner)

    cap = lambda name: ('<control type="image"><width>%d</width><height>48</height>'
                        '<texture border="44,0,44,0" colordiffuse="%s">%s%s</texture></control>') % (W, card, p.MEDIA, name)
    # The title's art with its kind and name over it (board 13).
    art = block(ART_H + 20,
                p.image(34, 0, W - 68, ART_H, P('art'), p.WHITE, '', '>scale', p.MEDIA + 'card_mask.png', background=True) +
                p.image(34, ART_H - 200, W - 68, 200, p.MEDIA + 'hero_fade.png', 'B3000000', '', '', p.MEDIA + 'card_mask.png') +
                p.label(74, ART_H - 120, W - 148, 100, P('art_title'), 'p_h2', p.WHITE, 'left', '<scroll>false</scroll>') +
                # The badge on a dark capsule that fits its text (a disabled auto-width button), right-aligned.
                '<control type="grouplist"><left>34</left><top>24</top><width>%d</width><height>60</height><orientation>horizontal</orientation>'
                '<align>right</align><usecontrolcoords>true</usecontrolcoords><visible>%s</visible>' % (W - 68 - 24, has('badge')) +
                '<control type="button"><width min="80" max="420">auto</width><height>56</height><label>[B]%s[/B]</label><font>p_cap</font>'
                '<textoffsetx>22</textoffsetx><align>center</align><aligny>center</aligny><enable>false</enable><disabledcolor>%s</disabledcolor>'
                '<texturenofocus border="28" colordiffuse="99000000">%spill_56.png</texturenofocus>'
                '<texturefocus border="28" colordiffuse="99000000">%spill_56.png</texturefocus></control></control>' % (P('badge'), p.WHITE, p.MEDIA, p.MEDIA),
                has('art'))
    heading = block(84, p.label(48, 8, W - 96, 76, '[B]%s[/B]' % P('heading'), 'p_h3', p.WHITE, 'center', '<scroll>false</scroll>'), has('heading'))
    sub = block(108, p.label(56, 0, W - 112, 100, P('sub'), 'p_foot', p.GREY, 'center',
                             '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>'), has('sub'))

    def gblock(n, h, inner, visible):
        """A row of the grouped card (sheet v2): the sheet's colour behind, the card's slab (rounded at the ends by its place), the row's content inset."""
        k = 'row.%d.pos' % n
        white = lambda y, hh, cond: p.image(INSET, y, Wc, hh, p.MEDIA + 'white.png', grp, '<visible>%s</visible>' % cond)
        capi = lambda name, y, cond: ('<control type="image"><left>%d</left><top>%d</top><width>%d</width><height>48</height><visible>%s</visible>'
                                      '<texture border="44,0,44,0" colordiffuse="%s">%s%s</texture></control>') % (INSET, y, Wc, cond, grp, p.MEDIA, name)
        top, bottom_, mid_ = is_(k, 'first') + ' | ' + is_(k, 'only'), is_(k, 'last') + ' | ' + is_(k, 'only'), is_(k, 'mid')
        slabs = (white(0, h, mid_) + capi('cap_top.png', 0, top) + white(48, h - 48, is_(k, 'first')) + white(0, h - 48, is_(k, 'last')) +
                 capi('cap_bottom.png', h - 48, bottom_) + white(48, h - 96, is_(k, 'only')))
        vis = '<visible>%s</visible>' % visible if visible else ''
        return ('<control type="group"><width>%d</width><height>%d</height>%s%s%s<control type="group"><left>%d</left><width>%d</width><height>%d</height>%s</control></control>'
                % (W, h, vis, slab(h), slabs, INSET, Wc, h, inner))

    def prim(n):
        """The one main action: a white capsule (sheet v2), outside the grouped card."""
        k = 'row.%d.' % n
        return block(172, '<control type="button" id="%d"><left>48</left><top>22</top><width>%d</width><height>128</height>'
                     '<label>[B]%s[/B]</label><font>p_body</font><textcolor>FF000000</textcolor><focusedcolor>FF000000</focusedcolor><align>center</align><aligny>center</aligny>'
                     '<texturefocus border="64" colordiffuse="FFE5E5EA">%spill_128.png</texturefocus><texturenofocus border="64" colordiffuse="FFFFFFFF">%spill_128.png</texturenofocus>'
                     '<onup>%d</onup><ondown>%d</ondown></control>' % (PRIM0 + n - 1, W - 96, P(k + 'label'), p.MEDIA, p.MEDIA,
                                                                       PRIM0 + n - 2 if n > 1 else PRIM0, PRIM0 + n if n < MAX_ROWS else LINK),
                     has(k + 'label') + ' + ' + kind_is(n, 'primary'))

    def tag_button(n):
        kinds = (('best', p.GREEN, '3330D158'), ('warn', 'FFFF9F0A', '33FF9F0A'), ('', p.GREY, '24EBEBF5'))
        out = ''
        for kind, text, fill in kinds:
            cond = is_('row.%d.tag_kind' % n, kind) if kind else '!%s + !%s' % (is_('row.%d.tag_kind' % n, 'best'), is_('row.%d.tag_kind' % n, 'warn'))
            out += ('<control type="button"><width min="60" max="320">auto</width><height>48</height><top>8</top>'
                    '<label>[B]%s[/B]</label><font>p_cap</font><textoffsetx>16</textoffsetx><align>center</align><aligny>center</aligny>'
                    '<disabledcolor>%s</disabledcolor><textcolor>%s</textcolor><enable>false</enable>'
                    '<texturenofocus border="24" colordiffuse="%s">%spill_56.png</texturenofocus>'
                    '<texturefocus border="24" colordiffuse="%s">%spill_56.png</texturefocus>'
                    '<visible>%s + %s</visible></control>') % (P('row.%d.tag' % n), text, text, fill, p.MEDIA, fill, p.MEDIA,
                                                              has('row.%d.tag' % n), cond)
        return out

    def chevron_or_switch(h, k):
        """The row's right edge: a chevron, or (G3) a switch. Owner (rig render, 2026-11-15: "the switches look a little bulky,
        should be more pill shaped, not so fat"): a full pill, 112 x 56 (ends fully round), green when on, with a 46 knob."""
        on, off = is_(k + 'switch', 'on'), is_(k + 'switch', 'off')
        tw, th, kd = 112, 56, 46
        x, y = Wc - 48 - tw, (h - th) // 2
        chevron = ('<control type="group"><visible>!%s + !%s + String.IsEmpty(Window().Property(%sinert)) + String.IsEmpty(Window().Property(checks)) + String.IsEmpty(Window().Property(%sstatus))</visible>%s</control>' % (on, off, k, k, p.icon(Wc - 72, (h - 34) // 2, 34, 'chevron-right.png', p.GREY)) +
                   '<control type="group"><visible>!String.IsEmpty(Window().Property(%scheck))</visible>%s</control>' % (k, p.icon(Wc - 48 - 52, (h - 52) // 2, 52, 'check.png', p.ACCENT)))
        # sheet v2 (Add a service): "ok" a green tick (signed in), "add" a small white capsule
        chevron += ('<control type="group"><visible>%s</visible>%s</control>' % (is_(k + 'status', 'ok'), p.icon(Wc - 48 - 52, (h - 52) // 2, 52, 'check.png', p.GREEN)) +
                    '<control type="group"><visible>%s</visible>%s%s</control>' % (
                        is_(k + 'status', 'add'), p.image(Wc - 48 - 150, (h - 64) // 2, 150, 64, p.MEDIA + 'pill_56.png', p.WHITE, '', border=28),
                        p.label(Wc - 48 - 150, (h - 64) // 2, 150, 64, '[B]Add[/B]', 'p_cap', 'FF000000', 'center', '<scroll>false</scroll>')))
        track = lambda cond, color: p.image(x, y, tw, th, p.MEDIA + 'pill_56.png', color, '<visible>%s</visible>' % cond, border=28)
        knob = lambda cond, kx: p.image(kx, y + (th - kd) // 2, kd, kd, p.MEDIA + 'avatar_s.png', p.WHITE, '<visible>%s</visible>' % cond)
        return chevron + track(on, p.GREEN) + track(off, 'FF39393D') + knob(on, x + tw - 5 - kd) + knob(off, x + 5)

    def row(n):
        k = 'row.%d.' % n
        tile = has(k + 'tint')
        tx_tile, tx_plain = 172, 48
        text_w = Wc - 48 - 80
        sep = p.image(48, 0, Wc - 48, 2, p.MEDIA + 'white.png', p.SEP, '<visible>!%s + !%s + !String.IsEmpty(Window().Property(row.%d.pos))</visible>' % (is_('row.%d.pos' % n, 'first'), is_('row.%d.pos' % n, 'only'), n))
        tiles = ('<control type="image"><left>48</left><top>%d</top><width>96</width><height>96</height>'
                 '<texture border="26" colordiffuse="%s">%stile100.png</texture><visible>%s</visible></control>'
                 % ((ROW_H - 96) // 2, P(k + 'tint'), p.MEDIA, tile) +
                 p.icon(72, (ROW_H - 48) // 2, 48, P(k + 'glyph'), p.WHITE, '<visible>%s</visible>' % tile) +
                 p.image(48, (ROW_H - 96) // 2, 96, 96, P(k + 'logo'), p.WHITE, '<visible>%s</visible>' % has(k + 'logo')))

        def text(x, visible, narrow=False):
            w = text_w - (x - 48) - (SWITCH_ROOM if narrow else 0)

            def title_at(top):
                return ('<control type="grouplist"><left>%d</left><top>%d</top><width>%d</width><height>64</height><orientation>horizontal</orientation>'
                        '<itemgap>14</itemgap><usecontrolcoords>true</usecontrolcoords>' % (x, top, w) +
                        '<control type="label"><width max="%d">auto</width><height>64</height><font>p_h3</font><textcolor>%s</textcolor>'
                        '<aligny>center</aligny><label>%s</label><scroll>false</scroll></control>' % (w - 140, P(k + 'color'), P(k + 'label')) +
                        tag_button(n) + '</control>')
            # a row with no second line (a plain choice) has its title in the middle of the row, not at the top
            title = ('<control type="group"><visible>%s</visible>%s</control><control type="group"><visible>!%s + !%s</visible>%s</control>'
                     % (has(k + 'detail'), title_at(28), has(k + 'detail'), has(k + 'cover'), title_at((ROW_H - 64) // 2)) +
                     '<control type="group"><visible>!%s + %s</visible>%s</control>' % (has(k + 'detail'), has(k + 'cover'), title_at(28)))
            detail = p.label(x, 96, w, 50, P(k + 'detail'), 'p_foot', p.GREY, 'left', '<scroll>false</scroll>')
            bar = ''
            bar_w = w - 20
            bar += p.image(x, 150, bar_w, 10, p.MEDIA + 'white.png', 'FF3A3A3C', '<visible>%s</visible>' % has(k + 'cover'))
            for t in range(1, 11):
                color = p.GREEN if t == 10 else p.ACCENT
                bar += p.image(x, 150, bar_w * t // 10, 10, p.MEDIA + 'white.png', color,
                               '<visible>%s</visible>' % is_(k + 'cover', t))
            return '<control type="group"><visible>%s</visible>%s%s%s</control>' % (visible, title, detail, bar)

        def tall_text(x, visible, lines_, dlines, narrow=False):
            # The title on `lines_` lines (the chip on its right), then the detail on up to two: wrapped, never "…".
            w = text_w - (x - 48) - (SWITCH_ROOM if narrow else 0)
            th = TITLE_LINE * lines_
            chip = ('<control type="grouplist"><left>%d</left><top>28</top><width>%d</width><height>64</height><orientation>horizontal</orientation>'
                    '<align>right</align><usecontrolcoords>true</usecontrolcoords>' % (x, w) + tag_button(n) + '</control>')
            wrap = '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>'
            title = p.label(x, 28, w - 150, th, P(k + 'label'), 'p_h3', P(k + 'color'), 'left', wrap)
            title_wide = p.label(x, 28, w, th, P(k + 'label'), 'p_h3', P(k + 'color'), 'left', wrap)
            detail = p.label(x, 28 + th + 8, w, DETAIL_LINE * dlines, P(k + 'detail'), 'p_foot', p.GREY, 'left', wrap)
            return ('<control type="group"><visible>%s</visible>%s<control type="group"><visible>%s</visible>%s</control>'
                    '<control type="group"><visible>!%s</visible>%s</control>%s</control>') % (
                visible, chip, has(k + 'tag'), title, has(k + 'tag'), title_wide, detail)

        def button(h, index):
            # Remote/keyboard only (touch taps the row): up/down to the neighbouring rows' same form.
            base = TALL0 + 10 * index
            up = str(base + n - 2) if n > 1 else str(base)
            down = str(base + n) if n < MAX_ROWS else str(LINK)
            return ('<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>'
                    '<texturefocus /><texturenofocus /><onup>%s</onup><ondown>%s</ondown></control>'
                    % (base + n - 1, Wc, h, up, down))

        def tiles_at(h):
            return ('<control type="image"><left>48</left><top>%d</top><width>96</width><height>96</height>'
                    '<texture border="26" colordiffuse="%s">%stile100.png</texture><visible>%s</visible></control>'
                    % ((h - 96) // 2, P(k + 'tint'), p.MEDIA, tile) +
                    p.icon(72, (h - 48) // 2, 48, P(k + 'glyph'), p.WHITE, '<visible>%s</visible>' % tile) +
                    p.image(48, (h - 96) // 2, 96, 96, P(k + 'logo'), p.WHITE, '<visible>%s</visible>' % has(k + 'logo')))

        talls = ''
        for index, (lines_, dlines) in enumerate(FORMS):
            h = tall_height(lines_, dlines)
            talls += gblock(n, h, sep + button(h, index) + tiles_at(h) + tall_text(tx_tile, tile, lines_, dlines) +
                           tall_text(tx_plain, '!' + tile + ' + !' + has('switches'), lines_, dlines) +
                           tall_text(tx_plain, '!' + tile + ' + ' + has('switches'), lines_, dlines, True) + chevron_or_switch(h, k),
                           has(k + 'label') + ' + ' + is_(k + 'tall', index + 1) + ' + !%s' % is_(k + 'kind', 'primary'))
        inner = (sep + '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>%d</height><label></label>'
                 '<texturefocus /><texturenofocus /><onup>%s</onup><ondown>%s</ondown></control>'
                 % (ROW0 + n - 1, Wc, ROW_H, ROW0 + n - 2 if n > 1 else ROW0, ROW0 + n if n < MAX_ROWS else LINK) +
                 tiles + text(tx_tile, tile) + text(tx_plain, '!' + tile + ' + !' + has('switches')) +
                 text(tx_plain, '!' + tile + ' + ' + has('switches'), True) + chevron_or_switch(ROW_H, k))
        return gblock(n, ROW_H, inner, has(k + 'label') + ' + ' + '!' + has(k + 'tall') + ' + !%s' % is_(k + 'kind', 'primary')) + prim(n) + talls

    link = block(132, p.image(0, 0, W, 2, p.MEDIA + 'white.png', p.SEP) +
                 '<control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><height>132</height>'
                 '<label>[B]%s[/B]</label><font>p_body</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor>'
                 '<align>center</align><aligny>center</aligny><texturefocus /><texturenofocus /></control>'
                 % (LINK, W, P('link'), p.ACCENT, p.ACCENT), has('link'))
    foot = block(150, p.label(56, 18, W - 112, 120, P('foot'), 'p_cap', p.GREY, 'center',
                              '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>'), has('foot'))
    top_pad = block(44, p.image((W - 120) // 2, 6, 120, 8, p.MEDIA + 'white.png', 'FF5A5A5E'), '')
    tx = (W - 1) // 2
    hero = block(HERO + 36,
                 p.image((W - HERO) // 2, 4, HERO, HERO, p.MEDIA + 'tile100.png', P('hero.tint'), '<visible>%s</visible>' % has('hero.tint'), border=26) +
                 p.icon((W - 52) // 2, 4 + (HERO - 52) // 2, 52, P('hero.glyph'), p.WHITE, '<visible>%s + %s</visible>' % (has('hero.tint'), has('hero.glyph'))) +
                 p.label((W - HERO) // 2, 4, HERO, HERO, '[B]%s[/B]' % P('hero.letter'), 'p_h2', p.WHITE, 'center', '<visible>%s + %s</visible><scroll>false</scroll>' % (has('hero.tint'), has('hero.letter'))) +
                 p.image((W - 220) // 2, 4, 220, HERO, p.MEDIA + 'tile100.png', grp, '<visible>%s</visible>' % has('hero.art'), border=26) +
                 p.image((W - 220) // 2 + 20, 4 + 12, 180, HERO - 24, P('hero.art'), p.WHITE, '<visible>%s</visible>' % has('hero.art'), '>keep'),
                 has('hero.tint') + ' | ' + has('hero.art'))

    def chip_button(kind, text, fill):
        cond = is_('chip.kind', kind) if kind else '!%s + !%s' % (is_('chip.kind', 'good'), is_('chip.kind', 'live'))
        return ('<control type="button"><width min="80" max="640">auto</width><height>52</height><label>[B]%s[/B]</label><font>p_cap</font>'
                '<textoffsetx>26</textoffsetx><align>center</align><aligny>center</aligny><enable>false</enable><disabledcolor>%s</disabledcolor>'
                '<texturenofocus border="28" colordiffuse="%s">%spill_56.png</texturenofocus><texturefocus border="28" colordiffuse="%s">%spill_56.png</texturefocus>'
                '<visible>%s</visible></control>') % (P('chip'), text, fill, p.MEDIA, fill, p.MEDIA, cond)
    chip = block(76, '<control type="grouplist"><left>0</left><top>8</top><width>%d</width><height>56</height><orientation>horizontal</orientation>'
                 '<align>center</align><usecontrolcoords>true</usecontrolcoords>%s%s%s</control>' % (
                     W, chip_button('good', p.GREEN, '2430D158'), chip_button('live', p.WHITE, 'FFFF453A'), chip_button('', p.GREY, '24EBEBF5')), has('chip'))
    bottom = 36
    cancel_h = 120
    sheet_bottom = bottom   # anchored to the real bottom edge: a home-button phone's canvas is 1920 tall, not 2090, and absolute tops cut the sheet off there
    # sheet v2: Cancel / Done is blue text inside the sheet (this spacer is its room; a plain choice list has none)
    room = block(cancel_h, '', 'String.IsEmpty(Window().Property(checks))')
    spacer = block(24, '', '!String.IsEmpty(Window().Property(checks))')
    stack = ('<control type="grouplist" id="9800"><left>%d</left><top>0</top><width>%d</width><bottom>%d</bottom>'
             '<orientation>vertical</orientation><align>right</align><itemgap>0</itemgap><usecontrolcoords>false</usecontrolcoords>'
             % (SIDE, W, sheet_bottom) +
             cap('cap_top.png') + top_pad + art + hero + heading + sub + chip + ''.join(row(n) for n in range(1, MAX_ROWS + 1)) +
             link + foot + room + spacer + cap('cap_bottom.png') + '</control>')
    cancel = ('<control type="button" id="%d"><left>%d</left><bottom>%d</bottom><width>%d</width><height>%d</height>'
              '<label>[B]%s[/B]</label><font>p_body</font><textcolor>%s</textcolor><focusedcolor>%s</focusedcolor>'
              '<align>center</align><aligny>center</aligny><texturefocus /><texturenofocus /><onup>%d</onup><visible>String.IsEmpty(Window().Property(checks))</visible></control>'
              % (CANCEL, SIDE, bottom + 48 + 6, W, cancel_h - 12, P('button'), p.ACCENT, p.ACCENT, ROW0))
    capsule = ('<control type="image"><left>%d</left><bottom>%d</bottom><width>%d</width><height>96</height><texture border="48" colordiffuse="FF2C2C2E">%spill_128.png</texture>'
               '<visible>!String.IsEmpty(Window().Property(capsule))</visible></control>' % (SIDE + INSET, bottom + 48 + 6 + 6, W - 2 * INSET, p.MEDIA))
    body = ('<controls><control type="button" id="%d"><left>0</left><top>0</top><width>%d</width><bottom>0</bottom>'
            '<texturefocus colordiffuse="99000000">%swhite.png</texturefocus><texturenofocus colordiffuse="99000000">%swhite.png</texturenofocus>'
            '<onclick>Close</onclick></control>' % (DIM, p.WIDTH, p.MEDIA, p.MEDIA) + stack + capsule + cancel + '</controls>')
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!-- %s -->\n<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol>'
            '<animation effect="slide" start="0,300" end="0,0" time="260" tween="cubic" easing="out">WindowOpen</animation>'
            '<animation effect="fade" start="0" end="100" time="180">WindowOpen</animation>'
            '<animation effect="fade" start="100" end="0" time="140">WindowClose</animation>%s</window>\n') % (p.MARKER, ROW0, body)

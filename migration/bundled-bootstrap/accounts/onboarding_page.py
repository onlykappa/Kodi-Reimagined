"""The first-open pages (phone): Welcome, "Set up Kodi", the Debrid picker and "You're all set".

Owner-approved board docs/design/first-run-signin-mockups.html (2026-12-22); the words and rules are firstrun.py and the window is driven by onboarding.py. "Set up Kodi" keeps
the checklist's ids and properties (rows 9100 + n in firstrun.keys order, white button 9200, done.N / sub.N / primary) and adds name.N (the account on a finished row), progress
and count (the bar). Earlier boards: 2026-12-03 simple checklist, 2026-12-06 logo tiles (docs/design/streaming-first-run-open-mockups.html).
"""
import firstrun

WINDOW = 'IOSOnboarding.xml'
WELCOME_WINDOW, PICK_WINDOW, ALLSET_WINDOW = firstrun.WELCOME, firstrun.PICK, firstrun.ALLSET
KEYS = firstrun.keys(False)                    # alldebrid, drive, trakt, notify
KEYS_WINDOWS = firstrun.keys(True)             # alldebrid, drive, download, trakt, home, subtitles, notify
ROW_H, TILE = 200, 128
NO_SERVICE = 'Continue without a service'      # the phones have no P2P, so not the PC's words about a P2P VPN
PICK_BASE, PICK_NONE = 9300, 9310              # picker rows 9300 + n, "No service"
STORE_WINDOW, STORE_BASE, STORE_DONE = 'IOSStorePick.xml', 9320, 9330      # Where downloads are stored: rows 9320 + n, Done


def tile(p, key, x, y, size=TILE, radius=30):
    """The plain glyph tile of a step; Google Drive wears its real logo (brand_drive.png)."""
    if key == 'drive':
        return p.image(x, y, size, size, p.MEDIA + firstrun.LOGO['drive'])
    tint, glyph = firstrun.TILES[key]
    out = p.surface(x, y, size, size, 'tile84.png', tint, radius)
    if glyph == 'play':
        return out + p.image(x + size * 40 // 128, y + size * 36 // 128, size * 52 // 128, size * 56 // 128, p.MEDIA + 'play.png', 'FF000000')
    return out + p.icon(x + size // 4, y + size // 4, size // 2, p.ICONS + glyph, p.WHITE)


def service_tile(p, key, x, y, size, radius=30):
    """A debrid service's tile in the picker: its real logo when the app has the file, else a neutral tile with the service's glyph."""
    logo = firstrun.SERVICE_LOGO.get(key)
    if logo:
        return p.image(x, y, size, size, p.MEDIA + logo)
    return p.surface(x, y, size, size, 'tile84.png', firstrun.NEUTRAL, radius) + p.icon(x + size // 4, y + size // 4, size // 2, p.ICONS + firstrun.SERVICE_GLYPH[key], p.WHITE)


def bar(p, x, y, w, total):
    """The "x of 4 done" bar: a grey track and a green fill that is one of `total` widths (window property count)."""
    out = p.image(x, y, w, 12, p.MEDIA + 'white.png', 'FF3A3A3C')
    for n in range(1, total + 1):
        out += p.image(x, y, w * n // total, 12, p.MEDIA + 'white.png', p.GREEN, '<visible>String.IsEqual(Window.Property(count),%d)</visible>' % n)
    return out


def window_xml(body, comment, default):
    return ('<?xml version="1.0" encoding="UTF-8"?><!-- Kodi-iOS player controls: %s -->'
            '<window type="dialog"><defaultcontrol always="true">%d</defaultcontrol><controls>' % (comment, default) + body + '</controls></window>')


def summary_tile(p, n, x, y, size, radius=24):
    """The tile of summary row n from its sum.n.* properties: a ready-made logo when there is one, else a coloured square with a glyph."""
    P = lambda k: '$INFO[Window.Property(sum.%d.%s)]' % (n, k)
    logo = '!String.IsEmpty(Window.Property(sum.%d.logo))' % n
    has = '!String.IsEmpty(Window.Property(sum.%d.name))' % n
    return (p.surface(x, y, size, size, 'tile84.png', P('tint'), radius, '<visible>%s + !%s</visible>' % (has, logo)) +
            p.icon(x + size // 4, y + size // 4, size // 2, p.ICONS + P('icon'), p.WHITE, '<visible>%s + !%s</visible>' % (has, logo)) +
            p.image(x, y, size, size, p.MEDIA + P('logo'), p.WHITE, '<visible>%s</visible>' % logo))


def page(p):
    """Set up Kodi: four rows in four groups (STREAMING, LIBRARY, WATCH HISTORY, MORE), the bar and one white button."""
    import status_ui as u
    side, width = p.SIDE, p.WIDTH - 2 * p.SIDE
    body = p.backdrop()
    body += p.label(side, 150, width, 115, 'Set up Kodi', 'p_large')
    body += p.label(side, 272, width, 60, '$INFO[Window.Property(progress)] \u00b7 change any time in Accounts', 'p_foot', p.GREY)
    body += bar(p, side, 348, width, len(firstrun.COUNTED_PHONE))
    y = 410
    for title, group in firstrun.PHONE_GROUPS:
        body += p.label(side + 30, y, width - 60, 56, title, 'p_cap', p.GREY, 'left', '<aligny>center</aligny>')
        y += 64
        body += u.card(p, side, y, width, ROW_H * len(group))
        for key in group:
            n = KEYS.index(key)
            name, sub, action = firstrun.row_text(key, False)
            tx, ty = side + 40, y + (ROW_H - TILE) // 2
            body += tile(p, key, tx, ty)
            text_x, action_x = tx + TILE + 36, side + width - 46 - 300
            if key == 'download':      # the place in grey under a two-line name; Change stays, there is no tick
                body += p.label(text_x, y + 14, 480, 116, '[B]' + name + '[/B]', 'p_body', p.WHITE, 'left', '<aligny>center</aligny><wrapmultiline>true</wrapmultiline>')
                body += p.label(text_x, y + 134, 480, 56, '$INFO[Window.Property(name.%d)]' % n, 'p_cap', p.GREY)
                body += p.label(action_x, y + (ROW_H - 60) // 2, 300, 60, action, 'p_foot_b', p.ACCENT, 'right')
                body += u.tap(p, 9100 + n, side, y, width, ROW_H)
                y += ROW_H
                continue
            body += p.label(text_x, y + 46, 420, 70, '[B]' + name + '[/B]', 'p_body')
            not_done = '!String.IsEqual(Window.Property(done.%d),true)' % n
            body += p.label(text_x, y + 124, 420, 56, sub, 'p_cap', p.GREY, 'left', '<visible>%s + !String.IsEqual(Window.Property(sub.%d),true)</visible>' % (not_done, n))
            if key == 'alldebrid':      # AllDebrid can be signed in with no subscription (setup_items.SUBSCRIBE)
                body += p.label(text_x, y + 124, 420, 56, 'Needs a subscription', 'p_cap', p.GREY, 'left', '<visible>String.IsEqual(Window.Property(sub.%d),true)</visible>' % n)
            body += p.label(text_x, y + 124, 420, 56, '$INFO[Window.Property(name.%d)]' % n, 'p_cap', p.GREEN, 'left', '<visible>String.IsEqual(Window.Property(done.%d),true)</visible>' % n)
            for text, color, visible in ((action, p.ACCENT, '%s + !String.IsEqual(Window.Property(sub.%d),true)' % (not_done, n)),
                                         ('Subscribe \u203a', p.ACCENT, 'String.IsEqual(Window.Property(sub.%d),true)' % n),
                                         ('\u2713', p.GREEN, 'String.IsEqual(Window.Property(done.%d),true)' % n)):
                if text.startswith('Subscribe') and key != 'alldebrid':continue
                body += p.label(action_x, y + (ROW_H - 60) // 2, 300, 60, text, 'p_foot_b', color, 'right', '<visible>%s</visible>' % visible)
            body += u.tap(p, 9100 + n, side, y, width, ROW_H)
            y += ROW_H
        y += 40
    # Bottom anchoring keeps the button visible on the iPhone 7's 1080x1920 canvas as well as the taller 1080x2090 canvas.
    body += '<control type="group"><bottom>60</bottom><width>%d</width><height>134</height>' % p.WIDTH
    body += p.pill_button(9200, side, 0, width, 134, '$INFO[Window.Property(primary)]', [], 'primary')
    body += '</control>'
    return window_xml(body, 'approved first-run Set up Kodi (first-run-signin board)', 9100)


PHONE_HEIGHT = 2090       # the page these pages were drawn for


def welcome(p):
    """Welcome: the K, a title, one line and Get started (and the Restore line only while firstrun.RESTORE_ACTION is set)."""
    side, width = p.SIDE, p.WIDTH - 2 * p.SIDE
    down = max(0, (p.HEIGHT - PHONE_HEIGHT) // 2)      # a tablet's page is taller: the K and the words stay in the middle, as on the phone
    body = p.backdrop()
    body += p.image((p.WIDTH - 220) // 2, 520 + down, 220, 218, p.MEDIA + 'kodi_k.png')
    body += p.label(side, 790 + down, width, 220, '[B]Welcome to Kodi Reimagined[/B]', 'p_title', p.WHITE, 'center', '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>')
    body += p.label(side + 40, 1040 + down, width - 80, 180, 'Films, shows and live sports in one place. Ready in about two minutes.', 'p_body', p.GREY, 'center', '<aligny>top</aligny><wrapmultiline>true</wrapmultiline>')
    restore = bool(firstrun.RESTORE_ACTION)
    body += '<control type="group"><bottom>60</bottom><width>%d</width><height>%d</height>' % (p.WIDTH, 134 + (150 if restore else 0))
    body += p.pill_button(9200, side, 0, width, 134, 'Get started', [], 'primary')
    if restore:
        import status_ui as u
        body += p.label(side, 150, width, 118, 'I already have a backup \u00b7 Restore', 'p_body', p.ACCENT, 'center') + u.tap(p, 9201, side, 150, width, 118)
    body += '</control>'
    return window_xml(body, 'approved first-run Welcome (first-run-signin board)', 9200)


def picker(p):
    """Pick your debrid service: a sheet over the page with the four services and "No service" (ids 9300 + n and 9310)."""
    import status_ui as u
    side, width = p.SIDE, p.WIDTH - 2 * p.SIDE
    sheet_h, row_h, tile_size = 1150, 168, 104
    top = p.HEIGHT - sheet_h
    body = p.image(0, 0, p.WIDTH, p.HEIGHT, p.MEDIA + 'white.png', '99000000')
    sheet = p.surface(0, top, p.WIDTH, sheet_h + 120, 'group.png', p.SURFACE, 64)
    sheet += p.surface((p.WIDTH - 72) // 2, top + 20, 72, 10, 'pill_56.png', 'FF5A5A5F', 5)
    sheet += p.label(side, top + 60, width, 90, '[B]Pick your debrid service[/B]', 'p_h3', p.WHITE, 'center')
    sheet += p.label(side + 40, top + 150, width - 80, 60, 'One at a time. You can add others later.', 'p_foot', p.GREY, 'center')
    card_top = top + 240
    sheet += u.card(p, side, card_top, width, row_h * 4, p.SURFACE2)
    for n, (key, name, _pc, phone_line, _action) in enumerate(firstrun.PICK_SERVICES):
        y = card_top + n * row_h
        if n:
            sheet += p.image(side + 40, y, width - 80, 3, p.MEDIA + 'white.png', '1FEBEBF5')
        sheet += service_tile(p, key, side + 36, y + (row_h - tile_size) // 2, tile_size, 26)
        text_x = side + 36 + tile_size + 30
        if phone_line:
            sheet += p.label(text_x, y + 26, 420, 60, '[B]%s[/B]' % name, 'p_body') + p.label(text_x, y + 94, 420, 50, phone_line, 'p_cap', p.GREY)
        else:
            sheet += p.label(text_x, y + 34, 420, 100, '[B]%s[/B]' % name, 'p_body', p.WHITE, 'left', '<aligny>center</aligny>')
        for color, visible in ((p.ACCENT, '!String.IsEqual(Window.Property(pick.%d.done),true)' % n), (p.GREEN, 'String.IsEqual(Window.Property(pick.%d.done),true)' % n)):
            sheet += p.label(side + width - 40 - 280, y + (row_h - 60) // 2, 280, 60, '$INFO[Window.Property(pick.%d.action)]' % n, 'p_foot_b', color, 'right', '<visible>%s</visible>' % visible)
        sheet += u.tap(p, PICK_BASE + n, side, y, width, row_h)
    sheet += p.label(side, card_top + row_h * 4 + 24, width, 118, NO_SERVICE, 'p_body', p.ACCENT, 'center') + u.tap(p, PICK_NONE, side, card_top + row_h * 4 + 24, width, 118)
    return window_xml(p.bottom_anchored(body + sheet), 'approved first-run Debrid picker (first-run-signin board)', PICK_BASE)


def store(p):
    """Where downloads are stored (approved mobile sign-in board, 2b and 2c): This iPhone, Google Drive, Premiumize, a tick on the one in use, and Done."""
    import status_ui as u
    side, width = p.SIDE, p.WIDTH - 2 * p.SIDE
    row_h, tile_size, top = 190, 104, 520
    body = p.backdrop()
    body += p.label(side, 150, width, 230, 'Where downloads are stored', 'p_title', p.WHITE, 'left', '<aligny>bottom</aligny><wrapmultiline>true</wrapmultiline><scroll>false</scroll>')
    body += p.label(side, 400, width, 60, 'Your library and downloads use this place.', 'p_foot', p.GREY)
    body += u.card(p, side, top, width, row_h * len(firstrun.STORE_ROWS))
    for n, (word, name, _line) in enumerate(firstrun.STORE_ROWS, 1):
        y = top + (n - 1) * row_h
        if n > 1:
            body += p.image(side + 40, y, width - 80, 3, p.MEDIA + 'white.png', '1FEBEBF5')
        tx, ty = side + 36, y + (row_h - tile_size) // 2
        if word == 'pc':
            body += p.surface(tx, ty, tile_size, tile_size, 'tile84.png', 'FF8E8E93', 26) + p.icon(tx + 26, ty + 26, 52, p.ICONS + 'download.png', p.WHITE)
        else:
            body += p.image(tx, ty, tile_size, tile_size, p.MEDIA + {'drive': 'brand_drive.png', 'premiumize': 'brand_premiumize.png'}[word])
        text_x = tx + tile_size + 30
        body += p.label(text_x, y + 36, 480, 60, '[B]%s[/B]' % name, 'p_body') + p.label(text_x, y + 104, 560, 50, '$INFO[Window.Property(st.%d.sub)]' % n, 'p_cap', p.GREY)
        body += p.label(side + width - 40 - 260, y + (row_h - 60) // 2, 260, 60, 'Sign in \u203a', 'p_foot_b', p.ACCENT, 'right',
                        '<visible>String.IsEqual(Window.Property(st.%d.sign),true)</visible>' % n)
        body += p.label(side + width - 40 - 260, y + (row_h - 60) // 2, 260, 60, '\u2713', 'p_foot_b', p.ACCENT, 'right',
                        '<visible>String.IsEqual(Window.Property(st.%d.tick),true)</visible>' % n)
        body += u.tap(p, STORE_BASE + n - 1, side, y, width, row_h)
    body += '<control type="group"><bottom>60</bottom><width>%d</width><height>134</height>' % p.WIDTH
    body += p.pill_button(STORE_DONE, side, 0, width, 134, 'Done', [], 'primary')
    body += '</control>'
    return window_xml(body, 'approved mobile Where downloads are stored (mobile start-signin board 2b, 2c)', STORE_BASE)


def allset(p):
    """You're all set: a green tick, what is set up (up to firstrun.SLOTS rows from sum.N.* properties) and Go to Home."""
    import status_ui as u
    side, width = p.SIDE, p.WIDTH - 2 * p.SIDE
    body = p.backdrop()
    body += p.surface((p.WIDTH - 150) // 2, 190, 150, 150, 'tile100.png', p.GREEN, 75)
    body += p.icon((p.WIDTH - 80) // 2, 225, 80, p.ICONS + 'check.png', p.WHITE)
    body += p.label(side, 380, width, 110, '[B]You\u2019re all set[/B]', 'p_title', p.WHITE, 'center')
    row_h, tile_size, gap, top = 150, 100, 14, 540
    for n in range(1, min(firstrun.SLOTS, 6) + 1):
        y = top + (n - 1) * (row_h + gap)
        has = '!String.IsEmpty(Window.Property(sum.%d.name))' % n
        body += u.card(p, side, y, width, row_h, None, '<visible>%s</visible>' % has)
        tx = side + 36
        body += summary_tile(p, n, tx, y + (row_h - tile_size) // 2, tile_size)
        text_x = tx + tile_size + 30
        body += p.label(text_x, y + 26, 520, 60, '[B]$INFO[Window.Property(sum.%d.name)][/B]' % n, 'p_body', p.WHITE, 'left', '<visible>%s</visible>' % has)
        body += p.label(text_x, y + 88, 520, 50, '$INFO[Window.Property(sum.%d.sub)]' % n, 'p_cap', p.GREY, 'left', '<visible>%s</visible>' % has)
        body += p.label(side + width - 40 - 260, y + (row_h - 60) // 2, 260, 60, '$INFO[Window.Property(sum.%d.status)]' % n, 'p_foot_b', p.GREEN, 'right', '<visible>%s</visible>' % has)
    body += '<control type="group"><bottom>60</bottom><width>%d</width><height>260</height>' % p.WIDTH
    body += p.label(side, 0, width, 56, 'Add more any time in Settings \u203a Accounts', 'p_cap', p.GREY, 'center')
    body += p.pill_button(9200, side, 100, width, 134, 'Go to Home', [], 'primary')
    body += '</control>'
    return window_xml(body, 'approved first-run You\u2019re all set (first-run-signin board)', 9200)


def files(p):
    # Match the other app sheets: the same portrait canvas is used in the fallback folder.
    import brand_icons
    out = {}
    for name, draw in ((WINDOW, page), (WELCOME_WINDOW, welcome), (PICK_WINDOW, picker), (ALLSET_WINDOW, allset), (STORE_WINDOW, store)):
        xml = draw(p).encode()
        out.update({folder + '/' + name: xml for folder in ('portrait', '1080i')})
    out.update(brand_icons.files(p.png))
    return out

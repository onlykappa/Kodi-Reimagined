"""The first-open checklist page, "Set up Kodi" (owner-approved simple version, 2026-12-03)."""
WINDOW = 'IOSOnboarding.xml'
KEYS = ('drive', 'alldebrid', 'trakt', 'notify')
# Windows (owner-approved mockup 2026-12-13): Watch history (Trakt or Simkl), Subtitles and Notifications are OPTIONAL; only the first RECOMMENDED keys decide the button and Done.
KEYS_WINDOWS = ('drive', 'alldebrid', 'home', 'trakt', 'subtitles', 'notify')   # Notifications on the PC: a Windows notice; the row sends a test one (windows_toast)
RECOMMENDED = ('drive', 'alldebrid')
RECOMMENDED_WINDOWS = ('drive', 'alldebrid', 'home')   # the PC also recommends saving the home network (Private streaming, board signin-home-network 2026-12-20)


def page(p):
    """Owner-approved 2026-12-03 (docs/design/set-up-kodi-simple-mockups.html): one card of four rows (name, one detail line, a blue action or a green tick), a short
    no-AllDebrid note, one white button and Skip. Everything is optional, so there are no tags."""
    import status_ui as u
    side, width = p.SIDE, p.WIDTH - 2 * p.SIDE
    body = p.backdrop()
    body += p.label(side, 170, width, 115, 'Set up Kodi', 'p_large')
    body += p.label(side, 290, width, 70, 'Four quick steps. You can do them later.', 'p_foot', p.GREY)
    # Owner-approved 2026-12-06 (docs/design/streaming-first-run-open-mockups.html, screen 1): logo tiles, "Streaming" (AllDebrid or TorBox) instead of AllDebrid, smaller grey lines.
    rows = (('Google Drive', 'Your media library', 'Sign in ›'),
            ('Debrid services', 'AllDebrid, TorBox, Real-Debrid, Premiumize', 'Add ›'),
            ('Watch history', 'Trakt or Simkl, or both', 'Choose ›'),   # Version 1.1 (board docs/design/simkl-mockups.html, screen 4): was Trakt; Choose opens a menu of Trakt and Simkl
            ('Notifications', 'Episodes and games', 'Allow ›'))
    top, row_h, tile = 440, 216, 128
    body += u.card(p, side, top, width, row_h * 4)
    for n, (name, sub, action) in enumerate(rows):
        y = top + n * row_h
        if n:
            body += p.image(side + 46, y, width - 92, 3, p.MEDIA + 'white.png', '1FEBEBF5')
        tx, ty = side + 40, y + (row_h - tile) // 2
        if n == 0:
            body += p.image(tx, ty, tile, tile, p.MEDIA + 'brand_drive.png')
        elif n == 2:
            body += p.surface(tx, ty, tile, tile, 'tile84.png', 'FFFF453A', 30)
            body += p.icon(tx + 32, ty + 32, 64, p.ICONS + 'circle-check.png', p.WHITE)
        else:
            body += p.surface(tx, ty, tile, tile, 'tile84.png', 'FFFF9F0A' if n == 1 else 'FF30B0C7', 30)
            body += (p.image(tx + 40, ty + 36, 52, 56, p.MEDIA + 'play.png', 'FF000000') if n == 1 else p.icon(tx + 32, ty + 32, 64, p.ICONS + 'bell.png', p.WHITE))
        text_x, action_x = tx + tile + 36, side + width - 46 - 300
        body += p.label(text_x, y + 40, 420, 70, '[B]' + name + '[/B]', 'p_body')
        body += p.label(text_x, y + 118, 420, 56, sub, 'p_cap', p.GREY, 'left', '<visible>!String.IsEqual(Window.Property(sub.%d),true)</visible>' % n)
        body += p.label(text_x, y + 118, 420, 56, 'Signed in, but needs a subscription', 'p_cap', p.GREY, 'left',
                        '<visible>String.IsEqual(Window.Property(sub.%d),true)</visible>' % n)
        for text, color, visible in ((action, p.ACCENT, '!String.IsEqual(Window.Property(done.%d),true) + !String.IsEqual(Window.Property(sub.%d),true)' % (n, n)),
                                     ('Subscribe ›', p.ACCENT, 'String.IsEqual(Window.Property(sub.%d),true)' % n),
                                     ('\u2713', p.GREEN, 'String.IsEqual(Window.Property(done.%d),true)' % n)):
            body += p.label(action_x, y + (row_h - 60) // 2, 300, 60, text, 'p_foot_b', color, 'right', '<visible>%s</visible>' % visible)
        body += u.tap(p, 9100 + n, side, y, width, row_h)
    note = top + row_h * 4 + 30
    body += p.textbox(side + 12, note, width - 24, 150, '[B]No streaming service?[/B] A P2P VPN works too. Sources start a little slower.', 'p_foot', p.GREY)
    # Bottom anchoring keeps both actions visible on the iPhone 7's 1080x1920 canvas as well as the taller 1080x2090 canvas.
    body += '<control type="group"><bottom>46</bottom><width>%d</width><height>284</height>' % p.WIDTH
    body += p.pill_button(9200, side, 0, width, 134,
                          '$INFO[Window.Property(primary)]', [], 'primary')
    body += p.label(side, 150, width, 124, 'Skip for now', 'p_body', p.GREY, 'center')
    body += u.tap(p, 9201, side, 150, width, 124)
    body += '</control>'
    return ('<?xml version="1.0" encoding="UTF-8"?><!-- Kodi-iOS player controls: approved first-run checklist -->'
            '<window type="dialog"><defaultcontrol always="true">9100</defaultcontrol><controls>'
            + body + '</controls></window>')


def files(p):
    # Match the other app sheets: the same portrait canvas is used in the fallback folder.
    xml = page(p).encode()
    import brand_icons
    out = {folder + '/' + WINDOW: xml for folder in ('portrait', '1080i')}
    out.update(brand_icons.files(p.png))
    return out

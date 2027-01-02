"""portrait/IOSPhoneSavedLinks.xml: Saved links on a phone, iPhone and Android (board v1.5/mobile-19, approved by Sir). What the page does is saved_links_page.py and what each state means is
saved_links_view.py, the same as on Windows; here are the phone's layout and the few words the board says shorter (words()).

Properties: sl.* (saved_links_view.KEYS), sl.auto.on, and card.* for the card at the foot (pages.foot_card)."""
from links_phone_parts import BLACK, CARD, COLOUR, FADE, GREY, RAISED, TILE, WHITE, Y0, Kit, both, group, has, is_, no, prop, see, slide
from reimagined_words import t

WINDOW = 'IOSPhoneSavedLinks.xml'
MAIN, STOP, DEVICE, DRIVE, AUTO, IMPORT, EXPORT, FIRST, SECOND = 9811, 9812, 9801, 9802, 9803, 9804, 9805, 9831, 9832      # Stop and the card at the foot are the phone's own
CARD_KEYS = ('card.h', 'card.b', 'card.n', 'card.b1', 'card.b2')
TONES = {'blue': 'bl', 'green': 'g', 'amber': 'y'}
BLUE, ON = 'FF0A84FF', 'FF30D158'
GAP, PLAIN, BUTTON, BAR = 26, 206, 158, 34      # the count card alone; what its button and the line of a save add
WHERE, ERROR, AUTO_H, ADD = 480, 300, 178, 296


def words(props, state):
    """The phone's own words over saved_links_view.view()'s. -> the same dictionary."""
    account, drive = props.get('sl.account') == 'yes', props.get('sl.where') == 'drive'
    count = int(state.get('unique_links') or 0)
    trouble = bool(props.get('sl.error'))
    if account:
        props['sl.drive.sub'] = t('Keeps a copy you can share with your other devices.')
    if state.get('catalogue_available', True) and props.get('sl.button.k') != 'stop':
        if not count:
            props['sl.status'] = t('Nothing saved yet.')
        elif not drive:
            props['sl.status'] = t('Saved on this phone only.')
        elif trouble:
            props['sl.status'] = t('Not saved to Drive')
        elif '[CR]' in props.get('sl.status', ''):      # "Last saved to Google Drive" over the time
            props['sl.status'] = '%s[CR]%s' % (t('Last saved to Drive'), props['sl.status'].split('[CR]', 1)[1])
    if account and not drive:
        props['sl.auto.sub'] = (t('Only for Google Drive. This phone keeps the list as you search.') if count else t('Turn on \u201cThis phone and Google Drive\u201d first.'))
    elif drive and props.get('sl.auto') == 'on' and props.get('sl.button.k') != 'stop':      # the time stands in the card already
        props['sl.auto.sub'] = t('About every 5 minutes while Kodi is open')
    elif drive and props.get('sl.auto') == 'off':
        props['sl.auto.sub'] = t('Off. Saved only when you press Save now.')
    kind, title, body = (props.get(k, '') for k in ('sl.sheet', 'sl.sheet.title', 'sl.sheet.body'))
    buttons = {'': (), 'replace': (t('Replace'), t('Keep it'))}.get(kind, (t('OK'),))
    props.update(zip(CARD_KEYS, (title, body, str(len(buttons) or ''), *(tuple(buttons) + ('', ''))[:2])))
    return props


def action(control, props):
    """What the phone's own buttons do, in saved_links_page.Page's words: on the foot card 'right' writes over the file and 'left' is the safe way out."""
    if control == STOP:
        return 'main'
    if control == 9300:
        return 'left'
    if control in (FIRST, SECOND):
        return 'right' if props.get('sl.sheet') == 'replace' and control == FIRST else 'left'
    return ''


def safe(props):
    """The foot card's button that changes nothing."""
    return SECOND if props.get('sl.sheet') == 'replace' else FIRST


def textures(p):
    """Google Drive's own mark, bare, from the shapes brand_icons.py keeps."""
    import brand_icons
    wide, high, samples = 88, 80, 3

    def pixel(x, y):
        found = []
        for i in range(samples):
            for j in range(samples):
                px, py = (x + (i + .5) / samples) * 87.3 / wide, (y + (j + .5) / samples) * 78.0 / high
                found += [colour for colour, polygon in brand_icons.DRIVE if brand_icons.inside(px, py, polygon)][:1]
        if not found:
            return 0, 0, 0, 0
        return tuple(int(sum(c[n] for c in found) / len(found)) for n in range(3)) + (int(255 * len(found) / samples ** 2),)
    return {'drive_mark.png': p.png(wide, high, pixel)}


def page(p, foot_card):
    k = Kit(p)
    x, w, ix, iw, M = k.x, k.w, k.ix, k.iw, p.MEDIA
    saving, button = is_('sl.button.k', 'stop'), has('sl.button')

    # ---- how many, when, and the button ----
    top = ''
    for name, tone in TONES.items():
        here = is_('sl.tone', name)
        top += (k.card(x, Y0, w, PLAIN, FADE[tone], both(here, no('sl.button'))) + k.card(x, Y0, w, PLAIN + BUTTON, FADE[tone], both(here, button, '!' + saving)) +
                k.card(x, Y0, w, PLAIN + BUTTON + BAR, FADE[tone], both(here, saving)) + k.pic(ix, Y0 + 38, 130, 130, 'tile100.png', TILE[tone], here) +
                p.image(ix + 28, Y0 + 66, 74, 74, M + 'pv_i_link.png', COLOUR[tone], see(here), aspect='>keep'))
    top += k.text(ix + 160, Y0 + 28, 350, 96, prop('sl.count'), 'p_title', WHITE) + k.text(ix + 160, Y0 + 118, 350, 50, 'saved links', 'p_foot', GREY)
    for colour, cond in ((COLOUR['y'], is_('sl.tone', 'amber')), ('FFD1D1D6', '!' + is_('sl.tone', 'amber'))):
        top += k.lines(ix + 500, Y0 + 30, iw - 500, 146, prop('sl.status'), 'p_foot', colour, 'right', cond)
    top += k.pic(ix, Y0 + 192, iw, 14, 'pill_6.png', 'FF3A3A3C', saving, 3)
    for n in range(5, 101, 5):
        top += k.pic(ix, Y0 + 192, iw * n // 100, 14, 'pill_6.png', BLUE, both(saving, is_('sl.bar', n)), 3)
    by = Y0 + PLAIN - 10
    top += (k.wide(MAIN, ix, by, iw, prop('sl.button'), WHITE, BLACK, is_('sl.button.k', 'white')) + k.wide(0, ix, by, iw, prop('sl.button'), 'FF3A3A3C', GREY, is_('sl.button.k', 'off')) +
            group(k.pic(ix, by + BAR, iw, 128, 'pill_128.png', RAISED, '', 64) + k.text(ix, by + BAR, iw, 128, prop('sl.button'), 'p_btn', WHITE, 'center'), saving))
    top += k.press(STOP, ix, by + BAR, iw, 128, saving)      # Stop stands a little lower than Save now

    # ---- where: drawn for the card with a button; everything under it moves up or down ----
    y = Y0 + PLAIN + BUTTON + GAP
    moves = slide(-BUTTON, no('sl.button')) + slide(BAR, saving)

    def choice(ident, cy, high, picture, name, sub, chosen, dim='', extra=''):
        out = k.card(x + 28, cy, w - 56, high, RAISED)
        out += p.image(ix + 2, cy + (high - 56) // 2, 56, 56, M + 'circle_line.png', BLUE, see(chosen)) + p.image(ix + 2, cy + (high - 56) // 2, 56, 56, M + 'circle_line.png', 'FF636366', see('!' + chosen))
        out += k.pic(ix + 15, cy + (high - 30) // 2, 30, 30, 'avatar.png', BLUE, chosen) + picture(cy + (high - 52) // 2)
        out += k.text(ix + 138, cy + 22, iw - 138, 54, name, 'p_row', WHITE, cond=dim and '!' + dim)
        if dim:      # beside "Sign in" the name takes two lines
            out += k.lines(ix + 138, cy + 12, iw - 358, 116, name, 'p_row', GREY, cond=dim)
        return out + sub(cy + 74) + extra + k.press(ident, x + 28, cy, w - 56, high)

    device, drive = is_('sl.where', 'device'), is_('sl.where', 'drive')
    alone = is_('sl.account', 'no')
    where = k.card(x, y, w, WHERE, CARD) + k.text(ix, y + 22, iw, 60, 'Where to save', 'p_row', WHITE)
    where += choice(DEVICE, y + 96, 148, lambda py: p.icon(ix + 70, py, 52, 'mobile-screen-button.png', 'FFD1D1D6'), 'This phone',
                    lambda sy: k.text(ix + 138, sy, iw - 134, 52, 'Always. Your saved links stay on this phone.', 'p_foot', GREY), device)
    dy, dh = y + 258, 196
    sign = group(k.pic(x + w - 28 - 226, dy + 58, 200, 72, 'pill_72.png', WHITE, '', 36) + k.text(x + w - 28 - 222, dy + 58, 192, 72, 'Sign in', 'p_foot_b', BLACK, 'center'), alone)
    where += choice(DRIVE, dy, dh, lambda py: p.image(ix + 70, py, 52, 52, M + 'drive_mark.png', WHITE, see('!' + alone), aspect='>keep') + p.image(ix + 70, py, 52, 52, M + 'drive_mark.png', '80FFFFFF', see(alone), aspect='>keep'),
                    'This phone and Google Drive', lambda sy: k.lines(ix + 138, sy, iw - 150, 100, prop('sl.drive.sub'), 'p_foot', GREY, cond='!' + alone) +
                    k.text(ix + 138, sy + 56, iw - 358, 52, prop('sl.drive.sub'), 'p_foot', 'FFFFB340', cond=alone), drive, alone, sign)
    y += WHERE + GAP

    # ---- what went wrong ----
    wrong = group(k.card(x, y, w, ERROR, 'FF341A19') + k.text(ix, y + 22, iw, 56, 'Could not save to Google Drive', 'p_tile', 'FFFF6961') +
                  k.lines(ix, y + 80, iw, ERROR - 100, prop('sl.error'), 'p_foot', WHITE), has('sl.error'))
    y += ERROR + GAP

    # ---- Save automatically, Add to the list ----
    usable = has('sl.auto.on')
    low = k.card(x, y, w, AUTO_H, CARD)
    low += k.text(ix, y + 18, iw - 180, 54, 'Save automatically', 'p_row', WHITE, cond=usable) + k.text(ix, y + 18, iw - 180, 54, 'Save automatically', 'p_row', GREY, cond=no('sl.auto.on'))
    low += k.lines(ix, y + 72, iw - 180, 92, prop('sl.auto.sub'), 'p_foot', GREY)
    on = is_('sl.auto', 'on')
    for picture, cond, colour in (('toggle_on.png', on, WHITE), ('toggle_off.png', both('!' + on, usable), WHITE), ('toggle_off.png', both('!' + on, no('sl.auto.on')), '80FFFFFF')):
        low += p.image(ix + iw - 130, y + (AUTO_H - 58) // 2, 130, 58, M + picture, colour, see(cond))
    low += k.press(AUTO, x, y, w, AUTO_H, usable)
    y += AUTO_H + GAP
    half = (iw - 24) // 2
    low += (k.card(x, y, w, ADD, CARD) + k.text(ix, y + 20, iw, 60, 'Add to the list', 'p_row', WHITE) + k.wide(IMPORT, ix, y + 94, half, 'Import\u2026', RAISED, WHITE, h=112) +
            k.wide(EXPORT, ix + half + 24, y + 94, half, 'Export\u2026', RAISED, WHITE, h=112) + k.text(ix, y + 220, iw, 56, prop('sl.import'), 'p_foot', GREY))
    under = group(where + wrong + group(low, '', slide(-(ERROR + GAP), no('sl.error'))), '', moves)

    # A tap beside the card at the foot closes it, as with every card there.
    beside = ('<control type="button" id="9300"><left>0</left><top>0</top><width>%d</width><height>%d</height><texturefocus colordiffuse="B3000000">%swhite.png</texturefocus>'
              '<texturenofocus colordiffuse="B3000000">%swhite.png</texturenofocus></control>' % (p.WIDTH, p.HEIGHT + 400, M, M))
    sheet = group(beside + p.bottom_anchored(foot_card(p, 'card', FIRST, 2, (9841, 9842))), has('card.n'))
    return k.window(k.fit(top + under) + k.heading('Saved links') + sheet, DEVICE, 'Saved links (board v1.5/mobile-19), drawn by saved_links_phone_page.py')

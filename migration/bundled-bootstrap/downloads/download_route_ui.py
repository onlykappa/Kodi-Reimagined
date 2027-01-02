"""The words of the Where downloads go page (Version 1.1, board docs/design/where-downloads-go-page-mockups.html, approved by the owner 2026-12-22): one row per place with a tile, a
radio button, its folder and free space, and its sign-in state; then Advanced: per type (a switch, and Films and TV shows rows under it when it is on). The rules are download_route.py;
the layout is IOSDownloadRoute.xml (phone: settings_page.py, Windows: migration/windows/ui/downloadroutepage.py) and download_route_page.py is the window. Plain Python: the disk, the
Drive figures and what is signed in are passed in (host tests).

Window properties. For place n (1 This PC, 2 Google Drive, 3 Premiumize cloud; the phone page has no row 1): rt.n.name / sub / tint / icon (a glyph) / logo (a ready-made tile, which
replaces the glyph tile) / right (the word on the right) / tone (ok | link) / radio (on | off | '' = no radio) / dim ('true' = greyed) / change ('true' = a Change folder action).
Per type: pt.on ('on' | 'off'), pt.dim ('true' = the radio buttons step back), pt.sub, pt.films, pt.shows. And foot."""
import download_route as dr
from reimagined_words import t

ROWS = (dr.PC, dr.DRIVE, dr.PREMIUMIZE)           # row n is ROWS[n - 1]
LOOK = {dr.PC: ('FF8E8E93', 'desktop.png', ''), dr.DRIVE: ('FFFFFFFF', 'cloud.png', 'brand_drive.png'), dr.PREMIUMIZE: ('FFFF375F', 'star.png', 'brand_premiumize.png')}
FOOT = 'Streams are not affected. Downloads already saved stay where they are.'
NONE_FOOT = 'Sign in to Google Drive or Premiumize cloud first. Downloads need one of them.'
JOIN = ' \u00b7 '


def size_text(count):
    import premiumize_account
    return premiumize_account.size_text(count)


def free_text(count):
    """'412 GB free', or '' when the figure is not known (never an error, never a made-up number)."""
    if not isinstance(count, (int, float)) or isinstance(count, bool) or count < 0:
        return ''
    return t('%s free') % size_text(count)


def pc_sub(profile, free, wide=True):
    """'Videos \u203a Kodi Downloads \u00b7 412 GB free' (the folder shortened to its last two names); the phone: 'Kodi Downloads \u00b7 12 GB free'."""
    return JOIN.join(x for x in (dr.short_path(dr.pc_folder(profile)) if wide else 'Kodi Downloads', free_text(free)) if x)


def drive_sub(signed, free, wide):
    if not signed:
        return t('Not signed in')
    return JOIN.join(x for x in ((t('Your Drive \u203a ') if wide else '') + 'Kodi Downloads', free_text(free)) if x)


def premiumize_sub(signed, info, wide):
    """'My Files \u203a Kodi Downloads \u00b7 2.1 GB used, <1% of fair use' (phone: 'My Files \u00b7 2.1 GB used'); `info` is what premiumize_account kept ({} = nothing kept yet)."""
    if not signed:
        return t('Not signed in')
    where = t('My Files \u203a Kodi Downloads') if wide else t('My Files')
    if not info or 'used' not in info:
        return where
    import premiumize_account
    used = '%s used' % size_text(info.get('used'))
    if wide and isinstance(info.get('limit'), (int, float)):
        used += ', %s' % premiumize_account.fair_use_text(info['limit'])
    return where + JOIN + used


def props(profile, drive, premiumize, pc=False, disk_free=None, drive_free=None, pm_info=None, wide=None):
    """All the window properties. `pc` is True on Windows (This PC row, the wide texts); disk_free / drive_free are free bytes or None; pm_info is premiumize_account.read(profile)."""
    wide = pc if wide is None else wide
    now = dr.current(profile, drive, premiumize, pc)
    kinds = dr.per_type(profile)
    signed = {dr.PC: True, dr.DRIVE: drive, dr.PREMIUMIZE: premiumize}
    subs = {dr.PC: pc_sub(profile, disk_free, wide), dr.DRIVE: drive_sub(drive, drive_free, wide), dr.PREMIUMIZE: premiumize_sub(premiumize, pm_info, wide)}
    out = {'foot': t(FOOT if dr.places(drive, premiumize, pc) else NONE_FOOT)}
    for n, word in enumerate(ROWS, 1):
        if word == dr.PC and not pc:
            continue
        tint, glyph, logo = LOOK[word]
        if word == dr.PC and not wide:
            glyph = 'download.png'     # not a desk computer on a phone
        on = signed[word]
        out.update({'rt.%d.name' % n: dr.label(word), 'rt.%d.sub' % n: subs[word], 'rt.%d.tint' % n: tint, 'rt.%d.icon' % n: glyph, 'rt.%d.logo' % n: logo,
                    'rt.%d.right' % n: '' if word == dr.PC else (t('Signed in') if on else t('Sign in')), 'rt.%d.tone' % n: 'ok' if on else 'link',
                    'rt.%d.radio' % n: ('on' if word == now else 'off') if on else '', 'rt.%d.dim' % n: '' if on else 'true', 'rt.%d.change' % n: 'true' if word == dr.PC and wide else ''})
    out.update({'pt.on': 'on' if kinds else 'off', 'pt.dim': 'true' if kinds else '', 'pt.sub': t('Films and shows go to different places') if wide else t('Films and shows apart')})
    for key, kind in (('pt.films', 'movie'), ('pt.shows', 'episode')):
        out[key] = dr.label(dr.for_kind(profile, kind, drive, premiumize, pc))
    return out


def blank():
    """Every property set to '' (a page redraw clears a row that went away)."""
    out = {'foot': '', 'pt.on': '', 'pt.dim': '', 'pt.sub': '', 'pt.films': '', 'pt.shows': ''}
    for n in range(1, len(ROWS) + 1):
        for key in ('name', 'sub', 'tint', 'icon', 'logo', 'right', 'tone', 'radio', 'dim', 'change'):
            out['rt.%d.%s' % (n, key)] = ''
    return out


class Page(object):
    """What the page does. `ops` gives: signed() -> (drive, premiumize); pc (bool); profile; disk_free(folder) -> bytes | None; drive_free() -> bytes | None; pm_info() -> dict;
    browse(folder) -> the folder picked or ''; sign_in(word); notify(kind, title, text); choose(spec) -> row index or -1."""

    def __init__(self, ops):
        self.ops = ops

    def props(self):
        o = self.ops
        drive, pm = o.signed()
        free = o.disk_free(dr.pc_folder(o.profile)) if o.pc else None
        out = blank()
        out.update(props(o.profile, drive, pm, o.pc, free, o.drive_free() if drive else None, o.pm_info() if pm else None, getattr(o, 'wide', o.pc)))
        return out

    def tap_place(self, word):
        """A place row was tapped: it becomes the place at once and a notice says so; one that is not signed in opens its sign-in. Returns the place now in use or None."""
        o = self.ops
        drive, pm = o.signed()
        if word not in dr.rows_for(o.pc):
            return None
        if not {dr.PC: True, dr.DRIVE: drive, dr.PREMIUMIZE: pm}[word]:
            o.sign_in(word)
            return None
        picked = dr.pick_place(word, o.profile, drive, pm, o.pc)
        if picked:
            o.notify('info', t('Downloads go to %s') % t(dr.label(picked)), t('New downloads are sent there now.'))
        return picked

    def change_folder(self):
        """Change folder (This PC): the folder picker's answer is kept where pc_downloads reads it. Returns the folder kept, '' when cancelled."""
        o = self.ops
        if not o.pc:
            return ''
        chosen = str(o.browse(dr.pc_folder(o.profile)) or '').strip()
        if not chosen:
            return ''
        try:
            state = o.look(chosen)
        except AttributeError:
            state = ''
        if state:      # said now, not at the next download; the folder in use stays
            import device_words
            import folder_check
            o.say(t(device_words.here("Couldn't save to this PC")), folder_check.words(state, chosen))
            return ''
        if not dr.set_pc_folder(chosen, o.profile):
            return ''
        o.notify('info', t('This PC saves to %s') % dr.short_path(dr.saved_pc_folder(o.profile)), t('New downloads to this PC go there.'))
        return dr.saved_pc_folder(o.profile)

    def tap_switch(self):
        """The Advanced: per type switch. Returns True when it is on after."""
        o = self.ops
        drive, pm = o.signed()
        on = not dr.per_type(o.profile)
        dr.set_per_type(on, o.profile, drive, pm, o.pc)
        return on

    def tap_kind(self, kind):
        """Films or TV shows: a short list of the places that can be used. Returns the place picked, or None."""
        o = self.ops
        drive, pm = o.signed()
        if kind not in dr.KINDS:
            return None
        word = dr.pick_kind(kind, o.choose(dr.kind_spec(kind, o.profile, drive, pm, o.pc)), o.profile, drive, pm, o.pc)
        if word:
            o.notify('info', t('%s go to %s') % (t(dr.KIND_NAME[kind]), t(dr.label(word))), t('New downloads of this kind are sent there now.'))
        return word

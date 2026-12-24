"""The words of the install help cards, exactly as the board has them (addon-windows-07-install-help-mockups.html, screens 1 to 6). Pure; install_card.py draws
what these return: {title, body, rows: [(name, line, tag, mark)], buttons: [label, ...], focus, foot}. mark: '' | 'done' | 'now' | 'next' (screen 3). Python 3.8."""

NOTHING = 'Nothing was changed.'
TRUST = 'Nothing is installed until you choose. Only add things from people you trust.'
NEW_PLACE, BY_ITSELF, HAVE = 'New place', 'Added by itself', 'Installed'
MAX_ROWS = 4


def card(title, body, buttons, rows=(), foot='', focus=0, tile='addon', letter=''):
    """tile: what stands at the top ('addon': the add-on's own picture, or its first letter; else a key of install_card.TILES)."""
    return {'title': title, 'body': body, 'buttons': list(buttons), 'rows': list(rows)[:MAX_ROWS], 'foot': foot, 'focus': focus, 'tile': tile, 'letter': letter[:1]}


def not_done(name, had):
    """What did not happen; an update leaves the person with what they had."""
    return ('%s was not updated. You still have the version you had.' if had else '%s was not installed.') % name


def kept_line(added, name, had=False):
    """'Nothing was changed.' only when that is true; else what was kept."""
    if not added:
        return NOTHING
    return '%s %s added. %s was not %s.' % (' and '.join(added), 'was' if len(added) == 1 else 'were', name, 'updated' if had else 'installed')


def needs(name, new, automatic=(), present=()):
    """Screens 1 and 2. new: [(part, site)] from places not added yet; automatic: [(part, repository)] from the person's own; present: [part] already there."""
    rows = [(part, 'From %s' % site, NEW_PLACE, '') for part, site in new]
    rows += [(part, 'From %s, which you have' % repository, BY_ITSELF, '') for part, repository in automatic]
    rows += [(part, 'Nothing to do', HAVE, '') for part in present]
    count = len(new) + len(automatic)
    if count == 1:
        return card('%s needs one more add-on' % name, '%s cannot work without it. It comes from a place you have not added yet.' % name,
                    ['Install both', 'Not now'], rows, TRUST, letter=name)
    body = ('One is added by itself. The other comes from a place you have not added yet.' if len(new) == 1 and len(automatic) == 1
            else 'Some are added by themselves. The others come from places you have not added yet.' if automatic
            else 'They come from places you have not added yet.')
    return card('%s needs %d more add-ons' % (name, count), body, ['Install all', 'Not now'], rows, TRUST, letter=name)


def working(step, names):
    """Screen 3. step counts from 1; names: what is installed, in order, the asked add-on last."""
    rows = [(n, '', '', 'done' if i < step - 1 else 'now' if i == step - 1 else 'next') for i, n in enumerate(names)]
    verb = 'Installing' if step == len(names) else 'Adding'
    out = card('%s %s' % (verb, names[step - 1]), '', ['Stop'], rows, letter=names[-1])
    out['step'] = 'STEP %d OF %d' % (step, len(names))
    out['pct'] = int(round((step - 0.5) * 10.0 / len(names))) * 10
    return out


def done(name, added, can_open):
    """Screen 4."""
    body = ('%s %s added too, so %s can work.' % (' and '.join(added), 'was' if len(added) == 1 else 'were', name)) if added else 'It is installed.'
    return card('%s is ready' % name, body, ['Open', 'Done'] if can_open else ['Done'], tile='ok')


def restart(name, had=False):
    """Kodi reads an add-on's own words only when its own installer puts it in, or when it starts: after our zip install its menus have no names until a restart."""
    return card('%s is %s' % (name, 'updated' if had else 'installed'), 'Restart Kodi once so its names show.', ['Restart now', 'Later'], tile='ok')


def restart_busy(playing):
    return card('A film is playing' if playing else 'A download is running', 'Restarting stops it.', ['Keep it running', 'Restart anyway'], tile='ok')


def not_found(name, part, site=''):
    """Screen 5."""
    where = 'Get it from %s, save the zip file on this PC, then choose it here.' % site if site else 'Save its zip file on this PC, then choose it here.'
    return card('%s needs %s' % (name, part), 'We could not find it in any of your repositories. %s' % where, ['Choose the file', 'Close'],
                foot='%s After you choose it, the %s install carries on by itself.' % (NOTHING, name), letter=name)


def no_internet(name, added=(), had=False):
    body = '%s We tried twice. Check the connection, then try again.' % not_done(name, had)
    return card('No internet connection', body, ['Try again', 'Close'], foot=kept_line(added, name, had), tile='wifi')


def no_space(name, need_mb, free_mb, drive, added=()):
    return card('Not enough space on %s' % drive, '%s needs %d MB and %s has %d MB free. Free up at least %d MB, then try again.'
                % (name, need_mb, drive, free_mb, max(1, need_mb - free_mb)), ['Try again', 'Close'], foot=kept_line(added, name), tile='drive')


def other_kodi(name, added=(), asked='', have=''):
    """asked: the version of the Kodi part the add-on wants; have: this Kodi's. "older" or "newer" only when the two show it."""
    number = lambda v: [int(n) for n in v.split('.')] if v and all(n.isdigit() for n in v.split('.')) else []
    want, this = number(asked), number(have)
    which = 'another' if not (want and this) or want == this else 'a newer' if want > this else 'an older'
    which = 'an older version of Kodi' if which == 'an older' else '%s version of Kodi' % which
    return card('%s is not made for this Kodi' % name, 'It was made for %s and may not work with this one. There is nothing to fix on your side.' % which,
                ['Close'], foot=kept_line(added, name), tile='boxoff')


def not_windows(name, added=()):
    return card('This add-on is not for Windows', 'Its makers built it for another system, so it cannot run on this PC. There is nothing to fix on your side.',
                ['Close'], foot=kept_line(added, name), tile='screen')


def damaged(name='', added=()):
    return card('This file cannot be used', 'It is damaged, or it is not an add-on zip file. Choose another file.', ['Choose another file', 'Close'],
                foot=kept_line(added, name or 'It'), tile='filex')


def zips_off():
    return card('Installing from a file is off', 'Add-ons from a file have not been checked by Kodi. Only install ones from people you trust.', ['Cancel', 'Turn on'],
                foot='You can turn it off again in System settings, under Add-ons.', tile='lock')


def stopped(name, added=(), had=False):
    return card('Installation stopped', not_done(name, had), ['Install again', 'Close'], foot=kept_line(added, name, had), tile='stop')


def failed(name, added=(), had=False):
    body = ('%s Kodi did not say why. You can try again.' % not_done(name, True)) if had else 'Kodi did not say why. You can try again.'
    return card('%s did not %s' % (name, 'update' if had else 'install'), body, ['Try again', 'Close'], foot=kept_line(added, name, had), tile='warn')


def update_failed(name):
    return card('%s did not update' % name, '%s was not updated. You still have the version you had.' % name, ['Close'], tile='warn')


def too_old(name, part):
    return card('%s did not install' % name, 'It needs a newer version of %s. Update %s, then try again.' % (part, part), ['Close'], foot=NOTHING, tile='warn')


def also_needs(name, part, added=(), older=False):
    body = ('It needs a newer version of %s.' % part) if older else 'It also needs %s, which is not in any of your repositories. Install %s first, then try again.' % (part, part)
    return card('%s did not install' % name, body, ['Close'], foot=kept_line(added, name), tile='warn')


def earlier_kept(name):
    return card('%s did not install' % name, 'The version you had could not be put back. Restart Kodi, then install %s again.' % name,
                ['Close'], foot='Your settings for it were not touched.', tile='warn')

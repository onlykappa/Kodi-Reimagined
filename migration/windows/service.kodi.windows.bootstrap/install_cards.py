"""The words of the install help cards, exactly as the board has them (addon-windows-07-install-help-mockups.html, screens 1 to 6). Pure; install_card.py draws
what these return: {title, body, rows: [(name, line, tag, mark)], buttons: [label, ...], focus, foot}. mark: '' | 'done' | 'now' | 'next' (screen 3). Python 3.8."""

from shared import t

# The tag on a row stays English here: the card page compares it, and shows its own translated words.
NEW_PLACE, BY_ITSELF, HAVE = 'New place', 'Added by itself', 'Installed'
MAX_ROWS = 4


def joined(names):
    return (' %s ' % t('and')).join(names)


def card(title, body, buttons, rows=(), foot='', focus=0, tile='addon', letter=''):
    """tile: what stands at the top ('addon': the add-on's own picture, or its first letter; else a key of install_card.TILES)."""
    return {'title': title, 'body': body, 'buttons': list(buttons), 'rows': list(rows)[:MAX_ROWS], 'foot': foot, 'focus': focus, 'tile': tile, 'letter': letter[:1]}


def not_done(name, had):
    """What did not happen; an update leaves the person with what they had."""
    return (t('%s was not updated. You still have the version you had.') if had else t('%s was not installed.')) % name


def kept_line(added, name, had=False):
    """'Nothing was changed.' only when that is true; else what was kept."""
    if not added:
        return t('Nothing was changed.')
    if len(added) == 1:
        words = t('%s was added. %s was not updated.') if had else t('%s was added. %s was not installed.')
    else:
        words = t('%s were added. %s was not updated.') if had else t('%s were added. %s was not installed.')
    return words % (joined(added), name)


def needs(name, new, automatic=(), present=()):
    """Screens 1 and 2. new: [(part, site)] from places not added yet; automatic: [(part, repository)] from the person's own; present: [part] already there."""
    trust = t('Nothing is installed until you choose. Only add things from people you trust.')
    rows = [(part, t('From %s') % site, NEW_PLACE, '') for part, site in new]
    rows += [(part, t('From %s, which you have') % repository, BY_ITSELF, '') for part, repository in automatic]
    rows += [(part, t('Nothing to do'), HAVE, '') for part in present]
    count = len(new) + len(automatic)
    if count == 1:
        return card(t('%s needs one more add-on') % name, t('%s cannot work without it. It comes from a place you have not added yet.') % name,
                    [t('Install both'), t('Not now')], rows, trust, letter=name)
    body = (t('One is added by itself. The other comes from a place you have not added yet.') if len(new) == 1 and len(automatic) == 1
            else t('Some are added by themselves. The others come from places you have not added yet.') if automatic
            else t('They come from places you have not added yet.'))
    return card(t('%s needs %d more add-ons') % (name, count), body, [t('Install all'), t('Not now')], rows, trust, letter=name)


def working(step, names):
    """Screen 3. step counts from 1; names: what is installed, in order, the asked add-on last."""
    rows = [(n, '', '', 'done' if i < step - 1 else 'now' if i == step - 1 else 'next') for i, n in enumerate(names)]
    title = (t('Installing %s') if step == len(names) else t('Adding %s')) % names[step - 1]
    out = card(title, '', [t('Stop')], rows, letter=names[-1])
    out['step'] = t('STEP %d OF %d') % (step, len(names))
    out['pct'] = int(round((step - 0.5) * 10.0 / len(names))) * 10
    return out


def done(name, added, can_open):
    """Screen 4."""
    if not added:
        body = t('It is installed.')
    else:
        body = (t('%s was added too, so %s can work.') if len(added) == 1 else t('%s were added too, so %s can work.')) % (joined(added), name)
    return card(t('%s is ready') % name, body, [t('Open'), t('Done')] if can_open else [t('Done')], tile='ok')


def restart(name, had=False):
    """Kodi reads an add-on's own words only when its own installer puts it in, or when it starts: after our zip install its menus have no names until a restart."""
    return card((t('%s is updated') if had else t('%s is installed')) % name, t('Restart Kodi once so its names show.'), [t('Restart now'), t('Later')], tile='ok')


def restart_busy(playing):
    return card(t('A film is playing') if playing else t('A download is running'), t('Restarting stops it.'), [t('Keep it running'), t('Restart anyway')], tile='ok')


def not_found(name, part, site=''):
    """Screen 5."""
    where = t('Get it from %s, save the zip file on this PC, then choose it here.') % site if site else t('Save its zip file on this PC, then choose it here.')
    return card(t('%s needs %s') % (name, part), '%s %s' % (t('We could not find it in any of your repositories.'), where), [t('Choose the file'), t('Close')],
                foot='%s %s' % (t('Nothing was changed.'), t('After you choose it, the %s install carries on by itself.') % name), letter=name)


def no_internet(name, added=(), had=False):
    body = '%s %s' % (not_done(name, had), t('We tried twice. Check the connection, then try again.'))
    return card(t('No internet connection'), body, [t('Try again'), t('Close')], foot=kept_line(added, name, had), tile='wifi')


def no_space(name, need_mb, free_mb, drive, added=()):
    return card(t('Not enough space on %s') % drive, t('%s needs %d MB and %s has %d MB free. Free up at least %d MB, then try again.')
                % (name, need_mb, drive, free_mb, max(1, need_mb - free_mb)), [t('Try again'), t('Close')], foot=kept_line(added, name), tile='drive')


def other_kodi(name, added=(), asked='', have=''):
    """asked: the version of the Kodi part the add-on wants; have: this Kodi's. "older" or "newer" only when the two show it."""
    number = lambda v: [int(n) for n in v.split('.')] if v and all(n.isdigit() for n in v.split('.')) else []
    want, this = number(asked), number(have)
    if not (want and this) or want == this:
        body = t('It was made for another version of Kodi and may not work with this one. There is nothing to fix on your side.')
    elif want > this:
        body = t('It was made for a newer version of Kodi and may not work with this one. There is nothing to fix on your side.')
    else:
        body = t('It was made for an older version of Kodi and may not work with this one. There is nothing to fix on your side.')
    return card(t('%s is not made for this Kodi') % name, body, [t('Close')], foot=kept_line(added, name), tile='boxoff')


def not_windows(name, added=()):
    return card(t('This add-on is not for Windows'), t('Its makers built it for another system, so it cannot run on this PC. There is nothing to fix on your side.'),
                [t('Close')], foot=kept_line(added, name), tile='screen')


def damaged(name='', added=()):
    return card(t('This file cannot be used'), t('It is damaged, or it is not an add-on zip file. Choose another file.'), [t('Choose another file'), t('Close')],
                foot=kept_line(added, name or t('It')), tile='filex')


def zips_off():
    return card(t('Installing from a file is off'), t('Add-ons from a file have not been checked by Kodi. Only install ones from people you trust.'), [t('Cancel'), t('Turn on')],
                foot=t('You can turn it off again in System settings, under Add-ons.'), tile='lock')


def stopped(name, added=(), had=False):
    return card(t('Installation stopped'), not_done(name, had), [t('Install again'), t('Close')], foot=kept_line(added, name, had), tile='stop')


def failed(name, added=(), had=False):
    body = '%s %s' % (not_done(name, True), t('Kodi did not say why. You can try again.')) if had else t('Kodi did not say why. You can try again.')
    return card((t('%s did not update') if had else t('%s did not install')) % name, body, [t('Try again'), t('Close')], foot=kept_line(added, name, had), tile='warn')


def update_failed(name):
    return card(t('%s did not update') % name, t('%s was not updated. You still have the version you had.') % name, [t('Close')], tile='warn')


def too_old(name, part):
    return card(t('%s did not install') % name, t('It needs a newer version of %s. Update %s, then try again.') % (part, part), [t('Close')], foot=t('Nothing was changed.'), tile='warn')


def also_needs(name, part, added=(), older=False):
    body = (t('It needs a newer version of %s.') % part) if older else t('It also needs %s, which is not in any of your repositories. Install %s first, then try again.') % (part, part)
    return card(t('%s did not install') % name, body, [t('Close')], foot=kept_line(added, name), tile='warn')


def earlier_kept(name):
    return card(t('%s did not install') % name, t('The version you had could not be put back. Restart Kodi, then install %s again.') % name,
                [t('Close')], foot=t('Your settings for it were not touched.'), tile='warn')

"""Which streaming service the app uses when AllDebrid and TorBox are both signed in (DEC-103, owner-approved mockup docs/design/debrid-choice-mockups.html).

Two pill switches on the Accounts page: one on greys the other out, both off means peer-to-peer. There is no automatic backup. The choice is one word in a small file in the app's profile ('debrid', 'torbox' or 'off'); nothing here knows Kodi except
the profile folder lookup, so host tests pass a folder. No folder (a host test that names none) means no choice and every signed-in service stays in the pool."""
import os
import tempfile
from reimagined_words import t

NAME = 'debrid_use.json'
ALLDEBRID, TORBOX, OFF = 'debrid', 'torbox', 'off'
REALDEBRID, PREMIUMIZE = 'realdebrid', 'premiumize'      # Version 1.1: signed in and chosen, streams through them are step 5b
VALUES = (ALLDEBRID, TORBOX, OFF, REALDEBRID, PREMIUMIZE)
DEFAULT = ALLDEBRID          # until the person flips a pill: AllDebrid on, TorBox greyed (what the page shows)


def path(profile=None):
    if profile is None:
        try:
            import xbmcvfs
            profile = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/')
        except Exception:
            return ''
    return os.path.join(str(profile), NAME)


def read(profile=None):
    """The saved choice, or DEFAULT when nothing readable is saved. '' only when there is no profile folder at all."""
    where = path(profile)
    if not where:
        return ''
    try:
        with open(where, 'r', encoding='utf-8') as handle:
            text = handle.read().strip()
    except OSError:
        return DEFAULT
    return text if text in VALUES else DEFAULT


def write(value, profile=None):
    """Save one of VALUES. Returns True when saved."""
    where = path(profile)
    if not where or value not in VALUES:
        return False
    try:
        os.makedirs(os.path.dirname(where), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(where), prefix='.use-')
        try:
            with os.fdopen(fd, 'w', encoding='utf-8') as handle:
                handle.write(value)
            os.replace(tmp, where)
            __import__('p2p_switch').show_download(profile)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise
        return True
    except OSError:
        return False


def names(found, profile=None):
    """The service names (Service.name) that may be used now: the one that is switched on, none when all are off (then Kodi uses no debrid, as V1 does without one). With
    no choice saved the first signed in is used. No profile folder (a host test that names none): every signed-in service stays in the pool."""
    every = [s.name for s in found]
    use = read(profile)
    if not every or not use:
        return every
    if use == OFF:
        return []
    if use in every:
        return [use]
    return every[:1]      # the saved service is not signed in (it was signed out): the first one signed in, as the Debrid services page shows it


def apply(found, profile=None):
    allowed = names(found, profile)
    return [s for s in found if s.name in allowed]


def after_tap(tapped, signed, choice):
    """The choice after a pill is tapped. `tapped` and `signed` use 'debrid' / 'torbox'. A greyed pill (the other one is on) does nothing."""
    if len(signed) < 2 or tapped not in signed:
        return choice
    if choice == tapped:
        return OFF
    if choice == OFF:
        return tapped
    return choice


def rows(signed, choice):
    """What the Accounts page shows for each signed-in streaming service: {name: {'pill': '' | 'on' | 'off' | 'dim', 'sub': text}}. With one service there is no pill."""
    label = {ALLDEBRID: 'AllDebrid', TORBOX: 'TorBox'}
    if len(signed) < 2:
        return {n: {'pill': '', 'sub': t('In use')} for n in signed}
    out = {}
    for n in signed:
        other = label.get([m for m in signed if m != n][0], t('the other'))
        if choice == n:
            out[n] = {'pill': 'on', 'sub': t('Signed in · in use')}
        elif choice == OFF:
            out[n] = {'pill': 'off', 'sub': t('Signed in · off')}
        else:
            out[n] = {'pill': 'dim', 'sub': t('Turn %s off to use') % other}
    return out


def note(signed, choice):
    """(text, kind) for the line under the Streaming card; kind 'ok' is green, 'grey' grey."""
    label = {ALLDEBRID: 'AllDebrid', TORBOX: 'TorBox'}
    if not signed:
        return t('Streams use peers. Downloads need a service.'), 'grey'
    if len(signed) < 2:
        return t('✓ Streams and downloads use %s') % label[signed[0]], 'ok'
    if choice == OFF:
        return t('Streams use peers. Downloads need a service.'), 'grey'
    return t('✓ Streams and downloads use %s') % label.get(choice, t('a service')), 'ok'

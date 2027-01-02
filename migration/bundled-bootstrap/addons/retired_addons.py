"""(YouTube itself is back since 2026-12-28, packed for the trailers: it is left alone, only its old variant goes.)
The Loop, The Crew, Umbrella and YouTube are retired (owner, 2026-12-06: "we can uninstall them", "lets get umbrella gone"): nothing in the app reads, installs, patches or hides them any more.
Umbrella was never in the IPA (a phone had it installed on its own); our own pipeline plays everything now. Before it goes, the AllDebrid and TorBox keys it holds are saved in the
app's own profile (`safe` below), and its TMDb Helper player entries are removed so "How would you like to watch?" no longer offers it.
A phone that still has them installed gets them removed once (owner, 2026-12-06: "we can uninstall them"): each is switched off, its folder in the add-ons
directory and its saved data are deleted, and Kodi is asked to rescan. The IPA no longer carries them, so a fresh install never has them. The step is
recorded by a marker file in the app's profile folder, so it never runs twice. `disable_once` (switch off only, its own marker) stays for the tests and as the
gentler step. Pure Python; the caller gives the JSON-RPC function, the folders and the rescan.
"""
import os
import shutil
from xml.etree import ElementTree

MARKER = 'retired_addons.done'
RETIRED = ('plugin.video.the-loop', 'plugin.video.looptv', 'plugin.video.loopguide', 'plugin.video.jetproxy', 'plugin.video.thecrew', 'plugin.video.umbrella',
           'plugin.video.youtube', 'plugin.video.youtube.fusion')      # YouTube (owner, 2026-12-08: "remove youtube"): not in the IPA; a phone that still has it ran its service at every start and logged a connect error on iOS
REMOVED_MARKER = 'retired_addons.removed3'      # the first step (Loop, Crew) used '.removed'; Umbrella, then YouTube joined it, so the step runs once more
# TMDb Helper's player files for Umbrella (profile addon_data/plugin.video.themoviedb.helper/<folder>/<file>).
PLAYER_FILES = (('players', 'ios.umbrella.json'), ('players', 'deck.umbrella.json'), ('reconfigured_players', 'autogen.plugin.video.umbrella.json'))
# Their helpers and repositories go with them. NOT listed: script.module.jetextractors (Sports code still imports its link model), elementum.
LEFTOVERS = ('repository.loop', 'script.loop.sportshub', 'script.module.thecrew', 'script.thecrew.artwork', 'repository.thecrew', 'repository.umbrella', 'repository.umbrellaplug.github.io', 'script.module.cocoscrapers', 'repository.cocoscrapers')


def windows():
    return os.name == 'nt'


# The phones have no P2P (Sir, 2026-12-27, Version 1.5): the engine add-on, its search add-on and their repository go once from a phone that has them. Videos already
# downloaded with them sit in the app's Downloads folders, not in these, and stay. Windows keeps all three.
PHONE_P2P = ('plugin.video.elementum', 'script.elementum.burst', 'repository.elementumorg')
PHONE_MARKER = 'phone_p2p.removed'


def remove_p2p_once(rpc, folder, log, addons_dir, data_dir, rescan=lambda: None, translate=lambda path: path):
    """-> 'removed', 'waiting' (something could not go yet: tried again at the next start), 'already done' or 'skipped' (Windows, or no folder to keep the marker in).
    Only the three names above are touched, and a data folder with a video anywhere in it is kept whole."""
    if __import__('p2p_switch').windows() or not folder or not addons_dir:
        return 'skipped'
    marker = os.path.join(str(folder), PHONE_MARKER)
    if os.path.exists(marker):
        return 'already done'
    import engine_leftovers
    for addon in PHONE_P2P:      # off at once, also when their folders have to wait
        if os.path.isdir(os.path.join(str(addons_dir), addon)):
            try:
                rpc('Addons.SetAddonEnabled', {'addonid': addon, 'enabled': False})
            except Exception:
                pass
    if data_dir and not engine_leftovers.save(folder, data_dir, translate):      # first: where the finished videos are is only in the engine's settings
        log('P2P add-ons: waiting (the download folders could not be saved)')
        return 'waiting'
    gone, held = [], []
    for addon in PHONE_P2P:
        target = os.path.join(str(addons_dir), addon)
        if os.path.isdir(target):
            try:
                if engine_leftovers.has_video(target):
                    raise OSError('a video is inside')
                shutil.rmtree(target)
                gone.append(addon)
            except OSError:
                held.append(addon)
                continue
        saved = os.path.join(str(data_dir), addon) if data_dir else ''
        if saved and os.path.isdir(saved) and not engine_leftovers.has_video(saved):
            shutil.rmtree(saved, ignore_errors=True)
    if data_dir:      # the TMDb Helper player an older build copied for the engine
        try:
            os.remove(os.path.join(str(data_dir), 'plugin.video.themoviedb.helper', 'players', 'ios.elementum.json'))
        except OSError:
            pass
    if gone:
        try:
            rescan()
        except Exception:
            pass
    if held:
        log('P2P add-ons: removed %d, %d could not go yet' % (len(gone), len(held)))
        return 'waiting'
    os.makedirs(str(folder), exist_ok=True)
    with open(marker, 'w', encoding='utf-8') as handle:
        handle.write('done\n')
    log('P2P add-ons: removed %d from this phone' % len(gone))
    return 'removed'


# Version 1.5 (Sir, 2026-12-28): the phone app no longer carries what Windows dropped. The app's own copies go with the update; a copy in the writable add-ons folder (the app
# put POV there, and Kodi's updater can have put newer ones) goes once. Saved settings stay, as on Windows, and so does anything another add-on there still needs.
PHONE_DROPPED = ('plugin.video.jacktook', 'script.jacktook.radar', 'script.module.magneto', 'script.module.routing', 'plugin.video.pov', 'plugin.video.otaku', 'plugin.video.prism',
                 'context.prism', 'context.otaku', 'script.embuary.helper', 'script.embuary.info', 'skin.arctic.zephyr.mod')
DROPPED_MARKER = 'phone_dropped.removed'


def _needs(folder):
    try:
        root = ElementTree.parse(os.path.join(folder, 'addon.xml')).getroot()
    except (OSError, ElementTree.ParseError):
        return set()
    return {i.get('addon') for i in root.findall('requires/import') if i.get('optional') != 'true'}


def remove_dropped_once(rpc, folder, log, addons_dir, rescan=lambda: None, leave_skin=lambda: False):
    """-> 'removed', 'waiting' (something could not go yet: tried again at the next start), 'already done' or 'skipped' (Windows, or no folder to keep the marker in)."""
    if __import__('p2p_switch').windows() or not folder or not addons_dir:
        return 'skipped'
    marker = os.path.join(str(folder), DROPPED_MARKER)
    if os.path.exists(marker):
        return 'already done'
    root = str(addons_dir)
    present = [n for n in PHONE_DROPPED if os.path.isdir(os.path.join(root, n))]
    others = os.listdir(root) if os.path.isdir(root) else []
    keep = set()
    try:      # a skin that is on is never deleted under Kodi: leave_skin() puts ours on first, else it goes at a later start
        skin = (rpc('Settings.GetSettingValue', {'setting': 'lookandfeel.skin'}) or {}).get('value')
    except Exception:
        skin = None
    if not skin and any(n.startswith('skin.') for n in present):      # it could be the one that is on: nothing is touched until Kodi says
        log('dropped add-ons: waiting (the skin in use could not be read)')
        return 'waiting'
    worn = skin in present and not leave_skin()
    if worn:
        keep.add(skin)
    for name in others:      # what a person's own add-on needs stays, and what that in turn needs
        if name not in PHONE_DROPPED:
            keep |= _needs(os.path.join(root, name))
    while True:
        more = set().union(*[_needs(os.path.join(root, n)) for n in keep & set(present)]) - keep
        if not more:
            break
        keep |= more
    gone, held = [], []
    for addon in present:
        if addon in keep:
            continue
        try:
            rpc('Addons.SetAddonEnabled', {'addonid': addon, 'enabled': False})
        except Exception:
            pass
        try:
            shutil.rmtree(os.path.join(root, addon))
            gone.append(addon)
        except OSError:
            held.append(addon)
    if gone:
        try:
            rescan()
        except Exception:
            pass
    if held or worn:
        log('dropped add-ons: removed %d, %d could not go yet' % (len(gone), len(held)))
        return 'waiting'
    os.makedirs(str(folder), exist_ok=True)
    with open(marker, 'w', encoding='utf-8') as handle:
        handle.write('done\n')
    log('dropped add-ons: removed %d from this phone' % len(gone))
    return 'removed'


# Sir, 2026-12-28 ("we can remove that then aswell"): the three old add-on sources go too. Nothing needs them: the app's parts come in the package and update without them.
PHONE_REPOS = ('repository.cocoscrapers', 'repository.jurialmunkey', 'repository.loop')
REPOS_MARKER = 'phone_repos.removed'      # its own marker: it runs on a phone where the earlier clean-ups already did


def remove_repos_once(rpc, folder, log, addons_dir, data_dir, rescan=lambda: None):
    """-> 'removed', 'waiting' (one could not go yet: tried again at the next start), 'already done' or 'skipped' (Windows, or no folder to keep the marker in).
    Only the three names above are touched."""
    if __import__('p2p_switch').windows() or not folder or not addons_dir:
        return 'skipped'
    marker = os.path.join(str(folder), REPOS_MARKER)
    if os.path.exists(marker):
        return 'already done'
    gone, held = [], []
    for addon in PHONE_REPOS:
        target = os.path.join(str(addons_dir), addon)
        if os.path.isdir(target):
            try:
                rpc('Addons.SetAddonEnabled', {'addonid': addon, 'enabled': False})
            except Exception:
                pass
            try:
                shutil.rmtree(target)
                gone.append(addon)
            except OSError:
                held.append(addon)
                continue
        saved = os.path.join(str(data_dir), addon) if data_dir else ''
        if saved and os.path.isdir(saved):
            shutil.rmtree(saved, ignore_errors=True)
    if gone:
        try:
            rescan()
        except Exception:
            pass
    if held:
        log('old add-on sources: removed %d, %d could not go yet' % (len(gone), len(held)))
        return 'waiting'
    os.makedirs(str(folder), exist_ok=True)
    with open(marker, 'w', encoding='utf-8') as handle:
        handle.write('done\n')
    log('old add-on sources: removed %d from this phone' % len(gone))
    return 'removed'


def disable_once(rpc, folder, log):
    """-> 'done' (switched off the ones that were on), 'already done', or 'skipped' (no profile folder)."""
    folder = str(folder or '')
    if not folder:
        return 'skipped'
    marker = os.path.join(folder, MARKER)
    if os.path.exists(marker):
        return 'already done'
    off = []
    for addon in RETIRED:
        try:
            info = rpc('Addons.GetAddonDetails', {'addonid': addon, 'properties': ['enabled']})
            if (info.get('addon') or {}).get('enabled') and rpc('Addons.SetAddonEnabled', {'addonid': addon, 'enabled': False}) == 'OK':
                off.append(addon)
        except Exception:
            continue
    os.makedirs(folder, exist_ok=True)
    with open(marker, 'w', encoding='utf-8') as handle:
        handle.write('done\n')
    log('retired add-ons: switched off %d (%s)' % (len(off), ', '.join(a.split('.')[-1] for a in off) or 'none was on'))
    return 'done'


def remove_once(rpc, folder, log, addons_dir, data_dir, rescan=lambda: None, safe=None):
    """-> 'removed' (the add-ons found were switched off and deleted), 'already done', 'skipped' (no folder to keep the marker in) or 'waiting' (`safe()` said the keys Umbrella holds are not
    saved in the app yet: nothing is touched and the step runs again next launch).
    Only folders named in RETIRED and LEFTOVERS are touched; a name is never built from anything but those constants."""
    folder = str(folder or '')
    if not folder or not addons_dir:
        return 'skipped'
    marker = os.path.join(folder, REMOVED_MARKER)
    if os.path.exists(marker):
        return 'already done'
    if safe is not None:
        try:
            ok = bool(safe())
        except Exception:
            ok = False
        if not ok:
            log('retired add-ons: waiting (the account keys are not saved in the app yet)')
            return 'waiting'
    gone = []
    for addon in RETIRED + LEFTOVERS:
        if addon == 'plugin.video.youtube':      # every app brings it for the trailers (Sir: Windows 2026-12-23, the phones 2026-12-28)
            continue
        target = os.path.join(str(addons_dir), addon)
        if not os.path.isdir(target):
            continue
        try:
            rpc('Addons.SetAddonEnabled', {'addonid': addon, 'enabled': False})
        except Exception:
            pass
        try:
            shutil.rmtree(target)
            gone.append(addon)
        except OSError:
            continue
        saved = os.path.join(str(data_dir), addon) if data_dir else ''
        if saved and os.path.isdir(saved):
            shutil.rmtree(saved, ignore_errors=True)
    for sub, name in PLAYER_FILES:       # the players Umbrella added to TMDb Helper
        player = os.path.join(str(data_dir), 'plugin.video.themoviedb.helper', sub, name) if data_dir else ''
        if player and os.path.isfile(player):
            try:
                os.remove(player)
                gone.append(name)
            except OSError:
                pass
    if gone:
        try:
            rescan()
        except Exception:
            pass
    os.makedirs(folder, exist_ok=True)
    with open(marker, 'w', encoding='utf-8') as handle:
        handle.write('done\n')
    log('retired add-ons: removed %d (%s)' % (len(gone), ', '.join(a.split('.')[-1] for a in gone) or 'none was installed'))
    return 'removed'

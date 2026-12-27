"""The Loop, The Crew, Umbrella and YouTube are retired (owner, 2026-12-06: "we can uninstall them", "lets get umbrella gone"): nothing in the app reads, installs, patches or hides them any more.
Umbrella was never in the IPA (a phone had it installed on its own); our own pipeline plays everything now. Before it goes, the AllDebrid and TorBox keys it holds are saved in the
app's own profile (`safe` below), and its TMDb Helper player entries are removed so "How would you like to watch?" no longer offers it.
A phone that still has them installed gets them removed once (owner, 2026-12-06: "we can uninstall them"): each is switched off, its folder in the add-ons
directory and its saved data are deleted, and Kodi is asked to rescan. The IPA no longer carries them, so a fresh install never has them. The step is
recorded by a marker file in the app's profile folder, so it never runs twice. `disable_once` (switch off only, its own marker) stays for the tests and as the
gentler step. Pure Python; the caller gives the JSON-RPC function, the folders and the rescan.
"""
import os
import shutil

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
        if addon == 'plugin.video.youtube' and windows():      # Windows brings it for the trailers (Sir, 2026-12-23)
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

"""Write the first-open rows and heroes into the Windows package's profile, so the very first launch shows them without waiting for anything.

The phone's own first open was slow too (a minute of skeletons) until the lists were shipped inside the app and copied in by the service (ios_cache.seed). The Windows
service did that at first launch, behind a cover, after a skin rebuild: hero at 10 s, rows at 14 s on the PC (owner: "this needs to be instant"). Here the same copies are
written at package time, with the skin flags that tell the rows to read them, so Kodi's first frame already has them. Uses the shared `portrait` and `ios_cache` unchanged.

Not a snapshot of a profile: only public TMDb lists from `listings.json` (make_row_seeds.py), the row definitions the add-on ships, and the skin's own settings."""
import importlib.util
import json
import re
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIN = 'skin.arctic.fuse.3'
WATCH = 'plugin.video.kodi.ios.watch'
FUTURE = 400 * 86400      # the copies are dated ahead, so whenever the app is installed they still read as usable, and the service treats them as due for a refresh at once

# On/off names our Python asks Kodi for that the seed does not have. Kodi 21.3 makes an unknown one the moment it is asked for and starts its save timer from the asking thread, without a
# lock: when the main thread sets a skin setting at the same time Kodi can close itself (12 of 171 first starts on iPhone simulators, 2027-01-01). A missing one reads as off, so writing
# "false" changes nothing else. Here and not in the seed: navigation.sync_skin_preferences puts every name of the seed back to the seed's value while the set-up runs, and Startup.xml has
# switched the first two on by then. test_windows_prebake.py finds a name that is missing here.
ASKED = ('Portrait.FirstCover', 'Portrait.FuseStartupDone', 'Portrait.HasLive', 'Portrait.TabOff.movies', 'Portrait.TabOff.tv', 'Portrait.TabOff.live', 'Portrait.TabOff.sports',
         'Stream.OwnDownloads', 'Stream.AutoQuality', 'Stream.NoSeasonKeep', 'Stream.NoAutoNext', 'Stream.NoSkipIntro', 'ios_osd_continue',
         'KodiIOS.Info.NoStarring', 'KodiIOS.Info.NoCrew', 'KodiIOS.Info.Recommendations', 'KodiIOS.Info.NoVideos')


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, str(path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def hero_paths():
    return _load('win_service_prebake', ROOT / 'migration/windows/service.kodi.windows.bootstrap/service.py').TMDB_HERO


def with_unaired(seeds):
    """The shared row loader adds `hide_unaired=true` to a row's path (portrait.released_only), so the shipped lists (made without it) never matched a row and only the heroes were
    seeded: on the PC the hero showed at 10 s and the rows at 14 s. The same list is offered under both spellings."""
    out = dict(seeds)
    for url, items in seeds.items():
        out.setdefault(url + ('&' if '?' in url else '?') + 'hide_unaired=true', items)
    return out


def prebake(install, profile, now=time.time):
    """Returns {'rows': n, 'heroes': n, 'flags': n} or None when the package has no row definitions or lists to copy."""
    install, profile = Path(install), Path(profile)
    shared = install / 'addons/service.kodi.ios.bootstrap'
    seed = shared / 'seed'
    watch = install / 'addons' / WATCH
    settings_seed = seed / 'addon_data' / SKIN / 'settings.xml'
    if not (settings_seed.is_file() and (watch / 'resources/seeds/listings.json').is_file()):
        return None
    sys.path.insert(0, str(shared / 'resources/lib'))
    try:
        portrait = _load('win_portrait_prebake', shared / 'resources/lib/portrait.py')
    finally:
        sys.path.pop(0)
    cache = _load('win_ios_cache_prebake', watch / 'resources/lib/ios_cache.py')
    heroes = hero_paths()
    lists = cache.targets(*portrait.cache_lists(seed, lambda spotlight: heroes[str(spotlight)], lambda tab: ''))
    seeds = with_unaired(cache.load_seeds(str(watch)))
    store = cache.Store(str(profile / 'addon_data' / WATCH / 'listings'))
    stamp = now() + FUTURE
    flags, asked = {}, list(ASKED)
    for key, url in lists:
        items = seeds.get(cache.unpaged(url))
        if not items or not store.write(key, url, items[:cache.LIMIT], stamp):
            if not key.startswith('hero.'):
                asked.append(cache.FLAG + key)             # a row without a copy: its mark is asked for all the same
            continue
        flags[cache.FLAG + key] = ('string', cache.unpaged(url)) if key.startswith('hero.') else ('bool', 'true')
    for hub, path in heroes.items():                       # the hero lists the skin asks for are TMDb's, not the seed's library playlists
        flags['HomeSwitcher.%s.Spotlight.Path' % hub] = ('string', path)
    # Portrait.FuseStartupDone stays off here (owner, 2026-12-12: Home and its rows showed for 10 s before the sign-up sheet): a first launch keeps the skin's own cover over Home
    # from the first frame, the service opens the first-run sheet at once and takes the cover off behind it, so the rows are ready when the sheet is closed.
    tree = ET.parse(str(settings_seed))
    root = tree.getroot()
    by_id = {node.get('id', '').lower(): node for node in root.findall('setting')}
    for ident, (kind, value) in flags.items():
        node = by_id.get(ident.lower())
        if node is None:
            node = ET.SubElement(root, 'setting')
            by_id[ident.lower()] = node
        node.set('id', ident)
        node.set('type', kind)
        node.text = value
    for ident in asked:
        if ident.lower() not in by_id:
            by_id[ident.lower()] = node = ET.SubElement(root, 'setting', id=ident, type='bool')
            node.text = 'false'
    target = profile / 'addon_data' / SKIN / 'settings.xml'
    target.parent.mkdir(parents=True, exist_ok=True)
    ET.indent(tree) if hasattr(ET, 'indent') else None
    tree.write(str(target), encoding='utf-8')
    return {'rows': sum(1 for k in flags if k.startswith(cache.FLAG) and not k.startswith(cache.FLAG + 'hero.')),
            'heroes': sum(1 for k in flags if k.startswith(cache.FLAG + 'hero.')), 'flags': len(flags)}

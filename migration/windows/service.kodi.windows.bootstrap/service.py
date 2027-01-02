"""Windows-only initialization; compatible with Kodi's embedded Python 3.8."""
import re
import hashlib
import json
import os
import time
from pathlib import Path
import xml.etree.ElementTree as ET
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from shared import t

def _indent(tree, space='  ', level=0):
    """ElementTree.indent (Python 3.9+), the same algorithm, for Kodi's Python 3.8: the shared skin patcher (navigation.py) calls ET.indent."""
    if isinstance(tree, ET.ElementTree):
        tree = tree.getroot()
    if level < 0:
        raise ValueError('Initial indentation level must be >= 0, got %d' % level)
    if not len(tree):
        return
    indentations = ['\n' + level * space]

    def children(elem, depth):
        child_depth = depth + 1
        try:
            pad = indentations[child_depth]
        except IndexError:
            pad = indentations[depth] + space
            indentations.append(pad)
        if not elem.text or not elem.text.strip():
            elem.text = pad
        for child in elem:
            if len(child):
                children(child, child_depth)
            if not child.tail or not child.tail.strip():
                child.tail = pad
        if not child.tail.strip():
            child.tail = indentations[depth]
    children(tree, 0)


if not hasattr(ET, 'indent'):
    ET.indent = _indent

ID = 'service.kodi.windows.bootstrap'
CODE = ('.exe', '.dll', '.pyd', '.py')   # files whose bytes must match the package; everything else may be rewritten at run time


def atomic(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix('.tmp')
    temp.write_text(json.dumps(value, sort_keys=True), encoding='utf-8')
    # WIN-151: on Windows os.replace raises PermissionError while another thread or a scanner has the old file open for a moment (the set-up
    # status worker reads startup.json at the same time). The hold lasts milliseconds, so try again a few times before giving up.
    for attempt in range(8):
        try:
            os.replace(str(temp), str(path))
            return
        except PermissionError:
            if attempt == 7:raise
            time.sleep(0.05 * (attempt + 1))


def needs_full_check(profile):
    """True when this launch has to read the whole package (a fresh install, an upgrade, or a set-up that never finished): the receipt has no list of
    files already checked. That launch shows the Getting ready screen; later ones are quick and show nothing."""
    receipt = Path(profile) / 'addon_data' / ID / 'startup.json'
    try:old = json.loads(receipt.read_text(encoding='utf-8'))
    except (OSError, ValueError):return True
    if not isinstance(old, dict):old = {}      # null or a list is valid JSON too: read as nothing recorded
    return old.get('initialization') != 'completed' or not old.get('verified')


def initialize(root, profile, enabled, hash_files=True, rest=None):
    """Validate installed assets every launch, independently of onboarding/accounts."""
    root, profile = Path(root), Path(profile)
    receipt = profile / 'addon_data' / ID / 'startup.json'
    try:old = json.loads(receipt.read_text(encoding='utf-8')) if receipt.exists() else {}
    except ValueError:old = {}
    if not isinstance(old, dict):old = {}      # null or a list in the file: set-up used to end in "Setup could not finish" at every start
    state = {'schema': 1, 'initialization': 'in_progress',
             'installation': 'upgrade' if old else 'fresh',
             'onboarding': old.get('onboarding', 'pending')}
    atomic(receipt, state)
    try:
        manifest = json.loads((root / 'windows-manifest.json').read_text(encoding='utf-8'))
        changed = []
        # Hashing the whole package (about 430 MB) on every launch took 2.5 minutes on the owner's PC (log d9cd5e61: win_check 16:27:47, "initialization
        # completed" 16:30:17), and Home stayed empty all that time. A file whose size and modified time are what they were when it last matched is
        # not read again; the first launch after an install still checks everything. ISSUE-WIN-21.
        known = old.get('verified', {}) if old.get('revision') == manifest['revision'] else {}
        verified = {}
        listing = {}     # folder -> {name: (is_symlink, is_file, size, mtime_ns)}: one directory listing per folder instead of three calls per file
        def entry(path):
            folder = path.parent
            if folder not in listing:
                found = {}
                try:
                    with os.scandir(str(folder)) as scan:
                        for item in scan:
                            try:
                                info = item.stat(follow_symlinks=False)
                                found[item.name.lower()] = (item.is_symlink(), item.is_file(follow_symlinks=False), info.st_size, info.st_mtime_ns)
                            except OSError:pass
                except OSError:pass
                listing[folder] = found
            return listing[folder].get(path.name.lower())   # Windows names ignore case, as the per-file calls did
        for name, expected in manifest['files'].items():
            relative = Path(name)
            if relative.is_absolute() or '..' in relative.parts or '\\' in name or ':' in name:
                raise ValueError('Unsafe package path')
            path = root / relative
            seen = entry(path)
            if seen is None or seen[0] or not seen[1]:raise ValueError('Missing package file')
            stamp = [seen[2], seen[3]]
            if known.get(name) == stamp:
                verified[name] = stamp
                continue
            if not hash_files:continue          # start-up only looks that every file is there; `verify_later` reads the bytes once Home is up
            if rest is not None and rest():raise RuntimeError('Kodi is closing')      # a page is opening: it goes first (give_way.py)
            if hashlib.sha256(path.read_bytes()).hexdigest() == expected:
                verified[name] = stamp
            else:
                # Program code must be exactly what was installed. Data files (skin XML, images, settings) are rewritten while the app runs (the skin
                # variables generator rewrites its includes when a page opens), so a changed one is noted and the app starts; it used to stop start-up
                # with "Setup could not finish" and leave the first-open cover on (no hero, no rows). ISSUE-WIN-17.
                if relative.suffix.lower() in CODE:raise ValueError('Package integrity failure')
                changed.append(name)
        missing = [addon for addon in manifest['addons'] if not enabled(addon)]
        if missing:raise RuntimeError('Required add-on unavailable')
        state.update(initialization='completed', revision=manifest['revision'], verified=verified)
        if changed:state['data_files_changed'] = len(changed);state['first_changed'] = changed[:10]
        # Onboarding has a separate owner; initialization never marks it complete.
        state['onboarding'] = old.get('onboarding', 'pending')
        atomic(receipt, state)
        return state
    except Exception as error:
        state.update(initialization='failed', error_type=type(error).__name__,
                     onboarding=old.get('onboarding', 'pending'))
        atomic(receipt, state)
        raise


def where(error):
    """WIN-151: the last frames of an error as 'file:line function', so a log line says where it came from (no paths, no values)."""
    import traceback
    return ' at ' + ' < '.join('%s:%d %s' % (Path(f.filename).name, f.lineno, f.name) for f in traceback.extract_tb(error.__traceback__)[-3:][::-1])


def verify_later(xbmc, monitor, root, profile, delay=60):
    """Reading every file of the package (about 25 s on the first launch of an install, 71 s on the PC's older build) used to stand in front of Home. Start-up now
    only checks that each file is there, and this reads the bytes after Home has been up for `delay` seconds, as the old check did: a changed program file is
    logged and the receipt says failed, so the next launch checks in front and stops. The owner wants the first launch to show rows and hero at once."""
    try:
        if monitor.waitForAbort(delay):return
        initialize(root, profile, lambda addon: xbmc.getCondVisibility('System.HasAddon(%s)' % addon), rest=getattr(monitor, 'rest', None))
        xbmc.log('Kodi Windows package check finished (in the background)', xbmc.LOGINFO)
    except Exception as error:
        xbmc.log('Kodi Windows package check failed: ' + type(error).__name__ + where(error), xbmc.LOGERROR)


FILL = 'Portrait.Fill'      # = ui/home.py FILL


def finish_startup(xbmc, xbmcgui, root, profile):
    """The shared start-up page (Startup.xml) puts the first-open cover up and waits for set-up to take it off. The phone's own service
    does that; Windows does not run it, so without this the cover would stay. Home's rows get their source the moment it goes, and Kodi only gives a list a new source while its row
    is processed: FILL keeps the empty rows processed for three seconds (ui/home.py, wanted), else those without a preview strip stay empty until Home is opened again."""
    try:
        if xbmc.getCondVisibility('Skin.HasSetting(Portrait.FirstCover)'):
            xbmc.executebuiltin('SetProperty(%s,1,home)' % FILL)
            xbmc.executebuiltin('AlarmClock(wdfill,ClearProperty(%s,home),00:03,silent)' % FILL)
        xbmc.executebuiltin('Skin.Reset(Portrait.FirstCover)')
        if xbmcgui.Window(10000).getProperty('Portrait.Tab') == 'cover':xbmc.executebuiltin('ClearProperty(Portrait.Tab,home)')
    except Exception as error:
        xbmc.log('Kodi Windows cover not cleared: ' + type(error).__name__, xbmc.LOGWARNING)


PARENT_SETTING = re.compile(r'<setting id="filelists\.showparentdiritems"[^>]*>\s*(true|false)\s*</setting>')


def saved_parent_rows(profile):
    """The ".." rows setting as Kodi last saved it in guisettings.xml: True, False, or None when there is no saved value."""
    try:
        found = PARENT_SETTING.search((Path(profile) / 'guisettings.xml').read_text(encoding='utf-8', errors='replace'))
        return None if found is None else found.group(1) == 'true'
    except OSError:
        return None


def hide_parent_rows(xbmc, profile):
    """No ".." rows in lists, so a library list or a show page opens on its first real item (the phone's start-up does the same; the owner can turn them back on in
    Settings and they are not hidden again). Build #197, fresh: the first start set it and wrote its marker, but Kodi saves settings only on a clean exit and that first
    run crashed, so ".." stayed and every show page read ".." as its show (no title, the season list in place of the episodes). It is now set again on each start until
    guisettings.xml has it saved off; only then is it done for good."""
    marker = Path(profile) / 'addon_data' / ID / 'parent_rows.json'
    try:
        if marker.exists():
            try:
                done = json.loads(marker.read_text(encoding='utf-8')).get('confirmed')
            except ValueError:
                done = False
            if done:
                return False
            if saved_parent_rows(profile) is False:
                atomic(marker, {'schema': 2, 'confirmed': True})
                return False
        xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Settings.SetSettingValue',
                                        'params': {'setting': 'filelists.showparentdiritems', 'value': False}}))
        atomic(marker, {'schema': 2, 'confirmed': False})
        return True
    except Exception as error:
        xbmc.log('Kodi Windows parent rows not hidden: ' + type(error).__name__, xbmc.LOGWARNING)
        return False


def add_players(xbmc, root, profile):
    try:
        import sys
        shared = root / 'addons/service.kodi.ios.bootstrap'
        sys.path.insert(0, str(shared / 'resources/lib'))
        import bootstrap
        for name in bootstrap.install_players(shared, profile, lambda addon: xbmc.getCondVisibility('System.HasAddon(%s)' % addon)):
            xbmc.log('Kodi Windows: TMDb Helper player ' + name + ' added', xbmc.LOGINFO)
    except Exception as error:
        xbmc.log('Kodi Windows players not added: ' + type(error).__name__, xbmc.LOGWARNING)


TMDB_HERO = {'home': 'plugin://plugin.video.themoviedb.helper/?info=trending_week&tmdb_type=movie',
             '1101': 'plugin://plugin.video.themoviedb.helper/?info=discover&tmdb_type=tv&sort_by=popularity.desc',
             '1102': 'plugin://plugin.video.themoviedb.helper/?info=discover&tmdb_type=movie&sort_by=popularity.desc'}   # as scripts/portrait_rig.py


def seed_skin(xbmc, root, profile, log):
    """Once per profile: the skin's own settings (the hero lists' paths, the switches Home's rows depend on), as the phone's service applies them at its first
    start (navigation.sync_skin_preferences, then phone_defaults for the TMDb hero). The Windows package never carried them into the PC's profile: the rig did
    (portrait_rig.prepare copies them), the PC did not, so Home had no hero and no rows. Owner log dffb9f9e (2026-12-10): 'hero': False, 'row': False.
    Only values the skin does not hold yet are set, so nothing the owner changed is ever overwritten, and it is done once (a marker file)."""
    marker = Path(profile) / 'addon_data' / ID / 'skin_seed.json'
    if marker.exists():return False
    import sys
    shared = Path(root) / 'addons/service.kodi.ios.bootstrap'
    seed = shared / 'seed'
    if not (seed / 'addon_data/skin.arctic.fuse.3/settings.xml').is_file():
        log('Kodi Windows skin seed: not in the package');return False
    for folder in (shared / 'resources/lib', shared):
        if str(folder) not in sys.path:sys.path.insert(0, str(folder))
    import navigation
    def api(method, params):
        return json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': method, 'params': params})))
    def invoke(command):xbmc.executebuiltin(command, True)
    def read(ident, is_bool):
        return xbmc.getCondVisibility('Skin.HasSetting(' + ident + ')') if is_bool else xbmc.getInfoLabel('Skin.String(' + ident + ')')
    count = navigation.sync_skin_preferences(seed, api, invoke, read)
    # The hero reads HomeSwitcher.<hub>.Spotlight.Path with the hub in the skin's own spelling (home, 1101, 1102). The seed holds a library playlist there
    # (empty on a new profile, so no hero), and navigation.phone_defaults edits 'Home' with a capital H, which Kodi treats as a different setting (rig, 2026-12-11:
    # the path stayed RandomMovies.xsp). So the TMDb lists are set under the skin's spelling, only where a library path still is.
    changed = []
    for hub, path in TMDB_HERO.items():
        key = 'HomeSwitcher.%s.Spotlight.Path' % hub
        current = xbmc.getInfoLabel('Skin.String(' + key + ')')
        if not current or current.startswith(('special://skin/extras/playlists/', 'videodb://')):
            invoke('Skin.SetString(%s,%s)' % (key, path));changed.append(hub)
    atomic(marker, {'schema': 1, 'settings': count, 'tmdb_spotlights': changed})
    log('Kodi Windows skin seed: %s settings, TMDb hero on %s' % (count, ','.join(changed) or 'none'))
    return True


def default_own_downloads(xbmc, profile, log):
    """Version 1.1, once per profile: "Download with the app itself" (Stream.OwnDownloads) is ON on the PC, so the approved Where downloads go route governs the Download button (it was
    off by default and the Download button then ignored the route: beta 5 live test, 2026-12-23). A marker file keeps it to once, so a person who turns it off afterwards keeps that."""
    marker = Path(profile) / 'addon_data' / ID / 'own_downloads_default.json'
    if marker.exists():return False
    if not xbmc.getCondVisibility('Skin.HasSetting(Stream.OwnDownloads)'):
        xbmc.executebuiltin('Skin.SetBool(Stream.OwnDownloads)', True)
    atomic(marker, {'schema': 1, 'own_downloads': True})
    log('Kodi Windows: Download with the app itself is on by default')
    return True


def no_version_check(xbmc, profile, log):
    """Kodi's own version check off, as on the phone (Sir, 2026-12-26): its add-on asks kodi.tv for a newer Kodi and offers that. Once per profile, so a person who turns it on keeps it on."""
    marker = Path(profile) / 'addon_data' / ID / 'version_check.json'
    if marker.exists():return False
    answer = json.loads(xbmc.executeJSONRPC(json.dumps({'jsonrpc': '2.0', 'id': 1, 'method': 'Addons.SetAddonEnabled',
                                                        'params': {'addonid': 'service.xbmc.versioncheck', 'enabled': False}})))
    if answer.get('result') != 'OK':
        log('Kodi Windows: the version check could not be switched off; tried again next time')
        return False
    atomic(marker, {'schema': 1, 'off': True})
    log("Kodi Windows: Kodi's own version check is off")
    return True


def share_build(root, log):
    """Diagnostics (shared bootstrap) read build.json beside THEIR add-on; the Windows build.json sits beside ours, so every log said build "unknown", commit "unknown"
    (tester, package #82). The same file is put beside the shared add-on, only when it differs."""
    try:
        ours = Path(root) / 'addons' / ID / 'build.json'
        theirs = Path(root) / 'addons' / 'service.kodi.ios.bootstrap' / 'build.json'
        if not ours.is_file() or not theirs.parent.is_dir():return False
        data = ours.read_bytes()
        try:
            info = json.loads(data.decode('utf-8'))
            log('Installed build: %s | commit: %s' % (info.get('build', 'unknown'), info.get('commit', 'unknown')))   # tester, package #85: no such line was in the log
        except ValueError:pass
        if theirs.is_file() and theirs.read_bytes() == data:return False
        theirs.write_bytes(data)
        log('Kodi Windows build.json shared with the diagnostics')
        return True
    except OSError as error:
        log('Kodi Windows build.json not shared: ' + type(error).__name__)
        return False


def settle(xbmc, xbmcgui, root, profile, monitor, screen, first_run=False, ready=None):
    """After set-up: players, then the loader's real waits (Home's first rows), then the cover comes off whatever happened."""
    log = lambda text: xbmc.log(text, xbmc.LOGINFO)
    try:
        import startup_loader
        startup_loader.stage(screen, 'win_addons', log)
        share_build(root, log)
        hide_parent_rows(xbmc, profile)
        try:
            seed_skin(xbmc, root, profile, log)
        except Exception as error:   # without it Home is empty, but set-up must still finish
            xbmc.log('Kodi Windows skin seed failed: ' + type(error).__name__ + ' ' + str(error)[:120], xbmc.LOGWARNING)
        try:
            default_own_downloads(xbmc, profile, log)
        except Exception as error:
            xbmc.log('Kodi Windows own-downloads default failed: ' + type(error).__name__ + ' ' + str(error)[:120], xbmc.LOGWARNING)
        try:
            no_version_check(xbmc, profile, log)
        except Exception as error:
            xbmc.log('Kodi Windows: version check not switched off: ' + type(error).__name__, xbmc.LOGWARNING)
        try:   # Kodi lists this folder on every start; missing, it logs two errors (owner log e681ee55)
            (Path(profile) / 'media' / 'local_media_root_04').mkdir(parents=True, exist_ok=True)
        except Exception:pass
        make_helper_folders(profile)
        seed_nodes(root, profile, log)
        trim_helper_menu(xbmc, root, profile, log)
        start_listing_cache(xbmc, xbmcgui, monitor, root, profile)
        add_players(xbmc, root, profile)
        # Home's hero and every row take their source from a skin variable that is EMPTY while Portrait.FirstCover is set (portrait.py: nothing is asked
        # for while the cover is up). The wait below is for those rows to have items, so the setting has to come off first; it used to come off after
        # the wait, which could only end by running out its 90 + 40 seconds, and the first-run page waited behind that. Rig (real hubs): 0 items with the
        # setting on, 21 within seconds with it off. ISSUE-WIN-21.
        if first_run:   # PC build 88: Home flashed empty twice before the sheet (the skin reload of the includes build, then rows held back by the cover). Build the includes now, behind the cover, then let the rows load; the sheet opens after this and the loader screen stays until it is closed.
            build_skin_includes(xbmc, root, profile, monitor, log)
        finish_startup(xbmc, xbmcgui, root, profile)
        if screen is not None and not first_run:     # no cover on a pre-seeded first launch: the rows are already there, nothing to wait behind
            startup_loader.load_rows(xbmc, monitor, screen, log)
            startup_loader.finish(screen, log)
    except Exception as error:
        xbmc.log('Kodi Windows loader failed: ' + type(error).__name__, xbmc.LOGWARNING)
    finally:
        finish_startup(xbmc, xbmcgui, root, profile)
        if ready is not None:ready.set()
    start_search_watch(xbmc, xbmcgui, monitor, root, profile)
    start_library_watch(xbmc, monitor, root, profile)
    import threading

    def missed(what, error):
        """Each part starts on its own: one that fails takes nothing else with it (2026-12-23: one wrong module stopped everything after it)."""
        step = error.__traceback__
        while step is not None and step.tb_next is not None:
            step = step.tb_next
        where = '%s line %d' % (os.path.basename(step.tb_frame.f_code.co_filename), step.tb_lineno) if step else '?'
        xbmc.log('Kodi Windows start-up: %s not started: %s at %s' % (what, type(error).__name__, where), xbmc.LOGWARNING)
    gentle = calm = monitor
    try:
        import trail
        import give_way
        calm = give_way.Scroll(monitor)                                # these watchers ask Kodi nothing while a page scrolls
        gentle = give_way.Monitor(calm, xbmcgui.Window(10000))         # the warm-ups below step aside while a page is opening too
        threading.Thread(target=trail.run, args=(xbmc, calm, log), name='kodi-windows-trail', daemon=True).start()
        import pointer_nudge
        threading.Thread(target=pointer_nudge.run, args=(xbmc, calm, log), name='kodi-windows-pointer-nudge', daemon=True).start()
        if os.name == 'nt':
            import input_feel
            input_feel.run(xbmc, monitor, log)   # gentler trackpad wheel, touch swipes scroll the pages
        import card_focus
        threading.Thread(target=card_focus.run, args=(xbmc, calm, log), name='kodi-windows-card-focus', daemon=True).start()   # a card under the loading spinner gets its keys
        import back_guard
        threading.Thread(target=back_guard.run, args=(xbmc, monitor, log), name='kodi-windows-back-guard', daemon=True).start()   # B: Back never lands on the TMDb Helper root menu
        import held_back
        import xbmcgui
        threading.Thread(target=held_back.run, args=(xbmc, xbmcgui, monitor, log), name='kodi-windows-held-back', daemon=True).start()   # Back during a load waits for the list: cancelling it crashes Kodi
    except Exception as error:
        missed('the page helpers', error)
    try:
        import addon_browse
        threading.Thread(target=addon_browse.run, args=(xbmc, monitor, log), name='kodi-windows-addon-pages', daemon=True).start()   # pages inside outside add-ons
        import addon_meta
        threading.Thread(target=addon_meta.run, args=(xbmc, xbmcgui, monitor, log, Path(profile) / 'addon_data' / ID), name='kodi-windows-addon-titles', daemon=True).start()   # TMDb fills what an outside add-on leaves out
    except Exception as error:
        missed('the add-on page helpers', error)
    try:
        import store_top
        import addon_icons
        icons = addon_icons.Pictures(xbmc, os.path.join(str(profile), 'addon_data', ID, 'addon_icons'), __import__('xbmcvfs').translatePath, log)
        import windows_updates
        updates = windows_updates.Watch(xbmc, xbmcgui.Window(10000), __import__('xbmcvfs').listdir,
                                      lambda n: xbmcgui.Dialog().notification(__import__('shared').t('Add-ons'), windows_updates.words(n), 'special://skin/extras/icons/arrows-rotate.png', 5000), log)
        threading.Thread(target=store_top.run, args=(xbmc, monitor, log, icons, updates), name='kodi-windows-store-top', daemon=True).start()   # the Add-ons browser opens each folder at its first row
    except Exception as error:
        missed('the add-on store helpers', error)
    try:
        import episode_start
        threading.Thread(target=episode_start.run, args=(xbmc, monitor, log), name='kodi-windows-episode-start', daemon=True).start()   # D: the list opens on the first unwatched episode
        import tab_rows
        threading.Thread(target=tab_rows.run, args=(xbmc, monitor, log), name='kodi-windows-tab-rows', daemon=True).start()   # Movies and TV rows load in the background, not with the stop refresh
        import tab_art
        import xbmcvfs as _vfs
        threading.Thread(target=tab_art.run, args=(xbmc, _vfs, gentle, os.path.join(str(root), 'addons', SKIN, '1080i'), str(profile), log),
                         name='kodi-windows-tab-pictures', daemon=True).start()   # and their pictures go in the picture cache once Home is quiet (fresh profile: no slow first Movies / TV page)
    except Exception as error:
        missed('the list helpers', error)
    try:
        import pvr_guard
        threading.Thread(target=pvr_guard.run, args=(xbmc, calm, log), name='kodi-windows-pvr-guard', daemon=True).start()   # F: no stock PVR box
    except Exception as error:
        missed('the live TV guard', error)
    try:
        import sports_answer
        threading.Thread(target=sports_answer.run, args=(xbmc, xbmcgui, gentle, root, log), name='kodi-windows-sports-answer', daemon=True).start()   # the Sports pages' ESPN answer is saved within the first minute
        import sports_prefetch
        threading.Thread(target=sports_prefetch.run, args=(xbmc, xbmcgui, gentle, root, log), name='kodi-windows-sports-prefetch', daemon=True).start()   # live games' sources are found before the page is opened
    except Exception as error:
        missed('the sports warm-ups', error)
    try:
        import provider_autocheck
        threading.Thread(target=provider_autocheck.run, args=(xbmc, xbmcgui, monitor, root, str(profile / 'addon_data' / 'service.kodi.ios.bootstrap'), log),
                         name='kodi-windows-provider-check', daemon=True).start()   # once after a new install or an update, gently (Sir 2026-12-27)
    except Exception as error:
        missed('the provider check', error)
    try:
        import airplay_prewarm
        import xbmcvfs

        def prewarm_maker(source):
            import playontv_ui
            return playontv_ui._converter(source, source, time.monotonic(), background=True)
        def live_remux_on():
            import airplay_stream
            return airplay_stream.enabled(xbmcvfs.translatePath('special://profile/addon_data/service.kodi.windows.bootstrap/'))
        threading.Thread(target=airplay_prewarm.run, args=(xbmc, None, gentle, log, prewarm_maker), kwargs={'skip': live_remux_on}, name='kodi-windows-airplay-prewarm', daemon=True).start()   # a streamed video the TV cannot play as it is is made TV-friendly in the background, so Play on TV is near instant
        import airplay_client

        def warm_airplay():
            if gentle.waitForAbort(40):      # after the start-up work, so the first Home is not slowed
                return
            import os as _os
            airplay_client.warm(_os.path.dirname(_os.path.abspath(__file__)), lambda text: log('Kodi Windows play on TV: ' + text))
        threading.Thread(target=warm_airplay, name='kodi-windows-airplay-warm', daemon=True).start()
    except Exception as error:
        missed(t('Play on TV warm-ups'), error)
    try:
        import gpu_probe
        threading.Thread(target=gpu_probe.run, args=(xbmc, gentle, log), name='kodi-windows-gpu-probe', daemon=True).start()   # does the card decode AV1: the ranking's codec rule
    except Exception as error:
        missed('the graphics check', error)
    try:
        import show_warm
        import importlib.util
        spec = importlib.util.spec_from_file_location('showcache_forget', os.path.join(str(root), 'addons', 'plugin.video.themoviedb.helper', 'resources', 'showcache.py'))
        forgetting = importlib.util.module_from_spec(spec)
        base = os.path.join(str(profile), 'addon_data', 'plugin.video.themoviedb.helper', 'showcache')
        try:
            spec.loader.exec_module(forgetting)
            threading.Thread(target=show_warm.idle_refresh, args=(xbmc, gentle, forgetting.refresh_pending, log), name='kodi-windows-show-cache-refresh', daemon=True).start()
            threading.Thread(target=show_warm.watch_stop, args=(xbmc, monitor, base, forgetting.forget_episodes, log), name='kodi-windows-show-listings', daemon=True).start()
        except Exception as error:
            log('Kodi Windows show listings: watcher not started (%s)' % type(error).__name__)
        threading.Thread(target=show_warm.focus_warm, args=(xbmc, gentle, str(profile), lambda path: (json.loads(xbmc.executeJSONRPC(json.dumps({
            'jsonrpc': '2.0', 'id': 1, 'method': 'Files.GetDirectory', 'params': {'directory': path, 'media': 'video', 'properties': ['season', 'episode'], 'limits': {'start': 0, 'end': 60}}}))).get('result') or {}).get('files') or [],
            log), name='kodi-windows-show-focus-warm', daemon=True).start()   # WIN-155
        threading.Thread(target=show_warm.connection_warm, args=(xbmc, gentle, lambda path: xbmc.executeJSONRPC(json.dumps({
            'jsonrpc': '2.0', 'id': 1, 'method': 'Files.GetDirectory', 'params': {'directory': path, 'media': 'video'}})), log), name='kodi-windows-tmdb-warm', daemon=True).start()
        threading.Thread(target=show_warm.search_warm, args=(xbmc, gentle, str(profile), lambda path: (json.loads(xbmc.executeJSONRPC(json.dumps({
            'jsonrpc': '2.0', 'id': 1, 'method': 'Files.GetDirectory', 'params': {'directory': path, 'media': 'video', 'properties': ['season', 'episode'], 'limits': {'start': 0, 'end': 60}}}))).get('result') or {}).get('files') or [],
            log), name='kodi-windows-search-warm-watch', daemon=True).start()   # the first TV results of a search are warmed before they are tapped
    except Exception as error:
        missed('the page warm-ups', error)
    try:
        import xbmcvfs
        import players_dir
        players_dir.ensure(xbmcvfs.translatePath('special://home/'), log)   # E: no 'Error getting ...resources/players/' on every play
    except Exception as error:
        missed('the players folder', error)
    try:
        import windows_alerts
        threading.Thread(target=windows_alerts.run, args=(xbmc, xbmcvfs, monitor, root, log), name='kodi-windows-alerts', daemon=True).start()
    except Exception as error:
        missed('the alerts', error)
    try:
        import safe_update_win
        master = Path(xbmcvfs.translatePath('special://masterprofile/'))
        threading.Thread(target=safe_update_win.afterwards, args=(xbmc, xbmcgui, monitor, root, master), name='kodi-windows-after-update', daemon=True).start()
    except Exception as error:
        missed('what became of an update', error)
    try:
        import next_after
        next_after.start(xbmc, xbmcgui, root, log)   # the next episode by itself, with its cards: the shared service that does it on a phone is off here
    except Exception as error:
        missed('the next episode', error)
    try:
        import queued_box
        threading.Thread(target=queued_box.run, args=(xbmc, xbmcgui, monitor, log), name='kodi-windows-queued-box', daemon=True).start()
    except Exception as error:
        missed('the queued box', error)
    try:
        try:
            import buffer_win
            buffer_win.apply(xbmc, str(profile / 'addon_data/service.kodi.windows.bootstrap'), log)   # 96 MB at 10x, never over a choice the person made (Version 1.2)
        except Exception as error:
            log('[kodi-windows] buffering not set: %s' % type(error).__name__)
        try:
            import upscale_win
            upscale_win.apply(str(profile), log, str(Path(root) / 'addons/service.kodi.ios.bootstrap/resources/lib'))   # Version 1.2 board 12: no AI Upscale row on the PC, so upscaling is kept off
        except Exception as error:
            log('[kodi-windows] upscale not checked: %s' % type(error).__name__)
    except Exception as error:
        missed('the buffer and upscale settings', error)
    try:
        import precompile
        threading.Thread(target=precompile.run, args=(os.path.join(str(root), 'addons'), gentle.rest, log), kwargs={'marker': str(profile / 'addon_data/service.kodi.windows.bootstrap/precompile.json')}, name='kodi-windows-precompile', daemon=True).start()
    except Exception as error:
        missed('the compile step', error)
    start_home_watch(xbmc, monitor, xbmcgui)   # before welcome(): that page is modal and holds this thread until it is closed (owner log, 2026-12-11: nothing after it was logged)
    if not first_run:welcome(xbmc, xbmcgui, root, profile, monitor)   # a first run opens the sheet from early_welcome, once set-up is done
    # Fuse's generated views and shortcuts used to be built behind the cover at first launch (a skin reload). Now that nothing covers Home, it waits until the app has been up a while and
    # no video plays, so the first thing the owner sees is the rows.
    # The includes build reloads the skin: for a moment clicks do nothing and an open Search page loses its results (tester, package #82: header clicks ignored and results
    # vanishing at about 20 s). It waits until Home is the page on top with no dialog and no video, looking again every 10 s for up to 5 minutes.
    # PC log 2026-12-12 (15:07): the person opened a show before this ran (it waited for Home to be on top, and they were on Search and Settings), so Fuse built its views itself on
    # the show page, reloaded the skin under it, and the page came back as a bare folder ("TMDb Helper" with a ".." row, no season chips). So: first look after 6 s, then every 2 s; on
    # Home as before; but after 40 s on any window except a video or a dialog, because a reload on Search costs its results while a reload under a show page costs the page.
    if monitor is not None and not monitor.waitForAbort(6):
        log('Kodi Windows skin includes: waiting for a quiet moment to build the views')
        waited = 0
        while waited < 300:
            home = xbmc.getCondVisibility('Window.IsActive(home) + !Player.HasVideo + !System.HasActiveModalDialog')
            elsewhere = waited >= 40 and xbmc.getCondVisibility('!Player.HasVideo + !System.HasActiveModalDialog')
            if home or elsewhere:
                if not build_skin_includes(xbmc, root, profile, monitor, log):
                    log('Kodi Windows skin includes: nothing to build (already built for this skin and package)')
                break
            if monitor.waitForAbort(2):break
            waited += 2
    try:
        import startup_loader
        startup_loader.observe_rows(xbmc, monitor, lambda text: xbmc.log(text, xbmc.LOGINFO))   # last: only for the log, never in front of the first-run page
    except Exception as error:
        xbmc.log('Kodi Windows rows not counted: ' + type(error).__name__, xbmc.LOGWARNING)


SKIN = 'skin.arctic.fuse.3'
NODES = 'addon_data/script.skinvariables/nodes/skin.arctic.fuse.3'
NODES_REVISION = 'r1'    # bump to build the skin includes again (they now read the row definitions the profile holds)
_LISTING_CACHE = []


def seed_nodes(root, profile, log):
    """The row definitions (script.skinvariables node files: homewidgets, 1101widgets ...) the phone's set-up copies into its profile and the Windows service never did. The
    package ships them in the add-on's `seed` folder. Without them the phone's listing cache finds no rows to keep and Fuse's generated includes are built from nothing. Only files
    the profile does not have yet are copied, so a row list the owner edited stays. Returns the names copied."""
    try:
        source = Path(root) / 'addons/service.kodi.ios.bootstrap/seed' / NODES
        target = Path(profile) / NODES
        if not source.is_dir():return []
        target.mkdir(parents=True, exist_ok=True)
        copied = []
        for item in sorted(source.glob('*.json')):
            if not (target / item.name).exists():
                (target / item.name).write_bytes(item.read_bytes())
                copied.append(item.name)
        if copied:log('Kodi Windows row definitions: %d files copied into the profile' % len(copied))
        try:
            import sys
            lib = str(Path(root) / 'addons/service.kodi.ios.bootstrap/resources/lib')
            if lib not in sys.path:sys.path.insert(0, lib)
            import navigation
            if navigation.retire_rows(profile):log('Kodi Windows row definitions: the ready-made rows were brought up to date')
        except Exception as error:
            log('Kodi Windows row definitions not looked through: ' + type(error).__name__)
        return copied
    except Exception:
        return []


def start_listing_cache(xbmc, xbmcgui, monitor, root, profile):
    """One thread for the life of Kodi: the phone's listing cache (startup_loader.run_listing_cache)."""
    if _LISTING_CACHE:return None
    import threading
    log = lambda text: xbmc.log(text, xbmc.LOGINFO)
    def work():
        try:
            import startup_loader
            startup_loader.run_listing_cache(xbmc, xbmcgui, monitor, root, profile, log)
        except Exception as error:
            xbmc.log('Kodi Windows listing cache not started: ' + type(error).__name__, xbmc.LOGWARNING)
    try:
        thread = threading.Thread(target=work, name='kodi-windows-listing-cache', daemon=True)
        thread.start()
        _LISTING_CACHE.append(thread)
        return thread
    except Exception as error:
        xbmc.log('Kodi Windows listing cache thread failed: ' + type(error).__name__, xbmc.LOGWARNING)
INCLUDES_STAMP = 'skin_includes.json'
INCLUDES_MARK = 'kodi-includes-built.json'      # beside the skin's addon.xml


def _version(addon_xml):
    try:
        import xml.etree.ElementTree as ET
        return ET.parse(str(addon_xml)).getroot().get('version', '')
    except Exception:
        return ''


def build_skin_includes(xbmc, root, profile, monitor, log):
    """Build Fuse's generated view and shortcut includes once, hidden behind the Getting ready screen, as the phone's service does at set-up (shared `startup.generate`,
    used here, never edited). Without it Fuse builds them the first time a library window opens and reloads the whole skin to read them: a 5-8 s black screen when the
    owner first opened a show page (PC log 2026-12-11: MyVideoNav.xml loaded, the skin unloaded 1 s later; the log also says 'Error loading include file
    script-skinvariables-generator-includes-.xml' on every skin load, that missing file is one of the two outputs). Done once per skin and package version (a stamp file),
    then one ReloadSkin so the new includes are read now. Never raises: a failure is logged and set-up goes on."""
    try:
        if xbmc.getSkinDir() != SKIN:return False
        import sys
        skin = Path(root) / 'addons' / SKIN
        versions = {'skin': _version(skin / 'addon.xml'), 'package': _version(Path(root) / 'addons' / ID / 'addon.xml'), 'nodes': NODES_REVISION}
        stamp = Path(profile) / 'addon_data' / ID / INCLUDES_STAMP
        built = skin / INCLUDES_MARK      # goes when the skin folder is replaced: a kept profile alone must not say "built" (test copy, 2026-12-27)
        try:
            saved = json.loads(stamp.read_text(encoding='utf-8'))
            # The package may ship the generated files ready-made (scripts/windows_bake.py): a mark that says `baked`, and in a NEW profile a stamp that says it too. A profile that was
            # there before (an update from 1.4, or the same version put on again) has only its own stamp: the skin folder now holds the ready-made files, not that person's rows, so
            # the build runs once and writes its own stamp and mark.
            baked = built.is_file() and bool(json.loads(built.read_text(encoding='utf-8')).get('baked'))
            done = {key: value for key, value in saved.items() if key != 'baked'} == versions and built.is_file() and (not baked or bool(saved.get('baked')))
        except (OSError, ValueError, AttributeError):done = False
        if done and baked:      # accepted once: from now on the rows are this person's own, and the same package put on again must build them, not bring the ready-made ones
            atomic(stamp, versions)
            atomic(built, versions)
        if done:return False
        shared = Path(root) / 'addons/service.kodi.ios.bootstrap'
        for folder in (shared / 'resources/lib', shared):
            if str(folder) not in sys.path:sys.path.insert(0, str(folder))
        import startup as shared_startup
        began = time.monotonic()
        shared_startup.generate(skin, xbmc.getSkinDir, lambda command: xbmc.executebuiltin(command, True), monitor.waitForAbort,
                                xbmc.getInfoLabel('Skin.String(SkinVariables.SkinUser)'), lambda stage: None, 60,
                                xbmc.getInfoLabel('Skin.String(Shortcuts.RebuildDateTime)'))
        atomic(stamp, versions)
        atomic(built, versions)
        xbmc.executebuiltin('ReloadSkin()')
        monitor.waitForAbort(1)          # the reload starts a moment after the builtin returns
        for _ in range(48):              # then as soon as Home is back (a fixed 6 s sleep cost every first start; PC log 2026-12-11), at most 12 s
            if xbmc.getCondVisibility('Window.IsActive(home)') or monitor.waitForAbort(0.25):break
        log('Kodi Windows skin includes: views and shortcuts built in %.1f s, skin reloaded once' % (time.monotonic() - began))
        return True
    except Exception as error:
        xbmc.log('Kodi Windows skin includes not built: %s %s' % (type(error).__name__, str(error)[:120]), xbmc.LOGWARNING)
        return False


def trim_helper_menu(xbmc, root, profile, log):
    """The long-press / right-click menu with the phone's 11 entries instead of Kodi's stock 17 (owner, 2026-12-11: "I want it like iOS"). The extra rows (Browse lists,
    Trakt options, TMDb user options, Refresh details, Modify artwork, Add node) are TMDb Helper's own; the phone's service switches them off once, in TMDb Helper's settings
    (board 07, shared `bootstrap.tmdbhelper_context`, used here and never edited). The Windows service never did, so the PC menu had all 17. Once per profile (a marker), so one
    the owner turns back on in TMDb Helper stays on. Never raises; returns the settings turned off."""
    try:
        if not xbmc.getCondVisibility('System.HasAddon(plugin.video.themoviedb.helper)'):return []
        import sys
        import xbmcaddon
        shared = Path(root) / 'addons/service.kodi.ios.bootstrap'
        for folder in (shared / 'resources/lib', shared):
            if str(folder) not in sys.path:sys.path.insert(0, str(folder))
        import bootstrap
        helper = xbmcaddon.Addon('plugin.video.themoviedb.helper')
        off = bootstrap.tmdbhelper_context(Path(profile) / 'addon_data' / ID / 'tmdb-context-r1', helper.getSetting, helper.setSetting)
        if off:log('Kodi Windows TMDb Helper menu: removed ' + ', '.join(off))
        if bootstrap.tmdbhelper_trakt(Path(profile) / 'addon_data' / ID / 'tmdb-trakt-r1', helper.getSetting, helper.setSetting):log('Kodi Windows: Trakt stays the service of TMDb Helper')
        import xbmcgui
        xbmcgui.Window(10000).setProperty(bootstrap.TRAKT_LATER, 'True')
        return off
    except Exception as error:
        xbmc.log('Kodi Windows TMDb Helper menu not trimmed: %s %s' % (type(error).__name__, str(error)[:120]), xbmc.LOGWARNING)
        return []


HELPER_FOLDERS = ('log_tagger', 'log_library', 'timer_report', 'players', 'reconfigured_players')   # the last two: the player folders the Stream / Download card lists (PC, 2026-12-12). Empty is fine, TMDb Helper reads whatever *.json players are there.
# TMDb Helper lists these on a start; missing, Kodi logs a GetDirectory error for each (owner PC log, 2026-12-11 10:25)


def make_helper_folders(profile):
    """Create TMDb Helper's three empty data folders so Kodi stops logging an error for each. Never raises."""
    for name in HELPER_FOLDERS:
        try:(Path(profile) / 'addon_data' / 'plugin.video.themoviedb.helper' / name).mkdir(parents=True, exist_ok=True)
        except Exception:pass


_SEARCH_WATCH = []


def start_library_watch(xbmc, monitor, root, profile):
    """The Downloaded Movies and Shows pages fill their missing posters and refresh when a download finishes through the shared `library_watch.run`, which the phone's own service starts.
    Windows does not run that service, so nothing ever fetched an image (PC photo 2026-12-12: grey cards with titles for every downloaded movie, and no "Library artwork" line in the
    log). Started 20 s after launch on its own thread, as the phone does."""
    import threading

    def work():
        try:
            import sys
            import xbmcaddon
            import xbmcvfs
            if monitor.waitForAbort(20):
                return
            shared = Path(root) / 'addons/service.kodi.ios.bootstrap'
            for folder in (shared / 'resources/lib', shared):
                if str(folder) not in sys.path:sys.path.insert(0, str(folder))
            import library_watch
            xbmc.log('Kodi Windows library watch: started (posters of downloaded titles)', xbmc.LOGINFO)
            library_watch.run(xbmc, xbmcaddon, xbmcvfs, monitor, Path(profile))
        except Exception as error:
            xbmc.log('Kodi Windows library watch not started: %s %s' % (type(error).__name__, str(error)[:120]), xbmc.LOGWARNING)
    try:
        threading.Thread(target=work, name='kodi-windows-library-watch', daemon=True).start()
    except Exception as error:
        xbmc.log('Kodi Windows library watch thread failed: ' + type(error).__name__, xbmc.LOGWARNING)


def start_search_watch(xbmc, xbmcgui, monitor, root, profile):
    """One thread for the life of Kodi: the Search box's typed text becomes live results, and the genre photos load behind the tiles (startup_loader.watch_search)."""
    if _SEARCH_WATCH:return None
    import threading
    log = lambda text: xbmc.log(text, xbmc.LOGINFO)
    def work():
        try:
            import startup_loader
            startup_loader.watch_search(xbmc, xbmcgui, monitor, root, profile, log)
        except Exception as error:
            xbmc.log('Kodi Windows search watch not started: ' + type(error).__name__, xbmc.LOGWARNING)
    try:
        thread = threading.Thread(target=work, name='kodi-windows-search-watch', daemon=True)
        thread.start()
        _SEARCH_WATCH.append(thread)
        return thread
    except Exception as error:
        xbmc.log('Kodi Windows search watch thread failed: ' + type(error).__name__, xbmc.LOGWARNING)


def start_home_watch(xbmc, monitor, xbmcgui=None):
    """The rows probe and the Home watch run on their own thread. The first-run page is shown with doModal() and the service waits inside it, so when they ran
    after it (ISSUE-WIN-24) a log read while the page was open had neither. watch_home itself waits until Home is on top with no dialog."""
    import threading
    log = lambda text: xbmc.log(text, xbmc.LOGINFO)
    def work():
        try:
            import startup_loader
            # PC (round 5): the two probe reads of TMDb Helper at start-up competed with the rows filling in (first poster row 4 to 8 s later). They only feed the log, so they wait.
            def later():
                if monitor is None or not monitor.waitForAbort(45):
                    startup_loader.probe_rows(xbmc, log)
            threading.Thread(target=later, name='kodi-windows-rows-probe', daemon=True).start()
            if xbmcgui is not None:threading.Thread(target=startup_loader.watch_menu_slot, args=(xbmc, xbmcgui, monitor), name='kodi-windows-menu-slot', daemon=True).start()
            startup_loader.watch_home(xbmc, monitor, log)
        except Exception as error:
            xbmc.log('Kodi Windows home watch not started: ' + type(error).__name__, xbmc.LOGWARNING)
    try:
        thread = threading.Thread(target=work, name='kodi-windows-home-watch', daemon=True)
        thread.start()
        return thread
    except Exception as error:
        xbmc.log('Kodi Windows home watch thread failed: ' + type(error).__name__, xbmc.LOGWARNING)


def welcome(xbmc, xbmcgui, root, profile, monitor, early=False):
    """First open of a profile: the same first-run checklist page the phone shows (sign in to Drive and the other accounts, set up profiles).
    The phone's own service opens it; Windows does not run that service, so without this nothing ever asked for a sign-in (owner log d973bbb6:
    "no login screen, no master profile user"). pending() is True once per profile and the page records that it was shown."""
    try:
        import sys
        shared = root / 'addons/service.kodi.ios.bootstrap'
        for folder in (shared / 'resources/lib', shared):
            if str(folder) not in sys.path:sys.path.insert(0, str(folder))
        import onboarding_state
        folder = profile / 'addon_data/service.kodi.ios.bootstrap'
        if not onboarding_state.pending(folder):return
        for _ in range(0 if early else 60):   # wait for Home to be there (the page opens over it); the early call opens at once, over the skin's own cover
            if xbmc.getCondVisibility('Window.IsVisible(home)') and not xbmc.getCondVisibility('Window.IsVisible(DialogBusy.xml)'):break
            if monitor.waitForAbort(0.5):return
        xbmc.log('Kodi Windows startup: first-run checklist page', xbmc.LOGINFO)
        import onboarding
        onboarding.run()
    except Exception as error:
        xbmc.log('Kodi Windows first-run page not opened: ' + type(error).__name__, xbmc.LOGWARNING)


def first_run_pending(root, profile):
    """True when this profile has not seen the first-run sheet yet. Never raises."""
    try:
        import sys
        shared = root / 'addons/service.kodi.ios.bootstrap'
        for folder in (shared / 'resources/lib', shared):
            if str(folder) not in sys.path:sys.path.insert(0, str(folder))
        import onboarding_state
        return bool(onboarding_state.pending(profile / 'addon_data/service.kodi.ios.bootstrap'))
    except Exception:
        return False


def early_welcome(xbmc, xbmcgui, root, profile, monitor, ready=None, screen=None):
    """A first launch: the Getting ready screen stays up while set-up finishes (includes built, rows started behind it), then the first-run sheet opens, and only when
    it is closed does the screen go and Home show with its hero and rows loaded (PC build 88: an empty Home appeared before the sheet and the hero vanished after it)."""
    try:
        if ready is not None:
            for _ in range(600):
                if ready.wait(0.5) or monitor.abortRequested():break
        if screen is not None:   # PC build 90 log: the rows were never asked for while the sheet was up (a dialog on top), and the watch reloaded the skin 10 s after Skip. Same wait as every other launch: the rows start behind the Getting ready screen first.
            import startup_loader
            startup_loader.load_rows(xbmc, monitor, screen, lambda text: xbmc.log(text, xbmc.LOGINFO))
        welcome(xbmc, xbmcgui, root, profile, monitor, early=True)
    except Exception as error:
        xbmc.log('Kodi Windows early first-run page not opened: ' + type(error).__name__, xbmc.LOGWARNING)
    finally:
        try:
            import startup_loader
            log = lambda text: xbmc.log(text, xbmc.LOGINFO)
            if screen is not None and not monitor.abortRequested():
                # Owner 2026-12-22 (beta 5): "the loader should load, then Get started, then the sign-in sheet, then straight to Home, no other loader". The cover was put back up
                # after the sheet for a skin reload and a second rows wait (PC builds 94 and 125); that second cover is gone. Home is simply shown.
                if not xbmc.getCondVisibility('Window.IsActive(home)'):
                    xbmc.executebuiltin('ActivateWindow(home)')
                    monitor.waitForAbort(1)
                log('Kodi Windows first launch: Home shown straight after the first-run sheet, no second cover')
            startup_loader.finish(screen, log)
        except Exception:pass


def settled_later(xbmc, xbmcgui, monitor, seconds=10):
    """Home may say "Find something to watch" only after this: until then an empty hero is a hero still on its way."""
    if monitor is not None and not monitor.waitForAbort(seconds):
        xbmcgui.Window(10000).setProperty('KodiWindows.Settled', '1')


def started_well(xbmc, monitor, root, data, ready=None, seconds=10):
    """Set-up went through, Home (or the first-run sheet, ready) stands and Kodi still runs a little later: this build has started well. The installer of a safe update waits for this
    note, else it puts the old version back (scripts/windows_installer_safe.py). data is always the first profile's: the installer knows no other."""
    try:
        while not (xbmc.getCondVisibility('Window.IsVisible(home)') or ready is not None and ready.is_set()):
            if monitor.waitForAbort(0.5):return
        if monitor.waitForAbort(seconds):return
        import safe_update
        import updater
        build = updater.installed_build(root)
        if build and safe_update.started(str(data), build):
            xbmc.log('Kodi Windows: build %d has started well' % build, xbmc.LOGINFO)
    except Exception as error:
        xbmc.log('Kodi Windows start note not written: ' + type(error).__name__, xbmc.LOGWARNING)


def start_live(xbmc, monitor, root, profile, log):
    """The phone's service sets Live up a few seconds after launch (tabs_sync: the Live tab and Portrait.HasLive; live_ahead: the saved answer so the first opening draws at once). The PC runs
    only the workers of runtime.py, not that service, so neither ran and the Windows Home never showed Live although the free channels (Pluto, Plex, Samsung, Roku, Tubi, Xumo, the news
    streams and local stations) are in the shared code. Same two steps, same wait. Each failure is one log line, never a stop."""
    import sys
    if monitor.waitForAbort(8):
        return
    xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,tabs_sync)')
    log('Kodi Windows live: tab sync asked')
    if monitor.waitForAbort(4):
        return
    try:
        shared = Path(root) / 'addons/service.kodi.ios.bootstrap'
        for folder in (shared / 'resources/lib', shared):
            if str(folder) not in sys.path:
                sys.path.insert(0, str(folder))
        import live_view, live_tv, live_snapshot
        tvp = str(profile / 'addon_data/service.kodi.ios.bootstrap') + os.sep
        if not live_tv.sources(tvp):
            log('Kodi Windows live: no channel sources')
            return
        began = time.time()
        data = live_view.build(tvp, now=time.time(), tz_offset=(-time.timezone if not time.localtime().tm_isdst else -time.altzone), details=live_tv.tmdb_details(tvp), network=False)
        if live_snapshot.save(tvp, live_tv.load(tvp), data):
            log('Kodi Windows live: saved answer ready in %.1f s' % (time.time() - began))
    except Exception as error:
        log('Kodi Windows live: saved answer not made (%s)' % type(error).__name__)



def _home_network_card(xbmc, monitor):
    """Waits until Home is showing with no dialog for 20 s in a row (set-up and the first loading are over), then offers the learn-your-home-network card if it is due."""
    quiet = 0
    while quiet < 20:
        if monitor.waitForAbort(1):
            return
        quiet = quiet + 1 if xbmc.getCondVisibility('Window.IsActive(home) + !System.HasModalDialog + !Player.HasMedia') else 0
    try:
        import peer_window
        import vpn_flow
        vpn_flow.first_start(vpn_flow.profile(), peer_window.info)
    except Exception as error:
        xbmc.log('Kodi Windows VPN card: ' + type(error).__name__, xbmc.LOGWARNING)


def shut_engine(xbmc, xbmcgui, root, monitor, watch=True):
    """Elementum's engine kept shut (engine_net.py): first thing at every start, and again when kept_addons.py turned Elementum on."""
    try:   # also before its daemon starts: the engine is shut (no DHT, LSD, UPnP, NAT-PMP, nothing but 127.0.0.1, no torrent resumed) until the torrent question has passed (Sir, 2026-12-23)
        if xbmc.getCondVisibility('System.HasAddon(plugin.video.elementum)'):
            import sys, xbmcaddon
            lib = str(root / 'addons/service.kodi.ios.bootstrap/resources/lib')
            if lib not in sys.path:
                sys.path.insert(0, lib)
            import engine_net
            engine = xbmcaddon.Addon('plugin.video.elementum')
            shut = engine_net.lock(engine.getSetting, engine.setSetting)
            xbmc.log('Kodi Windows Elementum: engine kept shut until the question (%s)' % (', '.join(shut) or 'already'), xbmc.LOGINFO)
            import threading
            if watch:threading.Thread(target=engine_net.run, args=(xbmc, xbmcaddon, xbmcgui, monitor, lambda text: xbmc.log('Kodi Windows ' + text, xbmc.LOGINFO)),
                             name='kodi-windows-engine-watch', daemon=True).start()      # shut again when the last stream or download is over
            import bootstrap      # a small start buffer so the picture begins with the first data (only untouched values); to undo, take these two lines out
            if bootstrap.elementum_pc_buffer(engine.getSetting, engine.setSetting): xbmc.log('Kodi Windows Elementum: smallest start buffer, no download text over the picture', xbmc.LOGINFO)
            try:      # before the engine starts, so nothing is reconfigured while it runs
                import xbmcvfs
                if bootstrap.elementum_pc_retry(xbmcvfs.translatePath('special://profile/addon_data/plugin.video.elementum/')): xbmc.log('Kodi Windows Elementum: people are tried again after seconds, not a minute', xbmc.LOGINFO)
            except Exception as error:
                xbmc.log('Kodi Windows Elementum: retry settings not written: ' + type(error).__name__, xbmc.LOGWARNING)
            try:      # an empty library needs no check: the engine's asks Kodi to scan, and Kodi then loads every Home row again
                import xbmcvfs
                library = xbmcvfs.translatePath(engine.getSetting('library_path') or 'special://temp/elementum_library/')
                marker = xbmcvfs.translatePath('special://profile/addon_data/service.kodi.ios.bootstrap/elementum-sync-off')
                if bootstrap.elementum_idle_library(library, marker, engine.getSetting, engine.setSetting):
                    xbmc.log('Kodi Windows Elementum: library sync set to match what its library holds', xbmc.LOGINFO)
            except Exception as error:
                xbmc.log('Kodi Windows Elementum: library sync not set: ' + type(error).__name__, xbmc.LOGWARNING)
    except Exception as error:
        xbmc.log('Kodi Windows Elementum: engine not locked: ' + type(error).__name__, xbmc.LOGWARNING)
    try:      # Kodi was closed in the middle of a stream: its files go now, without the engine and without the network
        import sys, xbmcaddon, xbmcvfs
        lib = str(root / 'addons/service.kodi.ios.bootstrap/resources/lib')
        if lib not in sys.path:
            sys.path.insert(0, lib)
        import p2p_files
        p2p_files.at_start(xbmc, xbmcaddon, xbmcgui, xbmcvfs, lambda text: xbmc.log('Kodi Windows ' + text, xbmc.LOGINFO))
    except Exception as error:
        xbmc.log('Kodi Windows P2P: leftover streams not removed: ' + type(error).__name__, xbmc.LOGWARNING)
    xbmcgui.Window(10000).setProperty('KodiIOS.EngineLocked', '1')      # engine_hold.py starts the engine only after all of this


def run():
    import xbmc, xbmcgui, xbmcvfs
    import time as _time
    _began = _time.monotonic()
    xbmc.log('Kodi Windows timing: service entered', xbmc.LOGINFO)   # PC build 95: nothing of ours was logged for 3 s after Home loaded; these lines show where the time goes
    if not xbmc.getCondVisibility('System.Platform.Windows'):return
    root = Path(xbmcvfs.translatePath('special://xbmc/'))
    profile = Path(xbmcvfs.translatePath('special://profile/'))
    monitor = xbmc.Monitor()
    try:
        import sys      # run() imports it again further down, which makes the name local to run(): without this it is not set here yet
        shared_lib = str(root / 'addons/service.kodi.ios.bootstrap/resources/lib')
        if shared_lib not in sys.path:
            sys.path.insert(0, shared_lib)
        import hosted_transport
        hosted_transport.start(xbmc, xbmcgui, xbmcvfs, monitor)
    except Exception as error:
        xbmc.log('Kodi hosted transport: not started (%s)' % type(error).__name__, xbmc.LOGWARNING)
    try:   # first of all: Home's heroes and rows drawn from their saved copies while Kodi still starts one Python plugin per list (owner 2026-12-18: "needs to be instant")
        import tab_preview
        _previews = tab_preview.publish(xbmcgui.Window(10000), os.path.join(str(root), 'addons', SKIN, '1080i'), str(profile), lambda text: xbmc.log(text, xbmc.LOGINFO))
        import threading as _threading   # their pictures now, while the start-up cover and the first-run checklist are up (a new profile has none of them)
        _threading.Thread(target=tab_preview.warm, args=(_previews, xbmcvfs.File, lambda: xbmc.getCondVisibility('Player.HasVideo'), lambda text: xbmc.log(text, xbmc.LOGINFO)),
                          name='kodi-windows-first-pictures', daemon=True).start()
    except Exception as error:
        xbmc.log('Kodi Windows tab previews: unavailable: ' + type(error).__name__, xbmc.LOGWARNING)
    try:   # Continue Watching is let in behind the previews the moment its list is ready, not after set-up
        import tab_rows
        import threading as _threading
        _threading.Thread(target=tab_rows.first_answer, args=(xbmc, monitor, lambda text: xbmc.log(text, xbmc.LOGINFO)), name='kodi-windows-continue-row', daemon=True).start()
    except Exception as error:
        xbmc.log('Kodi Windows tab rows: first answer unavailable: ' + type(error).__name__, xbmc.LOGWARNING)
    try:   # the lists of Movies and TV, one tab after the other, once Home's own are in
        import tab_rows
        import threading as _threading
        _threading.Thread(target=tab_rows.first_tabs, args=(xbmc, monitor, lambda text: xbmc.log(text, xbmc.LOGINFO)), name='kodi-windows-first-tabs', daemon=True).start()
    except Exception as error:
        xbmc.log('Kodi Windows tab rows: first tabs unavailable: ' + type(error).__name__, xbmc.LOGWARNING)
    try:   # before Elementum starts its daemon (about 10 s later): a daemon a crashed Kodi left behind holds its port and makes the new one restart in a loop
        import elementum_stale
        elementum_stale.clear(profile, lambda text: xbmc.log(text, xbmc.LOGINFO))
    except Exception as error:
        xbmc.log('Kodi Windows Elementum: leftover check unavailable: ' + type(error).__name__, xbmc.LOGWARNING)
    try:   # a crashed or killed Kodi takes its engine with it (engine_job.py): no torrent goes on without the VPN watch
        import engine_job
        engine_job.watch(profile, monitor, lambda text: xbmc.log(text, xbmc.LOGINFO))
    except Exception as error:
        xbmc.log('Kodi Windows Elementum: tying unavailable: ' + type(error).__name__, xbmc.LOGWARNING)
    shut_engine(xbmc, xbmcgui, root, monitor)
    try:   # film folders a closed or crashed Kodi left in the temp folder (cast_space.py); in its own thread, gigabytes take a while
        import threading
        import cast_space
        import quitter
        threading.Thread(target=cast_space.sweep, args=(quitter.Windows().running, lambda text: xbmc.log(text, xbmc.LOGINFO)), name='kodi-windows-cast-sweep', daemon=True).start()
    except Exception as error:
        xbmc.log('Kodi Windows play on TV: old film folders not checked: ' + type(error).__name__, xbmc.LOGWARNING)
    try:   # before any install can begin: what a quit or a power cut left mid-install is put right (install_help.tidy, one directory listing)
        import install_help
        brought = install_help.tidy(xbmcvfs.translatePath('special://home/addons/'))
        if brought:
            xbmc.log('Kodi Windows add-ons: put back after an unfinished install: ' + ', '.join(brought), xbmc.LOGINFO)
            xbmc.executebuiltin('UpdateLocalAddons')
    except Exception as error:
        xbmc.log('Kodi Windows add-ons: unfinished installs not checked: ' + type(error).__name__, xbmc.LOGWARNING)
    try:   # after the lock, never before it: our own add-ons stay ours and on (kept_addons.py)
        import sys
        lib = str(root / 'addons/service.kodi.ios.bootstrap/resources/lib')
        if lib not in sys.path:
            sys.path.insert(0, lib)
        import engine_net, kept_addons
        note = lambda text: xbmc.log(text, xbmc.LOGINFO)
        payload = root / 'addons/service.kodi.ios.bootstrap/payload'
        kept_addons.open_resources(str(root), note)
        own, out = own_updates(root, profile, note)
        moved = out + kept_addons.put_back(xbmcvfs.translatePath('special://home/'), note, bundled=([p.name for p in payload.iterdir()] if payload.is_dir() else []) + own)
        if moved:      # Kodi had already read the copy that just left: it reads again before anything is turned on
            kept_addons.rescan(xbmc, moved, str(root), note, monitor.waitForAbort)
        if kept_addons.ENGINE in kept_addons.turn_on(xbmc, str(profile), engine_net.LOCK, note):
            shut_engine(xbmc, xbmcgui, root, monitor)
        import xbmcaddon
        kept_addons.quiet_youtube(xbmcaddon.Addon, note)
    except Exception as error:
        xbmc.log('Kodi Windows add-ons: our own add-ons not checked: ' + type(error).__name__, xbmc.LOGWARNING)
    try:   # the home-network card (board vpn-home-network.png, owner 2026-12-19): once Home has been quiet for a while, only while no home network is saved (vpn_flow.due)
        import threading
        pass   # the card no longer pops up over Home: it is the Private streaming row of Set up Kodi (board signin-home-network, 2026-12-20)
    except Exception as error:
        xbmc.log('Kodi Windows VPN card: not started: ' + type(error).__name__, xbmc.LOGWARNING)
    exit_guard(xbmc, monitor, xbmcgui.Window(10000), root, profile)
    if _OWN_UPDATES:
        try:
            import threading
            import addon_selfupdate
            threading.Thread(target=addon_selfupdate.run, args=(xbmc, xbmcgui, monitor, _OWN_UPDATES[0], Path(profile)), name='kodi-windows-addon-selfupdate', daemon=True).start()
        except Exception as error:
            xbmc.log('Kodi Windows add-ons: updates of our own add-ons not started: ' + type(error).__name__, xbmc.LOGWARNING)
    video_settings_watch(xbmc, __import__('give_way').Scroll(monitor))
    try:
        import threading
        import show_watch
        import episode_fit
        threading.Thread(target=episode_fit.run, args=(xbmc, monitor, lambda text: xbmc.log(text, xbmc.LOGINFO)), name='kodi-windows-episode-fit', daemon=True).start()
        import focus_rescue
        threading.Thread(target=focus_rescue.run, args=(xbmc, monitor, lambda text: xbmc.log(text, xbmc.LOGINFO)), name='kodi-windows-focus-rescue', daemon=True).start()
        threading.Thread(target=show_watch.run, args=(xbmc, monitor, lambda text: xbmc.log(text, xbmc.LOGINFO)), name='kodi-windows-show-watch', daemon=True).start()
        threading.Thread(target=show_watch.top_guard, args=(xbmc, monitor, lambda text: xbmc.log(text, xbmc.LOGINFO)), name='kodi-windows-show-top-guard', daemon=True).start()
        threading.Thread(target=show_watch.open_top, args=(xbmc, monitor, lambda text: xbmc.log(text, xbmc.LOGINFO)), name='kodi-windows-show-open-top', daemon=True).start()
    except Exception as error:
        xbmc.log('Kodi Windows show page watcher unavailable: ' + type(error).__name__, xbmc.LOGWARNING)
    try:   # controller or PC keyboard: decides whether a text box opens with the on-screen keys
        import threading
        import last_input
        threading.Thread(target=last_input.run, args=(xbmc, xbmcgui, monitor, lambda text: xbmc.log(text, xbmc.LOGINFO)), name='kodi-windows-last-input', daemon=True).start()
    except Exception as error:
        xbmc.log('Kodi Windows last input watcher unavailable: ' + type(error).__name__, xbmc.LOGWARNING)
    retried = False
    while not monitor.abortRequested():
        screen = None
        try:
            try:
                import startup_loader
                screen = startup_loader.start(xbmc, xbmcgui, root, 'skin.arctic.fuse.3', lambda text: xbmc.log(text, xbmc.LOGINFO))
                startup_loader.stage(screen, 'win_check', lambda text: xbmc.log(text, xbmc.LOGINFO))
            except Exception as error:   # a picture must never hold set-up back
                screen = None;xbmc.log('Kodi Windows loader not started: ' + type(error).__name__, xbmc.LOGWARNING)
            _step = _time.monotonic()
            initialize(root, profile, lambda addon: xbmc.getCondVisibility('System.HasAddon(%s)' % addon), hash_files=False)
            xbmc.log('Kodi Windows timing: set-up files checked in %.2f s' % (_time.monotonic() - _step), xbmc.LOGINFO)
            xbmcgui.Window(10000).setProperty('KodiWindows.Initialized', 'true')
            try:   # the Play on TV icon of the player's top row is drawn when this package carries the AirPlay Python (owner 2026-12-13: it must be there to start AirPlay from a video)
                import airplay_client
                if airplay_client.paths(str(Path(__file__).resolve().parent))[0]:
                    xbmcgui.Window(10000).setProperty('KodiWindows.PlayOnTV', 'true')
            except Exception as error:
                xbmc.log('Kodi Windows play on TV button not set: ' + type(error).__name__, xbmc.LOGWARNING)
            import threading

            def publish_capabilities():   # a diagnostics file and one property: off the start path (the PC log put about 2 s between "service entered" and "workers started")
                try:
                    import capabilities
                    atomic(profile / 'addon_data' / ID / 'capabilities.json', {'schema': 1, 'capabilities': capabilities.table()})
                    xbmcgui.Window(10000).setProperty('KodiWindows.Unsupported', ','.join(capabilities.unsupported()))
                except Exception as error:   # a diagnostics file must never stop startup
                    xbmc.log('Kodi Windows capabilities not published: ' + type(error).__name__, xbmc.LOGWARNING)
            threading.Thread(target=publish_capabilities, name='kodi-windows-capabilities', daemon=True).start()
            xbmc.log('Kodi Windows initialization completed', xbmc.LOGINFO)
            # The wait for Home's first rows runs beside the workers, never in front of them.
            first_run = first_run_pending(root, profile)
            ready = threading.Event() if first_run else None
            threading.Thread(target=settle, args=(xbmc, xbmcgui, root, profile, monitor, screen, first_run, ready), daemon=True).start()
            if first_run:threading.Thread(target=early_welcome, args=(xbmc, xbmcgui, root, profile, monitor, ready, screen), name='kodi-windows-early-welcome', daemon=True).start()
            threading.Thread(target=settled_later, args=(xbmc, xbmcgui, monitor), daemon=True).start()
            threading.Thread(target=started_well, args=(xbmc, monitor, root, Path(xbmcvfs.translatePath('special://masterprofile/')) / 'addon_data' / ID, ready), name='kodi-windows-started-well', daemon=True).start()
            xbmc.log('Kodi Windows timing: workers started %.2f s after the service entered' % (_time.monotonic() - _began), xbmc.LOGINFO)
            import give_way
            gentle = give_way.Monitor(monitor, xbmcgui.Window(10000))      # these step aside while a page is opening
            threading.Thread(target=verify_later, args=(xbmc, gentle, root, profile), daemon=True).start()
            threading.Thread(target=start_live, args=(xbmc, gentle, root, profile, lambda text: xbmc.log(text, xbmc.LOGINFO)), name='kodi-windows-live-start', daemon=True).start()
            try:
                import updater
                threading.Thread(target=updater.background, args=(xbmc, gentle), daemon=True).start()
            except Exception as error:   # looking for updates must never stop the app starting
                xbmc.log('Kodi Windows update check not started: ' + type(error).__name__, xbmc.LOGWARNING)
            manifest=json.loads((root/'windows-manifest.json').read_text(encoding='utf-8'))
            if manifest.get('application_runtime'):
                import sys
                sys.path.insert(0,str(root/'addons/service.kodi.ios.bootstrap/resources/lib'))
                import file_lock
                import lookup_guard
                lookup_guard.install(lambda text: xbmc.log(text, xbmc.LOGINFO))   # a lookup Windows never answers after sleep no longer stops the workers
                import runtime
                with file_lock.exclusive(str(profile/'addon_data'/ID/'runtime.lock'),blocking=False):
                    runtime.run(root,profile,monitor,lambda workers:atomic(profile/'addon_data'/ID/'workers.json',
                        {'schema':1,'workers':workers}))
            return
        except Exception as error:
            try:
                import startup_loader
                startup_loader.finish(screen, lambda text: None)
            except Exception:pass
            xbmc.log('Kodi Windows initialization failed: ' + type(error).__name__ + where(error), xbmc.LOGERROR)
            if not retried:   # WIN-151: after a restart the old process can still hold a file for a moment: one quiet retry before the dialog
                retried = True
                if not monitor.waitForAbort(3):continue
                return
            finish_startup(xbmc, xbmcgui, root, profile)   # a failed set-up must not leave Home with no hero and no rows (old log afa0cd24: ValueError, empty Home for two hours)
            if not __import__('shared').dialog().yesno('Kodi Reimagined', t('Setup could not finish. Your accounts and library are kept. Retry setup?'), nolabel=t('Close'), yeslabel=t('Retry')):
                return
            if monitor.waitForAbort(.25):return


def wait_place(frame, own=2):
    """Where a thread waits, for the exit log: 'selectors.py:314 < drive_proxy.py:1012'. The first is the innermost line (often the standard library); after it come the
    nearest `own` frames from an add-on folder, which say whose thread it is (beta 2: three threads named Thread-N were waited on at quit and the log could not say which)."""
    import os
    mine = []
    here = frame
    while here is not None and len(mine) < own:
        path = here.f_code.co_filename.replace('\\', '/').lower()
        if '/addons/' in path:
            mine.append('%s:%d' % (os.path.basename(here.f_code.co_filename), here.f_lineno))
        here = here.f_back
    first = '%s:%d' % (os.path.basename(frame.f_code.co_filename), frame.f_lineno)
    return first + (' < ' + ' < '.join(m for m in mine if m != first) if [m for m in mine if m != first] else '')


_OWN_UPDATES = []


def own_updates(root, profile, note):
    """The add-ons that update themselves (addon_selfupdate.py), before anything else looks at Kodi's add-ons folder. -> (the ids we put there, the ids taken out now)."""
    try:
        import addon_selfupdate
        import addons_data
        import xbmc
        import xbmcvfs
        have = lambda ident: (addons_data.rpc(xbmc, 'Addons.GetAddonDetails', {'addonid': ident, 'properties': ['version', 'enabled']}).get('addon') or {}).get('version') or ''
        updates = addon_selfupdate.Updates(root, xbmcvfs.translatePath('special://home/'), Path(profile) / 'addon_data' / ID, note, have)
        out = updates.settle()
        import xbmcgui
        addon_selfupdate.show(xbmcgui.Window(10000), updates)
        _OWN_UPDATES[:] = [updates]
        return updates.ours(), out
    except Exception as error:
        note('Kodi Windows add-ons: updates of our own add-ons not checked: ' + type(error).__name__)
        return [], []


def exit_guard(xbmc, monitor, home=None, root=None, profile=None, finish=None):
    """PC logs: Kodi hung once after "Application stopped", another exit took 15 s (PC build 96), and beta 3 needed 8.6 s. When Kodi says it is closing, quitter.finish ends it as soon as its
    settings are saved. The listener is made inside the watching thread: Kodi calls a Monitor's onNotification only in the Python thread that made it, while that thread waits
    (beta 3's log: made in the main thread, the notice never came and this began 3 s late, when Kodi told the services to stop)."""
    import os
    import threading
    if os.name != 'nt':return None

    def watch():
        quitting, film = [], False
        listener = None
        try:
            class QuitListener(xbmc.Monitor):
                def onNotification(self, sender, method, data):
                    if str(method).endswith('OnQuit'):
                        try:quitting.append(int(json.loads(data or '{}').get('exitcode') or 0))
                        except (ValueError, TypeError, AttributeError):quitting.append(0)
            listener = QuitListener()
            player = xbmc.Player()
        except Exception:
            player = None
        while not quitting and not (listener or monitor).waitForAbort(0.25):
            try:film = bool(player and player.isPlayingVideo())      # asked before the end: at the notice Kodi is already closing the player
            except Exception:pass
        try:
            import quitter
            if not quitting and not home.getProperty(quitter.QUIT):
                return      # no quit notice: Kodi only stops this service (switched off, or reloaded), and stays open
            code = quitting[0] if quitting else 0
            if code in quitter.KEEP_OUT:return
            for updates in _OWN_UPDATES:
                try:updates.put_in()      # a few renames; Kodi reads them at the next start
                except Exception as error:xbmc.log('Kodi Windows add-ons: updates not put in: ' + type(error).__name__, xbmc.LOGWARNING)
            (finish or quitter.finish)(home, root, profile, code == quitter.RESTART or home.getProperty(quitter.QUIT) == 'restart', film, lambda text: xbmc.log(text, xbmc.LOGINFO))
        except Exception as error:
            xbmc.log('Kodi Windows quit: Kodi closes in its own time: ' + type(error).__name__, xbmc.LOGWARNING)
    thread = threading.Thread(target=watch, name='kodi-windows-exit-guard', daemon=True)
    thread.start()
    return thread


def video_settings_watch(xbmc, monitor):
    """Kodi's own Video settings window (the F8 key, the player menu) is swapped for our Video settings sheet (video_page.py, approved board 2): the moment the native window shows, it is closed and ours opens."""
    import threading
    if __import__('os').name != 'nt':return None

    def watch():
        while not monitor.waitForAbort(0.25):
            try:
                for window, page in (('osdvideosettings', 'videosettings'), ('osdsubtitlesettings', 'subtitlesettings'), ('osdaudiosettings', 'audiosettings')):
                    if xbmc.getCondVisibility('Window.IsActive(%s)' % window) and xbmc.getCondVisibility('Player.HasVideo'):
                        xbmc.executebuiltin('Dialog.Close(%s,true)' % window)
                        xbmc.executebuiltin('RunScript(service.kodi.windows.bootstrap,%s)' % page)
                        monitor.waitForAbort(1.5)
                        break
            except Exception:
                pass
    thread = threading.Thread(target=watch, name='kodi-windows-video-settings', daemon=True)
    thread.start()
    return thread


def main(argv):
    """One file is both the service and the script entry: a page name on the command line opens that page, nothing runs the service twice."""
    if len(argv) > 1 and argv[1] in ('subtitlekey', 'subtitlekeystate'):
        import subtitle_key
        if argv[1] == 'subtitlekey':
            subtitle_key.show()
        else:
            import xbmc, xbmcgui, xbmcaddon, xbmcvfs
            subtitle_key.publish(xbmc, xbmcgui, xbmcaddon, xbmcvfs)
        return
    if len(argv) > 2 and argv[1] in ('vpn_gate', 'vpn_flip', 'same_addon'):
        # The VPN reminder (board addon-windows-08): the card an add-on's program waits on, the row on its page and the press on that row
        import vpn_remind
        import xbmc, xbmcgui, xbmcvfs, xbmcaddon
        if argv[1] == 'vpn_gate':
            vpn_remind.run(xbmc, xbmcgui, xbmcvfs, xbmcaddon, argv[2:])
            return
        try:
            book = vpn_remind.reminders(xbmcvfs, lambda text: xbmc.log('Kodi Windows ' + text, xbmc.LOGINFO))
            (vpn_remind.flip if argv[1] == 'vpn_flip' else vpn_remind.row)(xbmcgui, book, argv[2])
        except Exception as error:
            xbmc.log('Kodi Windows vpn reminder row failed: ' + type(error).__name__, xbmc.LOGWARNING)
        if argv[1] == 'vpn_flip':
            return
    if len(argv) > 2 and argv[1] in ('watch_install', 'watch_update', 'install_card', 'same_addon', 'restart_card'):
        import install_watch
        import xbmc, xbmcgui, xbmcvfs, xbmcaddon
        install_watch.main(xbmc, xbmcgui, xbmcvfs, xbmcaddon, [{'watch_install': 'watch', 'watch_update': 'update', 'install_card': 'card', 'same_addon': 'same', 'restart_card': 'restart'}[argv[1]], argv[2]])
        return
    if len(argv) > 1 and argv[1] == 'person':
        import person_page
        person_page.run()    # someone under Starring or Crew (board person-01)
        return
    if len(argv) > 1 and argv[1] == 'trailer':
        import trailer_page
        trailer_page.run()   # a video of "Videos & Trailers" (board addon-windows-09)
        return
    if len(argv) > 1 and argv[1] == 'exit':
        import exit_page
        exit_page.show()
        return
    if len(argv) > 1 and argv[1] == 'addons':
        import addons_home
        addons_home.show()   # Settings > Add-ons (Version 1.2 board 1)
        return
    if len(argv) > 1 and argv[1] == 'addon_settings_title':
        import addon_settings_title
        import xbmc, xbmcgui   # not at the top of main: the subtitle branch imports xbmc too, which made it local here and raised UnboundLocalError (beta 2)
        addon_settings_title.run(xbmc, xbmcgui)   # the add-on settings page's title and icon (board 4; beta 1 read a bare "settings")
        return
    if len(argv) > 1 and argv[1] == 'addons_list':
        import addons_list
        addons_list.show('search' if argv[2:3] == ['search'] else 'list')   # My add-ons and add-on search (board 2)
        return
    if len(argv) > 2 and argv[1] == 'setpage':
        import set_page
        set_page.show(argv[2])   # the Version 1.2 Set 2 settings pages
        return
    if len(argv) > 1 and argv[1] == 'open_first':
        import set_extra
        set_extra.open_first()   # Settings > Interface > Start-up: Live or Library over Home
        return
    if len(argv) > 1 and argv[1] == 'files':
        import file_manager
        file_manager.show()   # Settings > File manager (Version 1.2 Set 2 board 9)
        return
    if len(argv) > 1 and argv[1] == 'events_page':
        import events_page
        events_page.show()   # What happened lately (Version 1.2 Set 2 board 10 screens 3-7)
        return
    if len(argv) > 1 and argv[1] == 'report':
        import report_win
        report_win.show()   # Settings > Reimagined settings > Help > Report a problem (board settings-31)
        return
    if len(argv) > 1 and argv[1] == 'addons_zip':
        import addons_zip
        addons_zip.show()   # Install from zip file (board 6)
        return
    if len(argv) > 1 and argv[1] in ('addons_update', 'addons_update_all'):
        import windows_updates
        windows_updates.update_all() if argv[1] == 'addons_update_all' else windows_updates.press(argv[2] if len(argv) > 2 else '')
        return
    if len(argv) > 1 and argv[1] == 'preintegrated':
        import preintegrated
        preintegrated.show()   # Settings > Reimagined settings > Pre-integrated add-ons (board addon-windows-06)
        return
    if len(argv) > 1 and argv[1] in ('addons_repo_search', 'addons_auto'):
        import addons_store
        addons_store.repo_search() if argv[1] == 'addons_repo_search' else addons_store.auto(argv[2:])   # Add-ons browser steps (boards 5 and 7)
        return
    if len(argv) > 1 and argv[1] == 'videosettings':
        import video_page
        video_page.show()
        return
    if len(argv) > 2 and argv[1] == 'custom':
        import switch_pages
        if argv[2] in switch_pages.PAGES:
            switch_pages.show(argv[2])
        return
    if len(argv) > 1 and argv[1] == 'playontv':
        import playontv_ui
        playontv_ui.start()   # the corner button of the player and Tools > AirPlay test
        return
    if len(argv) > 2 and argv[1] == 'osdskip':      # Left / Right while only the film shows (keymap)
        import osd_keys, xbmc   # xbmc is local to main (other branches import it), so each branch that uses it must import it
        osd_keys.skip(xbmc, argv[2])
        return
    if len(argv) > 1 and argv[1] == 'osdcards':
        import osd_keys, xbmc
        osd_keys.cards(xbmc)
        return
    if len(argv) > 1 and argv[1] == 'pillkey':
        import playontv_ui
        playontv_ui.pill_key()
        return
    if len(argv) > 1 and argv[1] == 'tvbusy':
        import playontv_ui
        playontv_ui.busy_card()   # Play was pressed here while a film is on the TV (tv_busy.py)
        return
    if len(argv) > 1 and argv[1] == 'airplayspike':
        import airplay_spike
        airplay_spike.run()
        return
    if len(argv) > 1 and argv[1] in ('subtitlesettings', 'audiosettings'):
        import track_pages
        track_pages.show('audio' if argv[1] == 'audiosettings' else 'subtitle')
        return
    if len(argv) > 1 and argv[1] == 'saturation':
        import saturation
        saturation.run(argv[2:])
        return
    if len(argv) > 1 and argv[1] == 'hometop':
        import hometop
        hometop.run()
        return
    if len(argv) > 1 and argv[1] == 'hometab':
        import hometop
        hometop.tabkey()
        return
    if len(argv) > 2 and argv[1] == 'showfocus':
        import showtop
        showtop.focus(argv[2])
        return
    if len(argv) > 1 and argv[1] == 'showtop':
        import showtop
        showtop.run()
        return
    if len(argv) > 1 and argv[1] == 'favourite':
        import favourite
        favourite.run(argv[2:])
        return
    if len(argv) > 1 and argv[1] == 'update':
        import updater
        updater.run()
        return
    if len(argv) > 1:      # a word that is no page: run() here would start the whole service a second time ("Setup could not finish", 2026-12-24)
        import xbmc
        xbmc.log('Kodi Windows: no page named %s' % str(argv[1])[:40], xbmc.LOGWARNING)
        return
    run()


def guarded(argv):
    """main() behind the tap guard (page_guard.py): a second tap on a page that is still opening ends here. The service itself (no words) is never touched."""
    guard = None
    if len(argv) > 1:
        try:
            import sys, xbmc, xbmcgui, xbmcaddon
            lib = os.path.join(xbmcaddon.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'resources', 'lib')
            if lib not in sys.path:
                sys.path.append(lib)
            import page_guard
            guard = page_guard.start(xbmc, xbmcgui, argv[1], argv[2:], page_guard.WINDOWS_PAGES)
            if guard is False:      # page_guard has logged why
                return
        except Exception:      # page_guard.py itself did not load (start() handles its own failures). A page must open without the tap guard too, but never past the lock
            guard = None
            try:
                shut = xbmc.getCondVisibility('System.HasLocks') and not xbmc.getCondVisibility('System.IsMaster')
            except Exception:
                shut = True
            if shut:
                xbmc.log('Kodi Windows page: %s kept shut, the lock could not be checked' % argv[1], xbmc.LOGWARNING)
                return
    try:
        main(argv)
    finally:
        if guard:
            guard.end()


if __name__ == '__main__':
    import sys
    guarded(sys.argv)

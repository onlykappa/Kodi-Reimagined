"""Acquire the application's pinned public sources and assemble a Windows payload.

No personal profile, IPA binary, synthetic metadata or runtime credentials are
input. Outputs and downloaded sources belong outside the repository.
"""
import argparse
import concurrent.futures
import sqlite3
import io
import json
import os
from pathlib import Path, PurePosixPath
import shutil
import sys
import zipfile
import xml.etree.ElementTree as ET
import addon_repairs
import build_import_review as review
import shared_files
import windows_sources
from windows_initialize import ROOT, SKIN
# They moved to addon_repairs.py (the phones need them too); their tests still ask for them here.
from addon_repairs import (DRIVE_START, DRIVE_WAIT, HELPER_KEYS, TRAKT_IDLE, drive_when_signed_in, follow_language, helper_settings, keep_empty_lists_out,  # noqa: F401
                           latin_titles, leave_script_pages, one_language_per_answer, open_resources, plain_helper_settings, trakt_when_signed_in)


def extract(data, output):
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for item in archive.infolist():
            raw=item.orig_filename  # ZipInfo normalizes backslashes on Windows
            name = PurePosixPath(raw)
            if name.is_absolute() or '..' in name.parts or '\\' in raw or ':' in raw:
                raise ValueError('Unsafe payload path')
            if item.is_dir():continue
            if (item.external_attr >> 16) & 0o170000 == 0o120000:raise ValueError('Source symlink')
            target = output / str(name);target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(item))


def add_youtube(addons,receipts,published):
    """YouTube for the trailers, and the player part it needs (Sir, 2026-12-23: "trailers need to work and youtube must be bundled"). Kodi's own archives, sha256
    checked and unaltered, so no "1:" version: YouTube changes often and Kodi must be able to update it. The iPhone takes the same YouTube from migration/elementum-ios/source-lock.json."""
    import windows_kept
    for spec in json.loads((ROOT/'migration/windows/youtube.json').read_text()):
        data=windows_sources.take(spec)
        extract(data,addons)
        published[spec['id']]=windows_kept.mark(addons/spec['id'])
        receipts.append(dict(spec))


def claimed_names(addons):
    """Shipped libraries that would hide an installed add-on's own `resources` or `lib` package: every add-on that needs a library has its folder on the path."""
    out=[]
    for xml in sorted(addons.glob('*/addon.xml')):
        for point in ET.parse(xml).getroot().findall('extension'):
            if point.get('point')!='xbmc.python.module':continue
            root=xml.parent/((point.get('library') or '').strip('/\\') or '.')      # "/" is the add-on's own folder, not the drive's
            out+=['%s: %s'%(xml.parent.name,name) for name in ('resources','lib') if (root/name/'__init__.py').exists() or (root/(name+'.py')).exists()]
    return out


def add_burst(addons,receipts,output=None):
    """The pinned Burst zip (sha256 checked, plain Python only), with the app's own source-check patches."""
    spec=json.loads((ROOT/'migration/elementum-ios/source-lock.json').read_text())['burst']
    data=windows_sources.take(spec)
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        names=[n for n in z.namelist() if not n.endswith('/')]
        if not all(n.startswith(spec['id']+'/') and '..' not in n and not n.endswith(('.so','.dll','.dylib','.exe')) for n in names):
            raise ValueError('Unexpected Burst contents')
    extract(data,addons)
    if output:
        import windows_fixpacks
        windows_fixpacks.save(output,spec['id'],data)      # as its maker made it (addon_selfupdate.py)
    from build_customized_ipa import patch_burst
    patch_burst(addons)
    receipts.append({'id':spec['id'],'version':spec['version'],'sha256':spec['sha256'],'kind':'zip'})


FILE_PICK_HOOK = (b"        try:  # KODI-REIMAGINED-FILE-PICK: the app answers Elementum's Files: list (migration/windows/file_pick.py)\n"
                  b"            import sys as _sys\n"
                  b"            import os as _os\n"
                  b"            import xbmcaddon as _xa\n"
                  b"            _lib = _os.path.join(_xa.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'resources', 'lib')\n"
                  b"            if _lib not in _sys.path:\n"
                  b"                _sys.path.append(_lib)\n"
                  b"            import file_pick\n"
                  b"            _pick = file_pick.rpc_choice(title, items, getLocalizedLabel(title))\n"
                  b"            if _pick is not None:\n"
                  b"                return _pick\n"
                  b"        except Exception as _error:\n"
                  b"            xbmc.log('Kodi iOS p2p: file pick failed: %r' % (_error,), xbmc.LOGWARNING)\n")
FILE_PICK_PATCHES = (b"    def Dialog_Select(self, title, items):\n", b"    def Dialog_Select_With_Options(self, title, items, autoclose, preselect):\n")
CONFIRM_HEADS = (b"    def Dialog_Confirm(self, title, message):\n", b"    def Dialog_Confirm_With_Timeout(self, title, message, focused, timeout):\n")
CONFIRM_HOOK = (b"        try:  # KODI-REIMAGINED-CONFIRM: the app answers Elementum's play-stop questions (keep downloading, delete files)\n"
                b"            import sys as _sys\n"
                b"            import os as _os\n"
                b"            import xbmcaddon as _xa\n"
                b"            _lib = _os.path.join(_xa.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'resources', 'lib')\n"
                b"            if _lib not in _sys.path:\n"
                b"                _sys.path.append(_lib)\n"
                b"            import file_pick\n"
                b"            _answer = file_pick.rpc_confirm(title, message, getLocalizedLabel(message))\n"
                b"            if _answer is not None:\n"
                b"                return int(_answer)\n"
                b"        except Exception as _error:\n"
                b"            xbmc.log('Kodi iOS p2p: engine question failed: %r' % (_error,), xbmc.LOGWARNING)\n")
QUIET_PROGRESS_HEAD = b"    def DialogProgress_Create(self, *args, **kwargs):\n"
QUIET_PROGRESS_HOOK = (b"        try:  # KODI-REIMAGINED-QUIET-PROGRESS: Elementum's own buffering box never opens; the app's card is the one progress screen\n"
                       b"            import sys as _sys\n"
                       b"            import os as _os\n"
                       b"            import xbmcaddon as _xa\n"
                       b"            _lib = _os.path.join(_xa.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'resources', 'lib')\n"
                       b"            if _lib not in _sys.path:\n"
                       b"                _sys.path.append(_lib)\n"
                       b"            import file_pick\n"
                       b"            _quiet = file_pick.QuietProgress()\n"
                       b"            self._objects[str(id(_quiet))] = _quiet\n"
                       b"            return str(id(_quiet))\n"
                       b"        except Exception as _error:\n"
                       b"            xbmc.log('Kodi iOS p2p: quiet progress failed: %r' % (_error,), xbmc.LOGWARNING)\n")


def patch_file_pick(addons):
    """Owner 2026-12-20: Elementum's raw "Files:" list (a film with featurettes, a season pack) must never show. Its two select calls ask file_pick first.
    The bootstrap's folder comes from Kodi (portable builds keep add-ons next to kodi.exe, not under special://home: the first try missed it on the PC)."""
    path = addons / 'plugin.video.elementum/resources/site-packages/elementum/rpc.py'
    data = path.read_bytes()
    for head in FILE_PICK_PATCHES:
        assert data.count(head) == 1, 'Unexpected Elementum rpc.py: ' + head.decode()
        data = data.replace(head, head + FILE_PICK_HOOK)
    # Owner 2026-12-20 (photo of Elementum's "Buffering (0.06%) ... Cancel" box over Search): "this needs to be removed".
    assert data.count(QUIET_PROGRESS_HEAD) == 1, 'Unexpected Elementum rpc.py: ' + QUIET_PROGRESS_HEAD.decode()
    data = data.replace(QUIET_PROGRESS_HEAD, QUIET_PROGRESS_HEAD + QUIET_PROGRESS_HOOK)
    # Owner 2026-12-20: Elementum's "Keep downloading '...'? Yes (5 seconds) / No" after a stop. The app answers it and the delete question (file_pick.confirm_answer).
    for head in CONFIRM_HEADS:
        assert data.count(head) == 1, 'Unexpected Elementum rpc.py: ' + head.decode()
        data = data.replace(head, head + CONFIRM_HOOK)
    path.write_bytes(data)


HOLD_MARK = b'KODI-REIMAGINED-ENGINE-HOLD'
HOLD_FIND = (b"    import os as _os\n"
             b"    import sys as _sys\n"
             b"    import xbmcaddon as _xa\n"
             b"    _lib = _os.path.join(_xa.Addon('service.kodi.ios.bootstrap').getAddonInfo('path'), 'resources', 'lib')\n"
             b"    if _lib not in _sys.path:\n"
             b"        _sys.path.append(_lib)\n"
             b"    import engine_hold\n")


def _hold_or_stay_off(ask, what):
    """The top of an add-on's service.py: `_go` is True once the service may run. When our part cannot be loaded it stays off, and the log says so."""
    return (b"_go = False\n"
            b"try:  # " + HOLD_MARK + b": " + what + b" (migration/windows/engine_hold.py)\n" + HOLD_FIND +
            b"    _go = engine_hold." + ask + b"()\n"
            b"except Exception as _error:\n"
            b"    import xbmc as _xbmc\n"
            b"    _xbmc.log('Kodi Windows Elementum: stays off, the waiting part failed: %r' % (_error,), _xbmc.LOGWARNING)\n")


HOLD_ASK = (b"\n\ndef _kodi_hold(name):  # " + HOLD_MARK + b"\n"
            b"    import sys as _sys\n"
            b"    hold = _sys.modules.get('engine_hold')  # loaded by service.py; elsewhere there is nothing to hold\n"
            b"    return hold is not None and getattr(hold, name)()\n")
SITE = 'resources/site-packages/elementum/'
HOLD_PATCHES = (
    ('plugin.video.elementum', 'service.py', (
        (b"cleanup_settings()\n\nfrom elementum import service, config  # noqa: E402\n\nconfig.init()\nservice.run()\n",
         _hold_or_stay_off(b'wait_first', b"nothing of Elementum loads until P2P is on") +
         b"if _go:\n    cleanup_settings()\n\n    from elementum import service, config  # noqa: E402\n\n    config.init()\n    service.run()\n"),)),
    ('plugin.video.elementum', SITE + 'service.py', (
        (b"def run():\n", b"def _kodi_engine(monitor):  # " + HOLD_MARK + b": started when wanted, ended when P2P is switched off\n"
                          b"    import engine_hold\n"
                          b"    from elementum.daemon import shutdown\n"
                          b"    engine_hold.run(monitor, elementumd_thread, shutdown)\n\n\ndef run():\n"),
        (b"threading.Thread(target=elementumd_thread, args=[monitor])", b"threading.Thread(target=_kodi_engine, args=[monitor])"))),
    ('plugin.video.elementum', SITE + 'daemon.py', (
        (b"def shutdown():\n", HOLD_ASK.lstrip(b'\n') + b"\n\ndef shutdown():\n    if _kodi_hold('gone'):\n        return\n"),
        (b"        while not monitor_abort.abortRequested():\n", b"        while not monitor_abort.abortRequested() and not _kodi_hold('stopping'):\n"),
        (b"                    if monitor_abort.abortRequested():\n", b"                    if monitor_abort.abortRequested() or _kodi_hold('stopping'):\n"))),
    ('plugin.video.elementum', SITE + 'monitor.py', (
        (b"\n\nclass ElementumMonitor(Monitor):\n", HOLD_ASK + b"\n\nclass ElementumMonitor(Monitor):\n"),
        (b"    def onSettingsChanged(self):\n        if self.batch:\n            return\n",
         b"    def onSettingsChanged(self):\n        if self.batch:\n            return\n        if _kodi_hold('off'):\n"
         b"            self.current_settings = self.read_settings()  # the engine reads its settings when it starts\n            return\n"
         b"        if _kodi_hold('settings_changed'):\n            init()\n            self.current_settings = self.read_settings()\n            return\n"),
        (b"    def read_settings(self):\n", b"    def read_settings(self):\n"),      # used above: an Elementum without it stops the build
        (b"    def onNotification(self, sender, method, data):\n", b"    def onNotification(self, sender, method, data):\n        if _kodi_hold('off'):\n            return\n"))),
    # Since 0.1.120 Elementum writes its settings to a file of its own and starts the engine from that, and such an engine never asks Kodi again (config.go, fetchConfiguration):
    # /reload would load the old file and miss our lock, the VPN's address and its port. Without the file it asks Kodi, the way it always did and still can.
    ('plugin.video.elementum', SITE + 'settings_file.py', (
        (b'def write_settings_file():\n    """Collect and write; returns the file path, or None on failure (value-free logging)."""\n',
         b'def write_settings_file():  # ' + HOLD_MARK + b': no file, the engine asks Kodi (as it does when the file cannot be written)\n    return None\n\n\n'
         b'def _write_settings_file():\n    """Collect and write; returns the file path, or None on failure (value-free logging)."""\n'),)),
    ('plugin.video.elementum', SITE + 'rpc.py', (      # the module's one ADDON keeps the values of when it was made: a reload then reads the old ones (PC, 2026-12-26)
        (b"    def GetAllSettings(self):\n        settings = []\n",
         b"    def GetAllSettings(self):  # " + HOLD_MARK + b": what is written now, not what ADDON remembers\n"
         b"        from kodi_six import xbmcaddon\n"
         b"        fresh, written = xbmcaddon.Addon(ADDON_ID), {}\n"
         b"        try:\n"
         b"            import xml.etree.ElementTree as ET\n"
         b"            path = translatePath('special://profile/addon_data/plugin.video.elementum/settings.xml')\n"
         b"            written = {s.get('id'): s.text or s.get('value') or '' for s in ET.parse(path).getroot().iter('setting') if s.get('id')}\n"
         b"        except Exception as _error:\n"
         b"            log.warning('Kodi Windows Elementum: settings file not read (%s)' % type(_error).__name__)\n"
         b"        settings = []\n"),
        (b"                \"option\": option,\n                \"value\": ADDON.getSetting(key)\n",
         b"                \"option\": option,\n                \"value\": written[key] if key in written else fresh.getSetting(key)\n"))),
    ('plugin.video.elementum', SITE + 'navigation.py', (
        (b"    try:\n        data = _json(url)\n",
         b"    _go = True\n"
         b"    try:  # " + HOLD_MARK + b": off on purpose is no error, and one that is coming up is waited for\n" + HOLD_FIND.replace(b'    ', b'        ').replace(b'        ' * 2, b'            ') +
         b"        _go = engine_hold.plugin_may_run(sys.argv)\n"
         b"    except Exception as _error:\n"
         b"        log.warning('Kodi Windows Elementum: %r' % (_error,))\n"
         b"    if not _go:\n"
         b"        _mark_resolution_failed(url, parsed_query)\n"
         b"        return\n\n"
         b"    try:\n        data = _json(url)\n"),)),
    ('repository.elementumorg', 'service.py', (
        (b"import dependencies  # noqa, pylint: disable=unused-import\nfrom lib.service import run\n\nrun()",
         _hold_or_stay_off(b'wait_repo', b"its web server is only for Elementum's own updates") +
         b"if _go:\n    import dependencies  # noqa, pylint: disable=unused-import\n    from lib.service import run\n\n    run()"),)),
)


def patch_engine_hold(addons):
    """Elementum's engine waits for P2P (engine_hold.py). The lines are put into our own copies of Elementum and of its repository, as patch_file_pick does; a second run on the
    same folder changes nothing. Any file that no longer looks as expected stops the build."""
    done = []
    for addon, name, pairs in HOLD_PATCHES:
        path = addons / addon / name
        if addon == 'repository.elementumorg' and not (addons / addon).is_dir():
            continue      # Elementum makes this one itself on the PC the first time it runs; a clean build does not hold it
        data = path.read_bytes()
        if HOLD_MARK in data:
            continue
        for old, new in pairs:
            assert data.count(old) == 1, 'Unexpected %s/%s: %s' % (addon, name, old.decode())
            data = data.replace(old, new)
        compile(data, name, 'exec')
        path.write_bytes(data)
        done.append(addon + '/' + name)
    return done


TALLER = ('1200', '1280')   # the 16:10 and 3:2 canvases ui/screenshape.py declares (1920 wide, same pages, extra height at the bottom)


def desktop_resolutions(extension):
    """Keep the 1920-wide shapes: 1920 x 1080 (the default) and the taller 16:10 / 3:2 canvases screenshape.py adds. The phone skin also declares 3:2, 4:3, 16:10 and wider
    shapes narrower or wider than 1920 units; on a 3:2 window such as a Surface Kodi picked the 1620-wide one and every page, laid out 1920 wide, was cut off at the right
    edge (owner, 2026-12-10), so those go. Owner 2026-12-20: this step ran after screenshape and also removed its 1920-wide canvases, so the package stretched a 16:9 layout
    on the owner's 3:2 screen; they are kept now. Returns the 1920 x 1080 one."""
    main = None
    for resolution in list(extension.findall('res')):
        shape = (resolution.get('folder'), resolution.get('width'), resolution.get('height'))
        if shape == ('1080i', '1920', '1080') and main is None:
            main = resolution
        elif shape[:2] == ('1080i', '1920') and shape[2] in TALLER:
            resolution.set('default', 'false')
        else:
            extension.remove(resolution)
    if main is None:
        raise ValueError('Expected exactly one 1920 x 1080 skin resolution')
    main.set('default', 'true')
    return main


def add_showcache(addons):
    """PC #122: show pages from a saved listing (migration/windows/showcache.py): two lines in TMDb Helper's plugin entry point. Windows package only; the phone keeps its own caches."""
    helper = addons / 'plugin.video.themoviedb.helper' / 'resources'
    entry = helper / 'plugin.py'
    text = entry.read_text(encoding='utf-8')
    old = "    from tmdbhelper.lib.items.router import Router\n"
    if text.count(old) != 1:
        raise ValueError('TMDb Helper plugin.py changed: the saved show listing hook needs a new anchor')
    entry.write_text(text.replace(old, "    import showcache    # PC #122: seasons / episodes from a saved listing\n    if showcache.serve(sys.argv):\n        sys.exit()\n    showcache.install(sys.argv[2][1:])\n" + old, 1), encoding='utf-8')
    shutil.copy2(ROOT / 'migration/windows/showcache.py', helper / 'showcache.py')


def build(output):
    output = Path(output).resolve()
    if ROOT == output or ROOT in output.parents or output.exists():raise ValueError('New outside-checkout output required')
    output.mkdir(parents=True)
    addons = output / 'addons';addons.mkdir()
    locks = {s['id']:s for s in json.loads((ROOT / 'migration/import-inputs/jurial-sources.json').read_text())}
    plan = json.loads((ROOT / 'migration/ios/addon-plan.json').read_text())
    sources=[]
    overlays=ROOT / 'migration/import-overlays'
    # The two Embuary add-ons are helpers of skin.arctic.zephyr.mod, which the PC does not bring; nothing else asks for them (Sir, 2026-12-26: "remove the old widger helpers").
    # 1.4: nor routing, which only Jacktook and the Embuary info helper used (the phone's plan still lists it)
    import provider_addons
    skip={'script.module.routing','script.embuary.helper','script.embuary.info','script.module.pil','inputstream.adaptive','plugin.googledrive','script.module.clouddrive.common','skin.arctic.zephyr.mod','script.kodi.ios.first_run'} | set(provider_addons.WINDOWS_DROPPED)
    for addon in plan['addons']:
        name=addon['id']
        if name.startswith(('xbmc.','kodi.')) or name in skip or (overlays / name).exists():continue
        version=addon['source_version_candidate']
        sources.append(locks.get(name) or {'id':name,'version':version,'url':'https://mirrors.kodi.tv/addons/omega/%s/%s-%s.zip'%(name,name,version),'kind':'zip'})
    receipts=[]
    import windows_fixpacks
    def acquire(spec):
        try:data=review.acquire(spec)
        except Exception as error:raise RuntimeError('Source acquisition failed: '+spec['id']) from error
        windows_fixpacks.save(output,spec['id'],data)
        archive,_,receipt=review.clean_addon(data,spec)
        return archive,receipt
    with concurrent.futures.ThreadPoolExecutor(max_workers=6) as pool:
        for archive,receipt in pool.map(acquire,sources):
            extract(archive,addons);receipts.append(receipt)
    for _,_,archive,receipt in review.drive_archives(output):
        extract(archive,addons);receipts.append(receipt)
    import windows_kept
    published=windows_kept.marks(addons)   # as their makers made them: what differs at the end is ours to keep (windows_kept.py)
    shutil.copytree(overlays / 'plugin.video.kodi.ios.watch',addons / 'plugin.video.kodi.ios.watch',ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    boot=addons / 'service.kodi.ios.bootstrap'
    shared_files.lay(ROOT,boot)
    # Existing auth/presentation integrations remain the same application code.
    from build_customized_ipa import patch_drive, add_drive_direct, patch_trakt, brand_skin
    patch_drive(addons)
    add_drive_direct(addons,os.environ.get('GOOGLE_DESKTOP_CLIENT_ID',''),os.environ.get('GOOGLE_DESKTOP_CLIENT_SECRET',''))
    patch_trakt(addons)
    add_showcache(addons)
    addon_repairs.run(addons,'windows',only=addon_repairs.FIRST)      # the same on every device
    shutil.copy2(ROOT/'migration/windows/native_open.py',boot/'resources/lib/native_open.py')
    shutil.copy2(ROOT/'migration/windows/app_state.py',boot/'resources/lib/app_state.py')   # DEC-WIN-003: no UIKit state on Windows
    shutil.copy2(ROOT/'migration/windows/file_pick.py',boot/'resources/lib/file_pick.py')   # answers Elementum's Files: list (patch_file_pick)
    shutil.copy2(ROOT/'migration/windows/engine_hold.py',boot/'resources/lib/engine_hold.py')   # Elementum off until P2P is on (patch_engine_hold)
    # The source fallback (provider_fallback_hooks.download_follow) loads the Deck picker from the bootstrap's own lib, as on the phone (build_customized_ipa.add_deck_picker). Without it every
    # Windows download died with "[Errno 2] No such file or directory ... deck_picker.py" (found live on beta 5, 2026-12-22).
    from build_customized_ipa import deck_page_files
    shutil.copy2(ROOT/'migration/deck-picker/deck_picker.py',boot/'resources/lib/deck_picker.py')
    for rel,data in deck_page_files().items():
        dest=boot/'resources/skins/Default'/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
    # The complete upstream Windows client owns its callback and native daemon.
    spec=json.loads((ROOT / 'migration/windows/elementum.json').read_text())
    data=windows_sources.take(spec)
    extract(data,addons)
    published['plugin.video.elementum']=windows_kept.mark(addons/'plugin.video.elementum')
    # Burst (Elementum's search providers), the same pinned version the phone ships. Without it Elementum asks Kodi to install it from a local repository at
    # every start, Kodi shows a confirm window and the first start sat at "Checking the app files" for three minutes (owner's log, 2026-12-10).
    add_burst(addons,receipts,output)
    add_youtube(addons,receipts,published)
    # Upstream's Windows archive also contains platform-detection test libraries
    # for Android/Linux/macOS. Keep only the Windows x64 detector in this copy.
    detectors=addons/'plugin.video.elementum/resources/site-packages/platform_detect/libraries'
    if detectors.exists():
        for folder in detectors.iterdir():
            if folder.is_dir() and folder.name!='windows_x64':shutil.rmtree(folder)
    settings=addons/'plugin.video.elementum/resources/settings.xml'
    tree=ET.parse(settings)
    for node in tree.getroot().iter('setting'):
        if node.get('id')=='remote_port':node.set('default','18220')
        if node.get('id')=='local_port':node.set('default','18221')
    tree.write(settings,encoding='utf-8',xml_declaration=True)
    patch_file_pick(addons)
    patch_engine_hold(addons)
    receipts.append({'id':'plugin.video.elementum',**spec})
    # The Deck page's dark backdrop and close button are Elementum's own pictures (build_customized_ipa.add_deck_picker copies them the same way); without them the page showed see-through over Home.
    for rel in ('AddonWindow/white.png','Button/close.png'):
        source=addons/'plugin.video.elementum/resources/skins/Default/media'/rel
        if source.is_file():
            dest=boot/'resources/skins/Default/media'/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(source,dest)
    from fetch_elementum_inputs import git_modules
    native_lock=json.loads((ROOT / 'migration/elementum-ios/source-lock.json').read_text())
    git_modules(native_lock['modules'],addons)
    provider_lock=provider_addons.windows_lock()
    inputs=output / 'provider-inputs';provider_addons.run(inputs,lock=provider_lock)
    provider_receipt=provider_addons.install(inputs,addons,boot,lock=provider_lock)
    import addon_own_paths
    addon_repairs.run(addons,'windows',only=addon_repairs.OWN_PATHS)      # built-in add-ons find their own files; a new place in a new version stops the build here
    addon_own_paths.check(addons)
    import addon_signins
    addon_signins.run(addons,boot / 'payload')      # the app's debrid sign-ins reach the built-in add-ons while they run
    claimed=claimed_names(addons)
    if claimed:raise ValueError('A library would hide installed add-ons\' own folders: '+', '.join(claimed))
    # Only generator configuration from the sanitized checked-in seed is consumed.
    seed=output / 'generator-seed'
    for name in (SKIN,'script.skinvariables'):
        shutil.copytree(ROOT / 'migration/ios/userdata/addon_data' / name, seed / 'addon_data' / name)
        # The same sanitized settings travel in the add-on: the service applies them to the PC's own profile once (service.seed_skin). Without them the
        # profile had no hero list paths and none of the skin switches Home's rows depend on (owner log dffb9f9e: "still no rows on home movie or tv").
        shutil.copytree(ROOT / 'migration/ios/userdata/addon_data' / name, boot / 'seed/addon_data' / name)
    sys.path.insert(0,str(boot / 'resources/lib'))
    import portrait,navigation
    skin=addons / SKIN
    portrait.SPORTS_TAB=True;navigation.patch_skin(skin);portrait.build(skin,seed);brand_skin(skin)
    import skin_number;skin_number.check(skin)
    import importlib.util
    # Every desktop screen (Home, pages, sheets, player, tab bar), the same steps the rig uses.
    import windows_apply_ui
    windows_apply_ui.apply(skin)
    for folder in (seed, boot / 'seed'):          # the same menu travels in the settings seed
        windows_apply_ui.drop_videos_entry(folder / 'addon_data/script.skinvariables/nodes' / SKIN)
    tree=ET.parse(skin / 'addon.xml')
    extension=tree.getroot().find("extension[@point='xbmc.gui.skin']")
    desktop_resolutions(extension)
    tree.write(skin / 'addon.xml',encoding='utf-8',xml_declaration=True)
    addon_repairs.check(addons,'windows')
    receipt={'schema':1,'sources':receipts,'providers':provider_receipt,'changed':windows_kept.changed(published,addons,receipts),
             'fixture_metadata':False,'ios_native_libraries':False,'accounts_included':False,
             'native_python_module_sources':native_lock['modules'],
             'google_client_configured':bool(os.environ.get('GOOGLE_DESKTOP_CLIENT_ID') and os.environ.get('GOOGLE_DESKTOP_CLIENT_SECRET'))}
    (output / 'payload-provenance.json').write_text(json.dumps(receipt,indent=2),encoding='utf-8')
    return addons


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();print(build(args.output))

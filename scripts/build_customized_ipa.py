"""Bundle the validated configuration in an isolated official app; no native patching."""
import argparse,contextlib,hashlib,io,json,os,plistlib,shutil,subprocess,sys,xml.etree.ElementTree as ET,zipfile
from pathlib import Path
from build_unsigned_ipa import build as unsigned,validate_staging
import ios_portrait
import provider_addons
from import_runtime.safe_import import validate_bundle,digest
import importlib.util
import addon_repairs
import shared_files
ROOT=Path(__file__).resolve().parents[1]
SHARED=shared_files.boot(ROOT)/'resources/lib'      # by ROOT: the Android packer runs this file from its own changed copy
_spec=importlib.util.spec_from_file_location('ipa_bootstrap_helpers',SHARED/'bootstrap.py')
_helpers=importlib.util.module_from_spec(_spec);_spec.loader.exec_module(_helpers)
tree_digest=_helpers.tree_digest
_navspec=importlib.util.spec_from_file_location('ipa_navigation',SHARED/'navigation.py')
_nav=importlib.util.module_from_spec(_navspec);_navspec.loader.exec_module(_nav)
BOOT='service.kodi.ios.bootstrap'
OLD_SKIN='skin.arctic.fuse.3'
PRODUCT_SKIN='skin.arctic.fuse.3'

def rekey_skin(addonroot):
 """Retain the ID supported by the pinned executable; branding is separate."""
 source=Path(addonroot)/OLD_SKIN
 if not source.is_dir():raise ValueError('Missing packaged skin')
 if ET.parse(source/'addon.xml').getroot().get('id')!=OLD_SKIN:
  raise ValueError('Unexpected upstream skin identity')
 if any(path.is_symlink() for path in source.rglob('*')):
  raise ValueError('Skin symlink refused')
 return source

def require_native_skin_support(app):
 """Check that the pinned executable recognizes the retained internal skin ID."""
 app=Path(app);name=plistlib.loads((app/'Info.plist').read_bytes())['CFBundleExecutable']
 if PRODUCT_SKIN.encode() not in (app/name).read_bytes():
  raise ValueError('iOS executable lacks the supported internal skin ID')
# Drive requests need bounded timeouts and the existing iOS TLS compatibility path
# (TMDb Helper's requests work). Requests now step through certifi, TLS 1.2 only, then Kodi's own curl stack,
# keeping the first that works; the iPhone menu's network diagnostics records which one that is.
TLS=b'''

_tls_contexts = {}
_tls_mode = 0


def tls_context(mode=None):
    """Kodi iOS: certifi's CA bundle when available; mode 1 also caps the handshake at TLS 1.2."""
    import ssl
    mode = min(_tls_mode, 1) if mode is None else mode
    if mode not in _tls_contexts:
        try:
            import certifi
            context = ssl.create_default_context(cafile=certifi.where())
        except Exception:
            context = ssl.create_default_context()
        if mode == 1:
            context.maximum_version = ssl.TLSVersion.TLSv1_2
        _tls_contexts[mode] = context
    return _tls_contexts[mode]


def _is_tls_error(e):
    import ssl
    return isinstance(e, ssl.SSLError) or isinstance(getattr(e, 'reason', None), ssl.SSLError)


class _KodiResponse(object):
    """The small part of an urllib response that Request uses, for a body fetched by Kodi."""
    def __init__(self, url, body):
        import email.message
        import io
        self._url = url
        self._body = io.BytesIO(body)
        self._info = email.message.Message()

    def getcode(self):
        return 200

    def info(self):
        return self._info

    def geturl(self):
        return self._url

    def read(self, size=-1):
        return self._body.read(size)

    def close(self):
        self._body.close()


def _kodi_open(req):
    # Kodi's curl handles TLS itself. Copy to a temp file: xbmcvfs.File.readBytes() returns nothing when a
    # response has no Content-Length (for example, GitHub API responses).
    import base64
    import os
    import urllib.parse
    import uuid
    import xbmcvfs
    options = dict((name.lower(), value) for name, value in req.header_items())
    if req.data is not None:
        data = req.data if isinstance(req.data, bytes) else Utils.encode(req.data)
        options['postdata'] = base64.b64encode(data).decode('ascii')
        options.setdefault('content-type', 'application/x-www-form-urlencoded')
    url = req.full_url + ('|' + urllib.parse.urlencode(options) if options else '')
    temp = xbmcvfs.translatePath('special://temp/clouddrive-%s.http' % uuid.uuid4().hex)
    try:
        if not xbmcvfs.copy(url, temp):
            raise RuntimeError('Kodi network request failed: ' + urllib.parse.urlsplit(req.full_url).netloc)
        with open(temp, 'rb') as f:
            body = f.read()
    finally:
        if os.path.exists(temp):
            os.remove(temp)
    return _KodiResponse(req.full_url, body)


def _open_url(req, timeout=None):
    global _tls_mode
    first = None
    for mode in range(_tls_mode, 3):
        try:
            response = _kodi_open(req) if mode == 2 else urllib.request.urlopen(req, timeout=timeout or 30, context=tls_context(mode))
        except Exception as e:
            if not _is_tls_error(e):
                raise
            first = first or e
            Logger.notice('TLS transport %d failed: %s' % (mode, e))
            continue
        if mode != _tls_mode:
            Logger.notice('Using TLS transport %d after: %s' % (mode, first))
            _tls_mode = mode
        return response
    raise first
'''
# The iOS watch menu searches Drive for a title: no drive id needed (first signed-in drive) and no typing.
SEARCH=b'''    def _search(self, driveid=None, item_driveid=None, item_id=None, query=None):
        if not driveid:
            drives = [drive['id'] for account in self.get_accounts().values() for drive in account['drives']]
            if not drives:
                self._dialog.ok(self._addon_name, 'Sign in to Google Drive first: open Google Drive and choose "Add an account".')
                return
            driveid = drives[0]
        self.get_provider().configure(self._account_manager, driveid)
        query = query or self._dialog.input('''
DRIVE_COMMON='script.module.clouddrive.common/'
DRIVE_SERVICE_FILTER = b"""        if type(services) != list:
            services = [services]
        if KodiUtils.get_addon_setting('ios_extra_services') != 'true':
            # Preserve existing exports and source/favourite integrations; trim only unused workers.
            def needed(service):
                if service.name == 'download':
                    return True
                try:
                    if service.name == 'export':
                        return bool(service.export_manager.get_exports())
                    ports = ['8585', '8587', str(KodiUtils.get_addon_setting('port_directory_listing'))]
                    for name in ('sources.xml', 'favourites.xml'):
                        try:
                            with open(KodiUtils.translate_path('special://profile/' + name), encoding='utf-8') as saved:
                                text = saved.read()
                            if any(':' + port + '/' in text for port in ports if port):
                                return True
                        except FileNotFoundError:
                            pass
                    return False
                except Exception:
                    return True  # unknown configuration must retain the existing integration
            services = [service for service in services if needed(service)]
            if not services:
                return
"""

DRIVE_PATCHES=[('clouddrive/common/remote/request.py',b'response = urllib.request.urlopen(req, timeout=self.timeout) if self.timeout else urllib.request.urlopen(req)\n',b'response = _open_url(req, self.timeout)\n'),
 # Owner (2026-11-29): the sign-in dialog shows a QR code and a code, but a phone cannot scan its own screen. An "Open link" button (1004, next to Cancel) opens the page the QR code points to, which
 # carries the Google consent address, in Safari (open_url.py, framework r9). Coming back to Kodi resumes the wait for sign-in.
 ('clouddrive/common/ui/dialog.py',b"    def onClick(self, control_id):\n        if control_id == self._cancel_btn_control:\n            self.canceled = True\n            self.close()\n    \n    def onAction(self, action):\n        if action.getId() == xbmcgui.ACTION_PREVIOUS_MENU or action.getId() == xbmcgui.ACTION_NAV_BACK:\n            self.canceled = True\n        super(QRDialogProgress, self).onAction(action)",
  b"    def onClick(self, control_id):\n        if control_id == self._cancel_btn_control:\n            self.canceled = True\n            self.close()\n        elif control_id == 1004:\n            import xbmc\n            self.setProperty('KodiIOS.opened', 'true')\n            xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,open_url,url=%s)' % (getattr(self, 'open_link', None) or self.qr_code))\n        elif control_id == 1005:\n            self.canceled = True\n            self.close()\n        elif control_id == 1006:\n            import xbmc\n            self.canceled = True\n            self.close()\n            xbmc.executebuiltin('AlarmClock(drivesignin,RunPlugin(plugin://plugin.googledrive/?action=_add_account&content_type=video),00:02,silent)')\n    \n    def onAction(self, action):\n        if action.getId() == xbmcgui.ACTION_PREVIOUS_MENU or action.getId() == xbmcgui.ACTION_NAV_BACK:\n            self.canceled = True\n        super(QRDialogProgress, self).onAction(action)"),
 ('resources/skins/default/1080i/pin-dialog.xml',b"        <!-- Cancel button -->\n",
  b"        <!-- Remind me later (the Kodi iOS app): closes the page; the Settings setup card keeps the item until it is done -->\n        <control type=\"button\" id=\"1005\">\n            <left>210</left>\n            <top>350</top>\n            <width>300</width>\n            <height>100</height>\n            <font>font12_title</font>\n            <textcolor>FFFFFFFF</textcolor>\n            <label>Remind me later</label>\n            <align>center</align>\n            <aligny>center</aligny>\n        </control>\n        <!-- Open link button (the Kodi iOS app: a phone cannot scan its own QR code) -->\n        <control type=\"button\" id=\"1004\">\n            <left>530</left>\n            <top>350</top>\n            <width>300</width>\n            <height>100</height>\n            <font>font12_title</font>\n            <textcolor>FFFFFFFF</textcolor>\n            <label>Open link</label>\n            <align>center</align>\n            <aligny>center</aligny>\n        </control>\n        <!-- Cancel button -->\n"),

 # Owner (2026-11-29): the sign-in page in the app's style (signin_dialogs.py draws IOSSignInDrive.xml). The code and the time left reach it as window properties; if the skin file is missing the plain dialog still opens.
 ('clouddrive/common/ui/dialog.py',b'        return QRDialogProgress("pin-dialog.xml", KodiUtils.get_common_addon_path(), "default", heading=heading, qr_code=qr_code, line1=line1, line2=line2, line3=line3)',
  b'        try:\n            import xbmcaddon\n            assert qr_code.startswith("https://accounts.google.com/")      # OneDrive and Dropbox: the plain page, ours is drawn for Google\n            return QRDialogProgress("IOSSignInDrive.xml", xbmcaddon.Addon("service.kodi.ios.bootstrap").getAddonInfo("path"), "Default", "1080i", heading=heading, qr_code=qr_code, line1=line1, line2=line2, line3=line3)\n        except Exception:\n            return QRDialogProgress("pin-dialog.xml", KodiUtils.get_common_addon_path(), "default", heading=heading, qr_code=qr_code, line1=line1, line2=line2, line3=line3)'),
 ('clouddrive/common/ui/dialog.py',b'        self.getControl(self._heading_control).setLabel(self.heading)\n',b"        self.getControl(self._heading_control).setLabel(self.heading)\n        if self.qr_code.startswith('https://accounts.google.com/'):\n            self.setProperty('KodiIOS.direct', 'true')\n            self.setProperty('KodiIOS.code', 'G o o g l e')\n        else:\n            self.setProperty('KodiIOS.code', ' '.join(self.qr_code.rsplit('/', 1)[-1]))\n"),
 ('clouddrive/common/remote/request.py',b'import urllib\n',b'import urllib\n'+TLS),
 ('clouddrive/common/service/upstream.py',b'import urllib.parse\n',b'import urllib.parse\n\nfrom clouddrive.common.remote.request import tls_context\n'),
 ('clouddrive/common/service/upstream.py',b'self._context = ssl.create_default_context()',b'self._context = tls_context()'),
 ('clouddrive/common/ui/addon.py',b"    def _search(self, driveid, item_driveid=None, item_id=None):\n        self.get_provider().configure(self._account_manager, driveid)\n        query = self._dialog.input(",SEARCH),
 # Roadmap 1E.3: of the add-on's four services only 'download' (the stream proxy) is used here. 'source' (a directory
 # listing server on port 8585 for "use as a Kodi source"), 'export' (STRM export scheduler, wakes every minute) and
 # 'player' (subtitles for that source) start only when the add-on's setting ios_extra_services is true.
 ('clouddrive/common/service/utils.py',b"        if type(services) != list:\n            services = [services]\n",DRIVE_SERVICE_FILTER),
 ('addon.xml',b'<import addon="script.module.pyqrcode"/>',b'<import addon="script.module.pyqrcode"/>\n\t\t<import addon="script.module.certifi"/>')]

def add_drive_direct(addonroot,client_id='',client_secret=''):
 """Puts google_direct.py (the phone's own Google sign-in) into the Drive add-on's common module, and with a client the owner made (Google Cloud, a desktop-app client) the
 google_direct.json it reads. Without a client, sign-in reports that this build is not configured. Returns receipt lines (never the secret)."""
 folder=addonroot/DRIVE_COMMON/'clouddrive/common/remote'
 if not folder.is_dir():return []
 source=(SHARED/'google_direct.py').read_bytes();receipt=[]
 target=folder/'google_direct.py';assert not target.exists(),'Unexpected google_direct.py in the Drive add-on';target.write_bytes(source)
 receipt.append({'path':'addons/'+DRIVE_COMMON+'clouddrive/common/remote/google_direct.py','after_sha256':digest(source)})
 client_id,client_secret=client_id.strip(),client_secret.strip()      # the value kept at GitHub may end with a line break (run 53160292118); the app strips it too
 if client_id and client_secret:
  config=json.dumps({'client_id':client_id,'client_secret':client_secret}).encode();(folder/'google_direct.json').write_bytes(config)
  receipt.append({'path':'addons/'+DRIVE_COMMON+'clouddrive/common/remote/google_direct.json','note':'client id and secret present (value not recorded)'})
 return receipt

def patch_drive(addonroot):
 from drive_direct_patch import replacements
 files={}
 for name,old,new in DRIVE_PATCHES + replacements(addonroot/DRIVE_COMMON):
  path=addonroot/DRIVE_COMMON/name;files.setdefault(name,(path,path.read_bytes()))[1]
  data=path.read_bytes();assert data.count(old)==1,'Unexpected Drive source: '+name
  path.write_bytes(data.replace(old,new))
 return [{'path':'addons/'+os.path.normpath(DRIVE_COMMON+name),'before_sha256':digest(before),'after_sha256':digest(path.read_bytes())} for name,(path,before) in files.items()]

def patch_trakt(addonroot):
 """Trakt's sign-in dialog as the app's page (trakt_patch.py): script.trakt is inside the app here (read-only on the phone: the run-time check logged PermissionError, build 829), so the one line is changed while building."""
 folder=addonroot/'script.trakt'
 if not folder.is_dir():return []
 import sys
 lib=str(SHARED)
 if lib not in sys.path:sys.path.insert(0,lib)
 import trakt_patch
 path=folder/trakt_patch.RELATIVE;before=path.read_bytes()
 result=trakt_patch.apply(str(folder))
 assert result in ('patched','already'),'Unexpected Trakt source: '+result
 entries=[{'path':'addons/script.trakt/'+trakt_patch.RELATIVE.replace(os.sep,'/'),'before_sha256':digest(before),'after_sha256':digest(path.read_bytes())}]
 dispatch=folder/'resources/lib/service.py';before=dispatch.read_bytes()
 dispatch.write_bytes(trakt_patch.patch_dispatch(before))
 entries.append({'path':'addons/script.trakt/resources/lib/service.py','before_sha256':digest(before),'after_sha256':digest(dispatch.read_bytes())})
 return entries

def repair_sources(addonroot):
 """{path: digest} of every file of the add-ons that addon_repairs.py changes."""
 return {p.relative_to(addonroot).as_posix():digest(p.read_bytes()) for id in sorted({a for r in addon_repairs.REPAIRS for a in r.addons}) for p in sorted((addonroot/id).rglob('*')) if p.is_file()}

def repair_receipt(addonroot,before,receipt):
 """The receipt with what the repairs changed since `before`: build() compares every packed file with the bundle and would stop at a change that is not written down.
 A file an earlier patch had changed already keeps its first digest, the bundle's; after_sha256 None: the file was taken out."""
 after=repair_sources(addonroot);receipt=[dict(e) for e in receipt];known={e['path'].replace(os.sep,'/'):e for e in receipt}
 assert not set(after)-set(before),'A repair added a file'
 for name,was in before.items():
  if after.get(name)==was:continue
  if 'addons/'+name in known:known['addons/'+name]['after_sha256']=after.get(name)
  else:receipt.append({'path':'addons/'+name,'before_sha256':was,'after_sha256':after.get(name)})
 return receipt

# Roadmap 1E.2: Kodi's build ships ~200 add-ons; Kodi scans every addon.xml at launch and each binary add-on carries its own
# dylib (about 230 MB unpacked of 850 MB). This app plays video: it never uses PVR clients, music-tracker audio decoders,
# game cores, visualisations, screensavers (except Kodi's built-in black/dim), the audio rippers, rare image decoders,
# RTMP or SFTP. Kept on purpose: kodi.binary.* (API definitions), inputstream.adaptive/ffmpegdirect, imagedecoder.heif,
# peripheral.joystick, game.controller.* (controller profiles), vfs.rar/libarchive (Elementum packs), metadata.*.
PRUNE_PREFIXES=('pvr.','audiodecoder.','game.libretro','visualization.','screensaver.','audioencoder.','imagedecoder.mpo','imagedecoder.raw','inputstream.rtmp','vfs.sftp')
PRUNE_KEEP=('screensaver.xbmc.builtin.black','screensaver.xbmc.builtin.dim','audioencoder.kodi.builtin.aac','audioencoder.kodi.builtin.wma')

def prune_unused_addons(addonroot,manifest=None):
 """Delete the unused binary add-ons from the staged AppHome/addons. Refuses to remove one that another add-on needs
 (a non-optional <import>) or that the system manifest enables outright. Returns the removed ids."""
 addonroot=Path(addonroot)
 removed=sorted(d.name for d in addonroot.iterdir() if d.is_dir() and d.name.startswith(PRUNE_PREFIXES) and d.name not in PRUNE_KEEP)
 doomed=set(removed)
 if manifest:
  enabled={a.text for a in ET.parse(manifest).getroot().findall('addon') if a.get('optional')!='true'}
  assert not doomed&enabled,'System manifest needs a pruned add-on: '+', '.join(sorted(doomed&enabled))
 for d in addonroot.iterdir():
  if not d.is_dir() or d.name in doomed or not (d/'addon.xml').is_file():continue
  needed=[i.get('addon') for i in ET.parse(d/'addon.xml').getroot().findall('requires/import') if i.get('optional')!='true' and i.get('addon') in doomed]
  assert not needed,'%s needs a pruned add-on: %s'%(d.name,', '.join(needed))
 for name in removed:shutil.rmtree(addonroot/name)
 return removed

ELEMENTUM='plugin.video.elementum';BURST='script.elementum.burst'
# The engine cannot run as a separate program on iOS, so the add-on's own library mode loads it in-process
# from the app's Frameworks/elementum.framework (built by migration/elementum-ios/build-ios-engine.sh).
ELEMENTUM_IOS=b'''def ios_engine():
    # Kodi-iOS: the engine ships inside the app as Frameworks/elementum.framework and runs in Kodi's process.
    global log_path
    global custom_path
    binary_platform.update(os="ios", arch="arm64", fork=False)
    app = translatePath("special://xbmc/").rstrip("/")
    while app and not app.endswith(".app") and os.path.dirname(app) != app:
        app = os.path.dirname(app)
    framework = os.path.join(app, "Frameworks", "elementum.framework")
    custom_path = get_addon_profile_dir().rstrip("/")
    if not os.path.isdir(custom_path):
        os.makedirs(custom_path)
    log_path = os.path.join(custom_path, "elementum.log")
    ios_follow_container()
    if ios_failed_starts() >= 2:
        # Two starts in a row took Kodi down with them: skip the engine so Kodi stays usable, and put what the
        # engine wrote into kodi.log, where the log uploader finds it. "Retry Elementum engine" clears the marker.
        for name in ("elementum.log", "elementum-stderr.log"):
            try:
                with open(os.path.join(custom_path, name), errors="replace") as f:
                    log.error("Elementum engine stopped Kodi on its last start. %s (end):\\n%s" % (name, f.read()[-8000:]))
            except Exception:
                pass
        xbmc.executebuiltin("Notification(Elementum,Engine stopped Kodi last time - not started,10000)")
        # Performance pass: skip this one start only. The marker used to stay, so the engine stayed off at every
        # later start until "Retry Elementum engine" (the owner's log: iOS ending the app twice while the engine was
        # starting left Elementum off; playing and downloading with it then did nothing).
        try:
            os.remove(os.path.join(custom_path, "engine-starting"))
        except OSError:
            pass
        return False, False
    if not os.path.isfile(os.path.join(framework, "elementum")):
        log.error("Elementum engine not found at %s" % framework)
        return False, False
    return framework, os.path.join(framework, "elementum")

def ios_follow_container():
    # iOS gives the app a new data folder (.../Data/Application/<UUID>/) when it is reinstalled, so folders saved
    # as full paths point at the old one ("Cannot write to download location"). Before the engine reads its
    # settings, move every Elementum folder setting to the current data folder and make sure the folder exists.
    import re
    pattern = r"/Data/Application/[0-9A-Fa-f-]{36}/"
    here = re.search(pattern, translatePath("special://home/"))
    if not here:
        return
    for key in ("download_path", "completed_movies_path", "completed_shows_path", "library_path", "torrents_path"):
        value = ADDON.getSetting(key)
        fixed = re.sub(pattern, here.group(0), value)
        if fixed != value:
            ADDON.setSetting(key, fixed)
            log.info("Kodi-iOS: %s followed the app's data folder to %s" % (key, fixed))
        if fixed and here.group(0) in fixed:
            try:
                os.makedirs(fixed, exist_ok=True)
            except OSError as e:
                log.error("Kodi-iOS: cannot create %s: %s" % (fixed, e))

def ios_failed_starts():
    # How many starts in a row never got the engine answering (a Go panic aborts the whole app).
    try:
        with open(os.path.join(custom_path, "engine-starting")) as f:
            return int(f.read().strip() or 1)
    except (IOError, OSError, ValueError):
        return 0

def ios_crash_guard():
    # Marks the start until the engine answers (or Kodi closes normally); a panic in Go aborts the whole app
    # before Python can react, so the next start sees the marker. One such start is retried; the engine is only
    # skipped after two in a row. The engine's own crash output goes to stderr: keep it in a file.
    marker = os.path.join(custom_path, "engine-starting")
    with open(marker, "w") as f:
        f.write(str(ios_failed_starts() + 1))
    try:
        err = os.path.join(custom_path, "elementum-stderr.log")
        mode = "ab" if os.path.exists(err) and os.path.getsize(err) < 1000000 else "wb"
        stream = open(err, mode)
        stream.write(("\\n--- engine start %s ---\\n" % time.strftime("%Y-%m-%d %H:%M:%S")).encode())
        stream.flush()
        os.dup2(stream.fileno(), 2)
    except Exception as e:
        log.error("Could not keep Elementum's crash output: %s" % e)

    def clear():
        # Closing Kodi (or iOS ending it) soon after opening is not a failed start: only a start that never
        # reached a running engine counts.
        monitor = xbmc.Monitor()
        for _ in range(60):
            if monitor.waitForAbort(2):
                break
            try:
                urllib_request.urlopen(ELEMENTUMD_HOST + "/", timeout=2).close()
                break
            except Exception as e:
                if getattr(e, "code", None):
                    break  # an HTTP answer: the engine is up
        try:
            os.remove(marker)
        except OSError:
            pass
    threading.Thread(target=clear).start()

'''
ELEMENTUM_PATCHES=[('resources/site-packages/elementum/daemon.py',b'def get_elementum_binary():\n',ELEMENTUM_IOS+b'def get_elementum_binary():\n'),
 ('resources/site-packages/elementum/daemon.py',b'    binary_platform = get_platform()\n\n    binary = "elementum"',b'    binary_platform = get_platform()\n    if xbmc.getCondVisibility("System.Platform.IOS"):\n        return ios_engine()\n\n    binary = "elementum"'),
 ('resources/site-packages/elementum/daemon.py',b'    proc = None\n    if force_library != u"true":',b'    if binary_platform.get("os") == "ios":\n        force_library = u"true"\n        elementum_library = "elementum"\n        ios_crash_guard()\n\n    proc = None\n    if force_library != u"true":'),
 ('resources/site-packages/elementum/daemon.py',b'proc = start_elementumd(monitor, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)',b'proc = start_elementumd(monitor, **({"stdout": subprocess.PIPE, "stderr": subprocess.STDOUT} if hasSubprocess else {}))'),
 # The Deck's "Choose a version" page (migration/deck-picker) sits in front of Elementum's link dialog, as on the Deck.
 ('resources/site-packages/elementum/rpc.py',b'        title_encoded = "%s %s" % (getLocalizedLabel(title), toUtf8(subject))\n\n        # For Kodi <= 16\n',
  b'        title_encoded = "%s %s" % (getLocalizedLabel(title), toUtf8(subject))\n        try:  # DECK-ELEMENTUM\n            from elementum import deck_picker\n            _deck_choice = deck_picker.run(title_encoded, items)\n            if _deck_choice is not None:\n                return _deck_choice\n        except Exception:\n            pass\n\n        # For Kodi <= 16\n'),
 # iOS closes the app's listening sockets while it is in the background: Elementum's RPC server thread then died on
 # "[Errno 9] Bad file descriptor" (owner's log, ISSUE-068) and Elementum could no longer show its dialogs until Kodi
 # restarted. Serve again with a new server until Kodi exits (Kodi's own JSON-RPC server already does this).
 ('resources/site-packages/elementum/rpc.py',b"""def server_thread():
    try:
        bjsonrpc.bjsonrpc_options['threaded'] = True
        s = bjsonrpc.createserver(host="0.0.0.0", port=JSONRPC_EXT_PORT, handler_factory=ElementumRPCServer)
        log.info("elementum: starting jsonrpc service")
        s.serve()
        log.info("elementum: exiting jsonrpc service")
    except Exception:
        import traceback
        map(log.error, traceback.format_exc().split("\\n"))
        raise
""",b"""def server_thread():
    # KODI-IOS: serve again after iOS closed the socket in the background (Errno 9), until Kodi exits.
    monitor = xbmc.Monitor()
    while not monitor.abortRequested():
        try:
            bjsonrpc.bjsonrpc_options['threaded'] = True
            s = bjsonrpc.createserver(host="0.0.0.0", port=JSONRPC_EXT_PORT, handler_factory=ElementumRPCServer)
            log.info("elementum: starting jsonrpc service")
            s.serve()
            log.info("elementum: exiting jsonrpc service")
        except Exception as e:
            log.info("elementum: jsonrpc service stopped (%s), starting it again" % e)
        if monitor.waitForAbort(1):
            break
"""),
 # The engine thread only starts where Elementum can fork; on iOS it runs in-process (library mode) instead.
 ('resources/site-packages/elementum/service.py',b'    if not ONLY_CLIENT and PLATFORM["fork"]:',b'    if not ONLY_CLIENT and (PLATFORM["fork"] or PLATFORM.get("os") == "ios"):'),
 # Performance 1E.1: on iOS the engine waits until something asks for it (Download, an automatic episode download,
 # an Elementum play request: elementum_engine.ensure sets KodiIOS.ElementumEngine on the Home window) or until
 # the download folder holds files (a torrent still seeding or waiting for Drive). Not started at every launch.
 ('resources/site-packages/elementum/service.py',b'def run():\n',b'''def kios_engine_thread(monitor):
    # KODI-IOS-LAZY-ENGINE: start the engine when it is wanted, not at launch.
    import os
    import xbmcaddon
    import xbmcgui
    try:
        from xbmcvfs import translatePath
    except ImportError:
        translatePath = xbmc.translatePath

    def wanted():
        if xbmcgui.Window(10000).getProperty("KodiIOS.ElementumEngine") == "1":
            return True
        try:
            folder = translatePath(xbmcaddon.Addon("plugin.video.elementum").getSetting("download_path") or "")
            return bool(folder) and os.path.isdir(folder) and bool(os.listdir(folder))
        except Exception:
            return True

    if PLATFORM.get("os") == "ios":
        waiter = xbmc.Monitor()
        log.info("elementum: engine waits until it is needed")
        while not wanted():
            if waiter.waitForAbort(0.5):
                return
        log.info("elementum: engine wanted, starting it")
    elementumd_thread(monitor)


def run():
'''),
 ('resources/site-packages/elementum/service.py',b'threading.Thread(target=elementumd_thread, args=[monitor])',b'threading.Thread(target=kios_engine_thread, args=[monitor])'),
 ('resources/site-packages/elementum/osarch.py',b'    if global_platform:\n',b'    if xbmc.getCondVisibility("System.Platform.IOS"):\n        ret.update(os="ios", arch="arm64", fork=False)\n        return ret\n\n    if global_platform:\n')]

# Inspect initial /play requests AND source-picker redirects before either reaches the local downloader.
ELEMENTUM_CLOUD=b"""def _kodi_engine():
    # The engine is not started at launch (performance 1E.1): the first request that needs it starts it.
    import sys
    from xbmcvfs import translatePath
    lib=translatePath('special://xbmc/addons/service.kodi.ios.bootstrap/resources/lib')
    if lib not in sys.path:sys.path.insert(0,lib)
    import elementum_engine
    elementum_engine.ensure_here()

def _kodi_cloud(url):
    import sys
    from xbmcvfs import translatePath
    lib=translatePath('special://xbmc/addons/service.kodi.ios.bootstrap/resources/lib')
    if lib not in sys.path:sys.path.insert(0,lib)
    import elementum_cloud
    return elementum_cloud.route(url)

"""
# Owner log f5a1b4a0 / 08ac8a87 (2026-11-30): the engine could not open its port at three launches in a row ("listen tcp :65220: bind: address already in use") while a connect to
# 127.0.0.1:65220 was refused, so nothing was listening: iOS hands 49152-65535 to outgoing connections, 65220 and 65221 are in that range, and an outgoing socket of the phone held the
# port. The engine's two ports move below that range (the app's own code reads elementum_engine.PORT; bootstrap.elementum_ports moves a phone that already saved the old ones).
ELEMENTUM_PATCHES += [
 ('resources/settings.xml',b'<setting id="local_port" label="30409" type="number" default="65221" />',b'<setting id="local_port" label="30409" type="number" default="18221" />'),
 ('resources/settings.xml',b'<setting id="remote_port" label="30410" type="number" default="65220" />',b'<setting id="remote_port" label="30410" type="number" default="18220" />')]
ELEMENTUM_PATCHES += [
 ('resources/site-packages/elementum/navigation.py',b'def _json(url):\n',ELEMENTUM_CLOUD+b'def _json(url):\n    if _kodi_cloud(url):return None\n    _kodi_engine()\n'),
 ('resources/site-packages/elementum/navigation.py',b'        if response.code == 300:\n',b'        if location and _kodi_cloud(location):return None\n        if response.code == 300:\n')]

# Kodi-iOS source check (service.kodi.ios.bootstrap/resources/lib/source_match.py) inside Burst, where every provider's
# results arrive: a torrent of another title ("Fall" 2026 for "Fall" 2022) never reaches Elementum, so its dialog, its
# auto-pick ("silent") plays and downloads only get the title asked for. Burst 0.0.104 (migration/elementum-ios/source-lock.json).
BURST_HELPERS=b"""# KODI-IOS-SOURCE-MATCH r1: only torrents of the title Elementum asked for (service.kodi.ios.bootstrap source_match.py)
_kios = {}


def _kios_start(payload, method):
    _kios.clear()
    _kios.update(payload=payload, method=method, hidden=[], exp=None, ready=False)
    _kios_trial('began')
    Thread(target=_kios_expect).start()    # TMDb while the providers search, not after them


def _kios_trial(what):
    # A version that updated itself is on trial until a search gets through (addon_trial.py); otherwise this does nothing.
    try:
        import sys
        lib = xbmcvfs_path('special://xbmc/addons/service.kodi.ios.bootstrap/resources/lib')
        if lib not in sys.path:
            sys.path.append(lib)
        import addon_trial
        addon_trial.saw('script.elementum.burst', what)
    except Exception:
        pass


def xbmcvfs_path(path):
    try:
        from xbmcvfs import translatePath
    except ImportError:
        translatePath = xbmc.translatePath
    return translatePath(path)


def _kios_expect():
    # The identity (titles in every language, year(s), IMDb/TMDb, season/episode), completed from TMDb once per search.
    from threading import Lock
    lock = _kios.setdefault('lock', Lock())
    with lock:
        if not _kios.get('ready'):
            _kios['ready'] = True
            try:
                import sys
                try:
                    from xbmcvfs import translatePath
                except ImportError:
                    translatePath = xbmc.translatePath
                lib = translatePath('special://xbmc/addons/service.kodi.ios.bootstrap/resources/lib')
                if lib not in sys.path:
                    sys.path.insert(0, lib)
                import source_match
                exp = source_match.from_burst(_kios.get('payload'), _kios.get('method'))
                _kios['sm'] = source_match
                _kios['exp'] = source_match.enrich(exp) if exp else None
            except Exception as e:
                log.warning("Kodi-iOS source check unavailable: %s" % repr(e))
    return _kios.get('sm'), _kios.get('exp')


def _kios_prefilter(provider, results):
    try:
        sm, exp = _kios_expect()
        if not sm or not exp:
            return results
        kept, hidden = sm.split(results, exp, name=lambda r: r.get('name'))
        _kios['hidden'].extend(hidden)
        if hidden:
            log.info("[%s] Kodi-iOS source check: kept %d, hidden %d (%s)" % (provider, len(kept), len(hidden), sm.reasons_text(hidden)))
        return kept
    except Exception as e:
        log.warning("[%s] Kodi-iOS source check failed: %s" % (provider, repr(e)))
        return results


def _kios_finish(results, payload):
    sm, exp = _kios.get('sm'), _kios.get('exp')
    if not sm or not exp:
        return results
    hidden = _kios.get('hidden') or []
    sm.report('Burst', exp, results, hidden, name=lambda r: r.get('name'))
    revealed = False
    if hidden and not results:
        message = "No source is %s: %d hidden (%s)" % (exp.get('label'), len(hidden), sm.reasons_text(hidden))
        if not payload.get('silent'):
            try:
                revealed = xbmcgui.Dialog().yesno('Not this title?', message + "\\n\\nShow them anyway?")
            except Exception:
                revealed = False
        if revealed:
            results = cleanup_results([r for r, _ in hidden])
        else:
            notify(message, ADDON_ICON)
    sm.publish(exp, hidden=len(hidden), revealed=revealed)
    return results


"""
# KODI-IOS-SEARCH-CARD r1 (board 09, option A): while the sites answer, the searching card (skin IOSSearching.xml,
# pages.searching_card) shows the title, how many sites answered and how many versions were found. Stop ends the wait
# and goes on with what was found; Cancel drops the search. Not for silent (automatic) searches.
BURST_CARD=b"""_kios_card_state = {}
_KIOS_KEYS = ['Kicker', 'Title', 'Lines', 'Pct'] + ['Line.%d.%s' % (n, k) for n in range(1, 6) for k in ('Text', 'Count', 'State')]


def _kios_card_title(payload):
    # The title in a script the app's font has: the name download.py set for this search (fresh), else the English one.
    home = xbmcgui.Window(10000)
    try:
        if time.time() - float(home.getProperty('IOSSearch.NameAt') or 0) < 120 and home.getProperty('IOSSearch.Name'):
            return home.getProperty('IOSSearch.Name'), home.getProperty('IOSSearch.Context')
    except ValueError:
        pass
    titles = payload.get('titles') or {}
    english = titles.get('en') or ''
    title = english.title() if english else (payload.get('title') or payload.get('query') or '')
    season = payload.get('season')
    return title, ('Season %s' % season) if season else ''


def _kios_card(payload, total):
    _kios_card_state.clear()
    if payload.get('silent') or not total:
        return
    try:   # anything missing (properties, window support, an older skin) leaves the search exactly as it was
        home = xbmcgui.Window(10000)
        if any(home.getProperty('KodiIOS.AutoPick' + lane) for lane in ('', '.1', '.2')):   # Build Season's lookups (three lanes): its card is up instead
            return
        title, context = _kios_card_title(payload)
        _kios_card_state['shown'] = True
        _kios_card_state['total'] = total
        _kios_card_publish(home, 'Finding versions' + (' \xc2\xb7 ' + context if context else ''), title, 0)

        class Card(xbmcgui.WindowXMLDialog):
            def onClick(self, control):
                if control == 9802:
                    _kios_card_state['stop'] = 9802
                    self.close()
                elif control == 9803:   # Close: the card goes, the search goes on
                    self.close()

            def onAction(self, action):
                if action.getId() in (9, 10, 92, 216, 247, 257, 275, 61467, 61448):
                    _kios_card_state['stop'] = 9802
                    self.close()
        card = Card('IOSSearching.xml', xbmcaddon.Addon().getAddonInfo('path'), 'Default', '1080i')
    except Exception as error:
        log.debug('KODI-IOS searching card unavailable: %s' % error)
        return
    _kios_card_state['card'] = card
    Thread(target=card.doModal).start()


def _kios_card_publish(home, kicker, title, answered):
    # One line per site that answered (its name and how many it found), then one for the sites still asking.
    counts = {}
    for r in provider_results:
        name = re.sub(r'\[/?[A-Za-z]+[^\]]*\]', '', str(r.get('provider') or '')).strip()
        name = re.sub(r' \([^()]*\)$', '', name) or 'A site'   # Burst 0.0.102 names the origin too: Torrentio (RARBG) is one site
        counts[name] = counts.get(name, 0) + 1
    lines = [(name, '%d found' % n, 'ok') for name, n in sorted(counts.items(), key=lambda kv: -kv[1])][:4]
    total = _kios_card_state.get('total') or 0
    left = int(total - answered)
    if left > 0:
        lines.append(('%d site%s still answering' % (left, '' if left == 1 else 's'), '', 'wait'))
    elif not lines:
        lines.append(('Nothing found', '', 'none'))
    values = {'Kicker': kicker, 'Title': title, 'Lines': str(len(lines)), 'Pct': str(int(answered * 100 / total)) if total else '0'}
    for n in range(1, 6):
        text, count, state = lines[n - 1] if n <= len(lines) else ('', '', '')
        values.update({'Line.%d.Text' % n: text, 'Line.%d.Count' % n: count, 'Line.%d.State' % n: state})
    for key, value in values.items():
        home.setProperty('IOSSearch.' + key, value)
    _kios_card_state['kicker'], _kios_card_state['title'] = kicker, title


def _kios_card_tick(answered, found, total):
    if 'card' in _kios_card_state:
        _kios_card_publish(xbmcgui.Window(10000), _kios_card_state.get('kicker', ''), _kios_card_state.get('title', ''), answered)
    return bool(_kios_card_state.get('stop'))


def _kios_card_done():
    if not _kios_card_state:   # silent search or no card: nothing to tidy
        return
    card = _kios_card_state.pop('card', None)
    if card is not None:
        try:
            card.close()
        except Exception:
            pass
    if _kios_card_state.get('stop') == 9802:   # Cancel: nothing goes back to Elementum
        del provider_results[:]
    try:
        for key in _KIOS_KEYS:
            xbmcgui.Window(10000).clearProperty('IOSSearch.' + key)
    except Exception:
        pass
    _kios_card_state.clear()


"""
BURST_PATCHES=[('burst/burst.py',b'def search(payload, method="general"):\n',BURST_HELPERS+BURST_CARD+b'def search(payload, method="general"):\n'),
 ('burst/burst.py',b"    clear_errors()\n\n    cookie_sync(payload['silent'])\n",b"    clear_errors()\n    _kios_start(payload, method)  # KODI-IOS-SOURCE-MATCH\n\n    cookie_sync(payload['silent'])\n"),
 # Before each provider's results are sorted and cut to the best ones, so the other title cannot crowd this one out.
 ('burst/burst.py',b'    definition = get_alias(definition, get_setting("%s_alias" % provider))\n\n    # 0 "Resolution"\n',
  b'    definition = get_alias(definition, get_setting("%s_alias" % provider))\n    results = _kios_prefilter(provider, results)  # KODI-IOS-SOURCE-MATCH\n\n    # 0 "Resolution"\n'),
 ('burst/burst.py',b'    total = float(available_providers)\n',b'    total = float(available_providers)\n    _kios_card(payload, total)  # KODI-IOS-SEARCH-CARD\n'),
 ('burst/burst.py',b'        providers_done.wait(0.25)\n',b'        if _kios_card_tick(total - available_providers, len(provider_results), total):  # KODI-IOS-SEARCH-CARD\n            break\n        providers_done.wait(0.25)\n'),
 ('burst/burst.py',b"    if not payload['silent']:\n        p_dialog.close()\n    del p_dialog\n",b"    _kios_card_done()  # KODI-IOS-SEARCH-CARD\n    if not payload['silent']:\n        p_dialog.close()\n    del p_dialog\n"),
 ('burst/burst.py',b'    filtered_results = apply_filters(provider_results)\n',b'    filtered_results = apply_filters(provider_results)\n    filtered_results = _kios_finish(filtered_results, payload)  # KODI-IOS-SOURCE-MATCH\n    _kios_trial("works")\n')]

def patch_burst(addonroot):
 """BURST_PATCHES into the unpacked Burst; [{'path','before_sha256','after_sha256'}]."""
 files={}
 for name,old,new in BURST_PATCHES:
  path=addonroot/BURST/name;before=files.setdefault(name,(path,path.read_bytes()))[1]
  data=path.read_bytes();assert data.count(old)==1,'Unexpected Burst source: '+name
  path.write_bytes(data.replace(old,new))
 return [{'path':'addons/'+BURST+'/'+name,'before_sha256':digest(before),'after_sha256':digest(path.read_bytes())} for name,(path,before) in files.items()]

def unpack_addon(archive,id,dest):
 """Extract one add-on zip (plain Python and data only) into dest/<id>."""
 with zipfile.ZipFile(archive) as z:
  names=[n for n in z.namelist() if not n.endswith('/')]
  assert all(n.startswith(id+'/') and '..' not in n and not n.endswith(('.so','.dll','.dylib','.exe','.pyd')) for n in names),'Unexpected add-on layout: '+id
  for n in names:
   path=dest/n;assert not path.exists(),'Unexpected add-on collision: '+n;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(z.read(n))

def add_profile_addons(inputs,bootstrap):
 """Add-ons other add-ons load from special://home/addons (Umbrella imports its scraper module from there):
 the setup add-on copies them into the writable add-ons folder at first start."""
 found=sorted((inputs/'extras-profile').glob('*.zip')) if (inputs/'extras-profile').is_dir() else []
 for archive in found:unpack_addon(archive,archive.stem,bootstrap/'payload')
 return [a.stem for a in found]

DECK_PICKER=ROOT/'migration/deck-picker'
SOURCE_MATCH=SHARED/'source_match.py'

def deck_page_files():
 """The Deck's page and its pictures, {path under resources/skins/Default: bytes}."""
 import base64
 page=(DECK_PICKER/'DeckSourceSelect.xml').read_bytes()
 # The phone's canvas is wider than 1280 at 720 high: let the full-screen background layers reach the right edge.
 full=b'\t\t\t<left>0</left>\n\t\t\t<top>0</top>\n\t\t\t<width>1280</width>\n'
 assert page.count(full)==2,'Unexpected DeckSourceSelect.xml'
 page=page.replace(full,b'\t\t\t<left>0</left>\n\t\t\t<top>0</top>\n\t\t\t<right>0</right>\n')
 files={'720p/DeckSourceSelect.xml':page}
 for name,data in json.loads((DECK_PICKER/'media.json').read_text())['files'].items():files['media/deck/'+name]=base64.b64decode(data)
 return files

def add_deck_picker(addonroot):
 """The Deck's Elementum link page: quality first, then the five best links with the title's poster and details.
 Umbrella gets the same page through the bootstrap add-on (umbrella_picker.py), which carries its own copy."""
 files={'site-packages/elementum/deck_picker.py':(DECK_PICKER/'deck_picker.py').read_bytes(),
        # The page's source check (the bootstrap add-on's lib has its own copy, from migration/bundled-bootstrap).
        'site-packages/elementum/source_match.py':SOURCE_MATCH.read_bytes()}
 files.update({'skins/Default/'+rel:data for rel,data in deck_page_files().items()})
 # The page's dark backdrop and close button are Elementum's own pictures: Umbrella's copy needs them too.
 media=addonroot/ELEMENTUM/'resources/skins/Default/media'
 shared={'skins/Default/media/'+rel:(media/rel).read_bytes() for rel in ('AddonWindow/white.png','Button/close.png') if (media/rel).is_file()}
 written=[]
 for root,extra in ((addonroot/ELEMENTUM/'resources',files),(addonroot/BOOT/'resources',
   {'lib/deck_picker.py':files['site-packages/elementum/deck_picker.py'],**{'skins/Default/'+rel:data for rel,data in deck_page_files().items()},**shared})):
  for rel,data in extra.items():
   dest=root/rel;assert not dest.exists(),'Unexpected deck picker collision: '+str(dest)
   dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data);written.append(str(dest.relative_to(addonroot.parent)))
 return sorted(written)

def add_elementum(inputs,target,addonroot):
 """Install the pinned Elementum client (patched for iOS), Burst, their Python modules and the engine framework."""
 with zipfile.ZipFile(inputs/'burst.zip') as z:
  names=[n for n in z.namelist() if not n.endswith('/')]
  # Search providers only: plain Python and data, nothing native that iOS would have to load.
  assert all(n.startswith(BURST+'/') and '..' not in n and not n.endswith(('.so','.dll','.dylib','.exe')) for n in names)
  for n in names:
   dest=addonroot/n;assert not dest.exists(),'Unexpected Burst collision';dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(z.read(n))
 with zipfile.ZipFile(inputs/'client.zip') as z:
  names=[n for n in z.namelist() if not n.endswith('/')];assert all(n.startswith(ELEMENTUM+'/') and '..' not in n for n in names)
  # platform_detect probes ELF/PE test libraries; iOS cannot load them and the patched osarch never asks.
  for n in names:
   if n.startswith(ELEMENTUM+'/resources/site-packages/platform_detect/libraries/'):continue
   dest=addonroot/n;assert not dest.exists(),'Unexpected Elementum collision';dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(z.read(n))
 files={}
 for name,old,new in ELEMENTUM_PATCHES:
  path=addonroot/ELEMENTUM/name;files.setdefault(name,(path,path.read_bytes()))[1]
  data=path.read_bytes();assert data.count(old)==1,'Unexpected Elementum source: '+name
  path.write_bytes(data.replace(old,new))
 burst_patches=patch_burst(addonroot)
 deck_picker=add_deck_picker(addonroot)
 modules=sorted((inputs/'modules').iterdir())
 apps=sorted((inputs/'extras-app').glob('*.zip')) if (inputs/'extras-app').is_dir() else []
 for archive in apps:unpack_addon(archive,archive.stem,addonroot)
 for d in modules:assert not (addonroot/d.name).exists(),'Unexpected module collision';shutil.copytree(d,addonroot/d.name)
 frameworks=target/'Frameworks';frameworks.mkdir(exist_ok=True);assert not (frameworks/'elementum.framework').exists()
 with zipfile.ZipFile(inputs/'framework.zip') as z:
  for n in z.namelist():assert n.startswith('elementum.framework/') and '..' not in n
  z.extractall(frameworks)
 binary=frameworks/'elementum.framework/elementum';assert binary.read_bytes()[:4]==b'\xcf\xfa\xed\xfe','Engine is not a 64-bit Mach-O'
 extra=[]
 for archive in sorted((inputs/'frameworks').glob('*.framework.zip')) if (inputs/'frameworks').is_dir() else []:
  name=archive.name[:-len('.zip')];assert not (frameworks/name).exists()
  with zipfile.ZipFile(archive) as z:
   for n in z.namelist():assert n.startswith(name+'/') and '..' not in n
   z.extractall(frameworks)
  executable=frameworks/name/name[:-len('.framework')];assert executable.read_bytes()[:4]==b'\xcf\xfa\xed\xfe',name+' is not a 64-bit Mach-O'
  extra.append('Frameworks/'+name)
 return {'addons':[ELEMENTUM,BURST]+[d.name for d in modules]+[a.stem for a in apps],'framework':'Frameworks/elementum.framework','frameworks':extra,'deck_picker':deck_picker,'burst_patches':burst_patches,'framework_sha256':digest(binary.read_bytes()),
         'patches':[{'path':'addons/'+ELEMENTUM+'/'+name,'before_sha256':digest(before),'after_sha256':digest(path.read_bytes())} for name,(path,before) in files.items()]}

def build_identity():
 """Public provenance in every IPA; diagnostic logs report the installed build, not the newest release."""
 import datetime
 frameworks={}
 for name in ('airplay','glassbar','ios-portrait'):
  path=ROOT/'migration'/({'airplay':'airplay-ios','glassbar':'glassbar-ios'}.get(name,name))/'source-lock.json'
  lock=json.loads(path.read_text())
  asset=lock.get('framework_release') or lock.get('executable_release') or {}
  frameworks[name]={k:asset[k] for k in ('tag','sha256') if k in asset}
 return {'build':int(os.environ.get('KODI_IOS_BUILD') or os.environ.get('GITHUB_RUN_NUMBER') or 0),'commit':os.environ.get('GITHUB_SHA',''),
         'source_ref':os.environ.get('GITHUB_HEAD_REF') or os.environ.get('GITHUB_REF_NAME',''),
         'workflow_run':os.environ.get('GITHUB_RUN_ID',''),'workflow_attempt':os.environ.get('GITHUB_RUN_ATTEMPT',''),
         'built_at':datetime.datetime.now(datetime.timezone.utc).isoformat(),'frameworks':frameworks}

LOCAL_NETWORK_PURPOSE='Kodi streams the video from this iPhone to your TV over Wi-Fi.'
# ISSUE-347: the subtitle check listens to a little of the video's sound, on this iPhone only (iOS stops an app that
# asks for speech recognition without this text).
SPEECH_PURPOSE='Kodi listens to a little of the video on this iPhone to check that subtitles match what is said.'

BONJOUR_SERVICES=('_airplay._tcp','_raop._tcp','_googlecast._tcp','_companion-link._tcp','_xbmc-jsonrpc-h._tcp','_xbmc-web._tcp','_xbmc-events._tcp')

def allow_local_network(app):
 # Direct unicast TV discovery triggers the permission request. Since iOS 14 a Bonjour type must also be declared before
 # it can be browsed: without NSBonjourServices Kodi's own Zeroconf browse fails with -72000 (owner logs, ISSUE-671) and the
 # TV scan's mDNS lookups can be refused. Upstream declarations and every other plist key are kept; ours are added after them.
 path=Path(app)/'Info.plist'
 info=plistlib.loads(path.read_bytes()) if path.exists() else {}
 info['NSLocalNetworkUsageDescription']=LOCAL_NETWORK_PURPOSE
 services=list(info.get('NSBonjourServices') or [])
 services+=[name for name in BONJOUR_SERVICES if name not in services]
 info['NSBonjourServices']=services
 info['NSSpeechRecognitionUsageDescription']=SPEECH_PURPOSE
 modes=list(info.get('UIBackgroundModes') or [])
 if 'audio' not in modes:modes.append('audio')
 info['UIBackgroundModes']=modes
 path.write_bytes(plistlib.dumps(info,fmt=plistlib.FMT_BINARY))

def install_fonts(fonts,base):
 """The numbered subtitle fonts (scripts/fetch_subtitle_fonts.py) into special://xbmc/media/Fonts, where Kodi lists them under Settings > Player > Subtitles > Font; their licences
 next to them in media/Fonts-licenses. Returns the file names installed ([] when no fonts were given)."""
 if not fonts:return []
 fonts=Path(fonts);names=[]
 target=base/'media'/'Fonts';target.mkdir(parents=True,exist_ok=True)
 for path in sorted((fonts/'Fonts').glob('*.ttf')):
  assert not (target/path.name).exists(),'Unexpected font collision: '+path.name
  shutil.copyfile(path,target/path.name);names.append(path.name)
 notices=base/'media'/'Fonts-licenses';notices.mkdir(parents=True,exist_ok=True)
 for path in sorted((fonts/'licenses').glob('*.txt')):shutil.copyfile(path,notices/path.name)
 assert len(names)==5,'Expected the five subtitle fonts, got '+str(names)
 return names

def brand_skin(skin):
 """Change only the public name; retain Fuse's ID, metadata and attribution."""
 path=Path(skin)/'addon.xml'
 tree=ET.parse(path);root=tree.getroot()
 if root.tag!='addon' or root.get('id') not in (OLD_SKIN,PRODUCT_SKIN):
  raise ValueError('Unexpected skin descriptor')
 root.set('name','Kodi iOS Reimagined')
 tree.write(path,encoding='utf-8',xml_declaration=True)

def require_own_pictures(skin,lib):
 """The app trusts its ready-made pictures only when they are stamped with its own code. Up to beta 1397 no package's were, and every phone drew all 149 itself at its first start. Android comes through here too."""
 pages=ios_portrait.portrait;store=json.loads((Path(skin)/pages.TEXTURE_CACHE).read_text(encoding='utf-8'))
 assert store['rev']==pages.texture_rev(lib),'The ready-made pictures do not fit the packed code'

def brand_portrait_skin(skin,portrait):
 """Record the final descriptor hash for the IPA's source-to-output audit."""
 descriptor=Path(skin)/'addon.xml';before=digest(descriptor.read_bytes())
 brand_skin(skin)
 path='addons/'+Path(skin).name+'/addon.xml'
 entry=next((e for e in portrait['changed'] if e['path']==path),None)
 if entry:entry['after_sha256']=digest(descriptor.read_bytes())
 else:portrait['changed'].append({'path':path,'before_sha256':before,'after_sha256':digest(descriptor.read_bytes())})

def skin_dependencies(addonroot,skin_id):
 """Resolve required imports from files that will actually ship in the app."""
 from import_runtime.safe_import import version
 done=set();active=set()
 def visit(id,minimum=None):
  if not id or '/' in id or '\\' in id or '..' in id:raise ValueError('Invalid dependency ID')
  descriptor=Path(addonroot)/id/'addon.xml'
  if not descriptor.is_file():raise ValueError('Missing skin dependency: '+id)
  xml=ET.parse(descriptor).getroot()
  if xml.get('id')!=id:raise ValueError('Dependency identity mismatch: '+id)
  if minimum and version(xml.get('version','0'))<version(minimum):raise ValueError('Dependency version too old: '+id)
  if id in active:raise ValueError('Skin dependency cycle: '+id)
  if id in done:return
  active.add(id)
  for dep in xml.findall('requires/import'):
   if dep.get('optional')!='true':visit(dep.get('addon'),dep.get('version'))
  active.remove(id);done.add(id)
 visit(skin_id)
 return sorted(done)

def audit_skin_archive(archive,base,skin_id):
 """Verify the complete required graph against the final IPA, not just staging."""
 from import_runtime.safe_import import version
 manifest=ET.fromstring(archive.read(base+'/system/addon-manifest.xml'))
 entries={}
 for node in manifest.findall('addon'):entries.setdefault(node.text,[]).append(node)
 seen=set();active=set()
 def visit(id,minimum=None):
  if not id or '/' in id or '\\' in id or '..' in id:raise ValueError('Invalid dependency ID')
  nodes=entries.get(id,[])
  if len(nodes)!=1 or nodes[0].get('optional')=='true':raise ValueError('Skin dependency not required in final IPA: '+id)
  try:xml=ET.fromstring(archive.read(base+'/addons/'+id+'/addon.xml'))
  except KeyError as error:raise ValueError('Skin dependency missing from final IPA: '+id) from error
  if xml.get('id')!=id:raise ValueError('Skin dependency identity mismatch in final IPA: '+id)
  if minimum and version(xml.get('version','0'))<version(minimum):raise ValueError('Skin dependency too old in final IPA: '+id)
  if id in active:raise ValueError('Skin dependency cycle: '+id)
  if id in seen:return
  active.add(id)
  for dep in xml.findall('requires/import'):
   if dep.get('optional')!='true':visit(dep.get('addon'),dep.get('version'))
  active.remove(id);seen.add(id)
 visit(skin_id)
 return sorted(seen)

def set_skin_default(system,skin_id):
 """Fresh-profile defaults: product skin and notify about add-on updates before services start.
 Saved profile settings take precedence. The update choice matches phone_housekeeping,
 which previously ran too late to stop replacements during first-run setup.
 """
 receipt=[]
 for name in ('settings.xml','darwin_ios.xml'):
  path=Path(system)/'settings'/name;tree=ET.parse(path)
  matches=tree.findall('.//setting[@id="lookandfeel.skin"]/default')
  if len(matches)!=1 or matches[0].text!='skin.estuary':raise ValueError('Unexpected Kodi skin default: '+str(path))
  matches[0].text=skin_id
  updates=tree.findall('.//setting[@id="general.addonupdates"]/default')
  if name=='settings.xml' and (len(updates)!=1 or updates[0].text!='0'):raise ValueError('Unexpected Kodi add-on update default')
  for update in updates:
   if update.text!='0':raise ValueError('Unexpected Kodi platform add-on update default')
   update.text='1'  # notify; manual installation remains available
  tree.write(path,encoding='utf-8',xml_declaration=True)
  receipt.append({'path':'settings/'+name,'sha256':digest(path.read_bytes())})
 return receipt

PHONE_LEFT_OUT=('repository.cocoscrapers','repository.jurialmunkey','repository.loop')

def add_phone_inputs(inputs,target,addonroot):
 """What a phone takes from the pinned inputs: the Python modules, the extra app add-ons, the native frameworks (AirPlay) and the source page's Deck layout.
 Not the engine, its add-on or Burst: the phones have no P2P (Sir, 2026-12-27, Version 1.5)."""
 page={'lib/deck_picker.py':(DECK_PICKER/'deck_picker.py').read_bytes(),**{'skins/Default/'+rel:data for rel,data in deck_page_files().items()}}
 for rel,data in page.items():
  dest=addonroot/BOOT/'resources'/rel;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
 modules=sorted((inputs/'modules').iterdir())
 apps=sorted((inputs/'extras-app').glob('*.zip')) if (inputs/'extras-app').is_dir() else []
 apps=[a for a in apps if a.stem not in PHONE_LEFT_OUT]      # Sir, 2026-12-28: the old add-on sources are not packed
 for archive in apps:unpack_addon(archive,archive.stem,addonroot)
 for d in modules:assert not (addonroot/d.name).exists(),'Unexpected module collision';shutil.copytree(d,addonroot/d.name)
 frameworks=target/'Frameworks';frameworks.mkdir(exist_ok=True);extra=[]
 for archive in sorted((inputs/'frameworks').glob('*.framework.zip')) if (inputs/'frameworks').is_dir() else []:
  name=archive.name[:-len('.zip')];assert not (frameworks/name).exists()
  with zipfile.ZipFile(archive) as z:
   for n in z.namelist():assert n.startswith(name+'/') and '..' not in n
   z.extractall(frameworks)
  executable=frameworks/name/name[:-len('.framework')];assert executable.read_bytes()[:4]==b'\xcf\xfa\xed\xfe',name+' is not a 64-bit Mach-O'
  extra.append('Frameworks/'+name)
 return {'addons':[d.name for d in modules]+[a.stem for a in apps],'frameworks':extra}

TURNS=b'Tablet: turns as it is held'      # ipad_turn.py
RESTS=b'Kodi iOS read hold: reading ahead rests'      # read_hold.py (r47), known by the words of its log as well

def check_read_hold(app,bootstrap):
 """Play on TV asks Kodi to rest while the film goes to the TV (tv/airplay.py). An older Kodi would only write "unknown command" and read on, so such a package is not made."""
 name=plistlib.loads((Path(app)/'Info.plist').read_bytes())['CFBundleExecutable']
 if any(b'ReimaginedReadHold(' in path.read_bytes() for path in Path(bootstrap).rglob('airplay.py')) and RESTS not in (Path(app)/name).read_bytes():raise ValueError('Play on TV needs a Kodi that can rest (r47 or later)')

def add_sideways_pages(app,base):
 """The pages of an iPad held sideways (tablet_package.py, the same step as Android's), only when KODI_IPAD_SIDEWAYS=1 asks for them: some 29 MB and minutes of building,
 and Sir has not said yet whether they come with 1.5. A Kodi that cannot turn (before r42) stops the build then: it could take that folder for a film's.
 Known by the words of its log: the command's own name is too short to stand in the finished program as text. In a Python of its own: it loads the page makers once more, as a PC's."""
 if os.environ.get('KODI_IPAD_SIDEWAYS')!='1':return None
 name=plistlib.loads((Path(app)/'Info.plist').read_bytes())['CFBundleExecutable']
 if TURNS not in (Path(app)/name).read_bytes():raise ValueError('Sideways pages need a Kodi that lets an iPad turn (r42 or later)')
 done=subprocess.run([sys.executable,'-B','-X','utf8',str(ROOT/'scripts/tablet_package.py'),'--base',str(base)],stdout=subprocess.PIPE,encoding='utf-8',check=True)
 return json.loads(done.stdout.strip().splitlines()[-1])

def prepare(app,bundle,expected,work,elementum=None,portrait_inputs=None,providers=None,fonts=None):
 validate_staging(app,work)
 manifest,addons,config=validate_bundle(bundle,expected)
 target=work/'Kodi.app';shutil.copytree(app,target,symlinks=True)
 allow_local_network(target)
 manifests=list(target.rglob('system/addon-manifest.xml'));assert len(manifests)==1,'Unique Kodi system manifest required'
 system=manifests[0];base=system.parent.parent;addonroot=base/'addons';assert addonroot.is_dir()
 # special://xbmc/system/advancedsettings.xml: Kodi's splash off on every install (ios_portrait.disable_splash).
 splash=ios_portrait.disable_splash(system.parent)
 for name,data in addons.items():
  dest=base/name
  assert not dest.exists(),'Unexpected bundled addon collision: '+name
  dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data)
 pruned=prune_unused_addons(addonroot,system)
 provider_addons.drop_from_app(addonroot,system)      # Version 1.5: the phone drops what Windows dropped
 subtitle_fonts=install_fonts(fonts,base)
 skin=rekey_skin(addonroot) if (addonroot/OLD_SKIN).is_dir() else None
 navigation_files=_nav.patch_skin(skin) if skin else []
 drive_files=patch_drive(addonroot) if (addonroot/DRIVE_COMMON).is_dir() else []
 drive_files+=add_drive_direct(addonroot,os.environ.get('GOOGLE_DESKTOP_CLIENT_ID',''),os.environ.get('GOOGLE_DESKTOP_CLIENT_SECRET',''))
 drive_files+=patch_trakt(addonroot)
 import tmdb_signin_patch
 signed=tmdb_signin_patch.apply(addonroot)
 if signed:drive_files.append({'path':'addons/'+tmdb_signin_patch.ADDON+'/'+tmdb_signin_patch.REL,'before_sha256':digest(signed[1]),'after_sha256':digest(signed[2])})
 bootstrap=addonroot/BOOT;shared_files.lay(ROOT,bootstrap)
 # The long-press Download: with no engine on a phone, the signed-in debrid service alone decides (KodiIOS.NoDownload).
 context=bootstrap/'addon.xml';text=context.read_text(encoding='utf-8');context.write_text(text.replace('System.HasAddon(plugin.video.elementum) + ',''),encoding='utf-8')
 inputs=add_phone_inputs(elementum,target,addonroot) if elementum else None
 import importlib.util as _words;_spec_words=_words.spec_from_file_location('phone_words',ROOT/'scripts/phone_words.py');phone_words=_words.module_from_spec(_spec_words);_spec_words.loader.exec_module(phone_words)
 phone_words.install(bootstrap)      # the app's six languages on the phone too
 for shared_page in ('person_page.py','person_data.py','trailer_page.py'):   # one person page and trailer window for Windows and the phones
  shutil.copy2(ROOT/'migration/windows/service.kodi.windows.bootstrap'/shared_page,bootstrap/'resources/lib'/shared_page)
 # the Deck page (add_deck_picker) may already be in it
 profile_addons=add_profile_addons(elementum,bootstrap) if elementum else []
 fallback=provider_addons.install(providers,addonroot,bootstrap,phone=True) if providers else None
 if fallback:profile_addons+=fallback['profile_copies']
 before=repair_sources(addonroot)
 addon_repairs.run(addonroot,'iphone')      # the repairs Windows has too (Android comes through here as well)
 drive_files=repair_receipt(addonroot,before,drive_files)
 import phone_selfupdate
 phone_selfupdate.write(addonroot,bootstrap)   # TMDb Helper updates itself; its changes are written down after the last of them
 # The in-app updater compares this with the build-N release tags.
 (bootstrap/'build.json').write_text(json.dumps(build_identity(),sort_keys=True)+'\n')
 seed=bootstrap/'seed';seed.mkdir();entries=[]
 for name,data in sorted(config.items()):
  name=name.replace(OLD_SKIN,PRODUCT_SKIN);data=data.replace(OLD_SKIN.encode(),PRODUCT_SKIN.encode())
  relative=name[len('userdata/'):]
  if relative=='guisettings.xml':
   gui=ET.fromstring(data)
   for setting in list(gui.findall('setting')):
    if setting.get('id')=='input.enablemouse':gui.remove(setting)
   data=ET.tostring(gui,encoding='utf-8')+b'\n'
  dest=seed/relative;dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(data);entries.append({'path':relative,'sha256':digest(data)})
 # r11 portrait: skin folder (rows from the seeded widget lists), Info.plist, optional rotation-aware executable.
 portrait=ios_portrait.apply(target,skin,seed,portrait_inputs,bootstrap/'resources/lib') if skin else None      # nothing below changes a .py in that folder
 if portrait and portrait.get('executable'):check_read_hold(target,bootstrap)
 if portrait:
  import skin_setting_names
  brand_portrait_skin(skin,portrait);skin_setting_names.prepare(addonroot)      # the start page names every skin setting before a script can
 keymap=seed/'keymaps/zz-kodi-ios-navigation.xml';keymap.parent.mkdir(parents=True,exist_ok=True);keymap.write_bytes(_nav.TOUCH.encode()+b'\n');entries.append({'path':'keymaps/zz-kodi-ios-navigation.xml','sha256':digest(keymap.read_bytes())})
 # Topological dependency order, excluding native/core providers already in the foundation.
 requires={}
 for id in [PRODUCT_SKIN if id==OLD_SKIN else id for id in manifest['addon_ids'] if id not in provider_addons.PHONE_DROPPED]+(inputs['addons'] if inputs else [])+(fallback['addons'] if fallback else []):
  xml=ET.parse(addonroot/id/'addon.xml').getroot();requires[id]=[d.get('addon') for d in xml.findall('requires/import') if d.get('optional')!='true']
 order=[];visiting=set()
 def visit(id):
  if id in order:return
  assert id not in visiting,'Dependency cycle';visiting.add(id)
  for dep in requires[id]:
   if dep in requires:visit(dep)
  visiting.remove(id);order.append(id)
 for id in sorted(requires):visit(id)
 if skin:
  import skin_number
  skin_number.check(skin)
 if portrait:require_own_pictures(skin,bootstrap/'resources/lib')
 mutable=[{'id':id,'version':ET.parse(addonroot/id/'addon.xml').getroot().get('version'),'tree_sha256':tree_digest(addonroot/id)} for id in order if id.startswith('skin.') or id==PRODUCT_SKIN]
 (seed/'seed-manifest.json').write_text(json.dumps({'version':'3-touch-r10','files':entries,'addons':order,'mutable_skins':mutable,'navigation_revision':_nav.REVISION},indent=2)+'\n')
 tree=ET.parse(system);root=tree.getroot();existing={a.text for a in root.findall('addon')}
 skin_required=set(skin_dependencies(addonroot,PRODUCT_SKIN)) if portrait else set()
 defaults=set_skin_default(system.parent,PRODUCT_SKIN) if portrait else []
 for node in root.findall('addon'):
  if node.text in skin_required:node.attrib.pop('optional',None)
 for id in order+[BOOT]:
  assert id not in existing,'System manifest collision';ET.SubElement(root,'addon',{} if id==BOOT or id in skin_required else {'optional':'true'}).text=id
 ET.indent(root);tree.write(system,encoding='utf-8',xml_declaration=True)
 sideways=add_sideways_pages(target,base) if portrait else None      # last: nothing may change the skin after it
 if portrait:portrait['setting_names']=skin_setting_names.complete(addonroot)
 if sideways:
  mutable=json.loads((seed/'seed-manifest.json').read_text(encoding='utf-8'))['mutable_skins']
 skin_files={p.relative_to(base).as_posix():digest(p.read_bytes()) for p in skin.rglob('*') if p.is_file()} if skin else {}
 return target,{'subtitle_fonts':subtitle_fonts,'addon_ids':order,'seed_files':entries,'system_manifest':str(system.relative_to(target)),'bootstrap_id':BOOT,'import_sha256':expected,'mutable_skins':mutable,'skin_required':sorted(skin_required),'skin_defaults':defaults,'skin_files':skin_files,'navigation_patch':{'revision':_nav.REVISION,'files':navigation_files},'drive_patch':{'files':drive_files},'pruned_addons':pruned,'elementum':None,'pinned_inputs':inputs,'profile_addons':profile_addons,'provider_fallback':fallback,'portrait':portrait,'sideways':sideways,'splash':splash}

# Owner crash report (build 142, cpu_resource_fatal): iOS killed Kodi for CPU use, and part of it was Python compiling
# source (builtin_compile / Py_CompileStringObject under import). The app bundle is read-only, so Python can never save
# a .pyc there: the official package ships none for its standard library (1089 .py, 0 in python3.11/__pycache__) and
# none for most add-ons, and every plugin run (a row, a show page, a source search) parsed os, json and TMDb Helper
# again. They are now compiled here by the same Python version (3.11, cache tag cpython-311), as unchecked-hash .pyc
# files, which Python uses without comparing them with the source (the bundle never changes after signing).
PYC_TAG='cpython-311'
PYC_OPTIMIZE=1  # Kodi iOS starts CPython with PYTHONOPTIMIZE=1 (owner build912 log).
PYC_CACHE_TAG='%s.opt-%d'%(PYC_TAG,PYC_OPTIMIZE)

def standard_library_caches():
 """The final IPA must contain caches in the same mode the precompiler writes."""
 return tuple('Frameworks/lib/python3.11/'+name%PYC_CACHE_TAG for name in
              ('__pycache__/os.%s.pyc','json/__pycache__/decoder.%s.pyc'))
def python311():
 exe=os.environ.get('KODI_IOS_PYTHON311') or shutil.which('python3.11')
 assert exe,'Python 3.11 is required to precompile the bundle (set KODI_IOS_PYTHON311)'
 version=subprocess.run([exe,'-I','-c','import sys;print(sys.implementation.cache_tag)'],capture_output=True,text=True,check=True).stdout.strip()
 assert version==PYC_TAG,'Bundle bytecode must come from CPython 3.11, got '+version
 return exe
def precompile(app):
 app=Path(app);roots=sorted(str(p) for p in list(app.glob('Frameworks/lib/python3.11'))+list(app.rglob('AppHome/addons')) if p.is_dir())
 assert len(roots)==2,'Expected the Python standard library and AppHome/addons, got %r'%roots
 cache_suffix='*.%s.pyc'%PYC_CACHE_TAG
 before=sum(1 for _ in app.rglob(cache_suffix))
 # Files that are not Python 3 (old test data, Python 2 back-ports) fail to compile and stay source-only.
 subprocess.run([python311(),'-I','-m','compileall','-q','-j','0','-o',str(PYC_OPTIMIZE),'--invalidation-mode','unchecked-hash',
                 '-s',str(app),'-p','Kodi.app']+roots,check=False,stdout=subprocess.DEVNULL)
 after=sum(1 for _ in app.rglob(cache_suffix))
 sources=sum(1 for root in roots for _ in Path(root).rglob('*.py'))
 assert after-before>sources//2,'Too few modules precompiled (%d of %d)'%(after-before,sources)
 return {'tag':PYC_TAG,'optimize':PYC_OPTIMIZE,'added':after-before,'sources':sources}

NO_ENGINE=('/addons/plugin.video.elementum/','/addons/script.elementum.burst/','/addons/repository.elementumorg/','/payload/plugin.video.elementum/',
 '/payload/script.elementum.burst/','/payload/repository.elementumorg/','/frameworks/elementum.framework/')

def require_no_engine(names):
 """Stops the build when the download engine or one of its three add-ons is inside the app: the phones have no P2P (Sir, 2026-12-27, Version 1.5)."""
 found=sorted(n for n in names if any(part in ('/'+n).lower() for part in NO_ENGINE))
 if found:raise ValueError('The download engine is inside the iPhone app: %s%s'%(', '.join(found[:5]),' and %d more'%(len(found)-5) if len(found)>5 else ''))

PHONE_PARTS=('/Frameworks/KodiAirPlay.framework/','/addons/plugin.video.youtube/addon.xml','/addons/script.module.resolveurl/addon.xml','/addons/script.module.kodi-six/addon.xml')

def require_phone_parts(names):
 """Stops the build when a pinned part is missing: until 2026-12-29 the build left all of them out without a word, since the engine's framework.zip it asked for is not fetched any more."""
 missing=[part for part in PHONE_PARTS if not any(part in '/'+n for n in names)]
 if missing:raise ValueError('Missing in the iPhone app: '+', '.join(missing))

def require_bundled_files(z,base,bundled,patches):
 """Every add-on file of the reviewed bundle is in the finished app as it was, or as the patch that names it left it."""
 for name,body in bundled.items():
  if name.startswith('addons/'+OLD_SKIN+'/'):continue # verified in build() against the transformed staged skin
  if name.split('/')[1] in provider_addons.PHONE_DROPPED:assert base+'/'+name not in z.namelist(),'A dropped add-on is in the app: '+name;continue # Version 1.5: left out on purpose (drop_from_app)
  if name in patches:assert digest(body)==patches[name]['before_sha256'],'Navigation patch source mismatch'
  expected_hash=patches[name]['after_sha256'] if name in patches else digest(body)
  if expected_hash is None:assert base+'/'+name not in z.namelist(),'A file that was taken out is in the app: '+name;continue
  assert digest(z.read(base+'/'+name))==expected_hash,'Bundled addon bytes changed unexpectedly'

def build(app,bundle,expected,deb,output,work,elementum=None,portrait_inputs=None,providers=None,fonts=None):
 staged,details=prepare(app,bundle,expected,work,elementum,portrait_inputs,providers,fonts)
 if details['skin_required']:require_native_skin_support(staged)
 details['bytecode']=precompile(staged)
 # The shared native packer emits a diagnostic-only intermediate label; publish only the final verified customized report.
 with contextlib.redirect_stdout(io.StringIO()):report=unsigned(staged,output,deb)
 old=output/report['filename'];ipa=output/'Kodi-iOS-Customized-Touch-r10.ipa';old.rename(ipa)
 with zipfile.ZipFile(ipa) as z:
  assert z.testzip() is None
  require_no_engine(z.namelist())
  if elementum:require_phone_parts(z.namelist())
  base='Payload/Kodi.app/'+details['system_manifest'].rsplit('/system/',1)[0]
  for id in details['addon_ids']+[BOOT]:assert base+'/addons/'+id+'/addon.xml' in z.namelist()
  patches={'addons/'+PRODUCT_SKIN+'/'+e['path']:e for e in details['navigation_patch']['files']}
  patches.update({e['path']:e for e in details['drive_patch']['files']})
  for e in (details['portrait'] or {}).get('changed',[]):
   # A file the navigation patch already edited (VideoOSD.xml): its source is the bundle's, its result the portrait one.
   patches[e['path']]=dict(e,before_sha256=patches[e['path']]['before_sha256']) if e['path'] in patches else e
  require_bundled_files(z,base,validate_bundle(bundle,expected)[1],patches)
  for e in details['seed_files']:assert digest(z.read(base+'/addons/'+BOOT+'/seed/'+e['path']))==e['sha256']
  for name,expected_hash in details['skin_files'].items():assert digest(z.read(base+'/'+name))==expected_hash,'Packaged skin changed: '+name
  assert digest(z.read(base+'/system/advancedsettings.xml'))==details['splash']['sha256'],'Splash setting missing from IPA'
  for item in details['skin_defaults']:assert digest(z.read(base+'/system/'+item['path']))==item['sha256'],'Skin default missing from IPA'
  manifest_xml=ET.fromstring(z.read(base+'/system/addon-manifest.xml'))
  for id in details['skin_required']:
   nodes=[node for node in manifest_xml.findall('addon') if node.text==id]
   assert len(nodes)==1 and nodes[0].get('optional')!='true','Required skin dependency not registered: '+id
  if details['skin_required']:
   assert audit_skin_archive(z,base,PRODUCT_SKIN)==details['skin_required'],'Final IPA skin dependency closure differs from staging'
  names=set(z.namelist())
  if details.get('provider_fallback'):
   fallback=details['provider_fallback']
   for entry in fallback['patches']:
    assert digest(z.read(base+'/addons/'+entry['id']+'/'+entry['path']))==entry['after_sha256'],'Fallback provider patch missing from IPA'
   for id in fallback['profile_copies']:
    assert base+'/addons/'+BOOT+'/payload/'+id+'/addon.xml' in names,'Fallback writable source payload missing from IPA'
   for entry in fallback.get('data_assets',[]):
    assert digest(z.read(base+'/addons/'+BOOT+'/'+entry['path']))==entry['sha256'],'Fallback public metadata missing from IPA'
   for entry in fallback['providers']:
    assert base+'/addons/'+BOOT+'/'+entry['path']+'/meta.json' in names,'Fallback scraper package missing from IPA'
  for module in standard_library_caches():
   expected='Payload/Kodi.app/'+module
   assert expected in names,'Precompiled standard library missing from IPA: '+expected
 with zipfile.ZipFile(ipa) as finished:addon_repairs.check(zipfile.Path(finished,base+'/addons/'),'iphone')      # opened anew: zipfile.Path changes the list of names of the one above
 report.update(filename=ipa.name,sha256=digest(ipa.read_bytes()),configuration_bundled=True,addons_added=True,status='CUSTOMIZED_UNSIGNED_HOST_VALIDATED_DEVICE_TEST_PENDING',bootstrap=details,device_tested=False,manual_import_required=False,elementum_engine_included=bool(details['elementum']),navigation_revision=_nav.REVISION,patched_navigation_windows=len(details['navigation_patch']['files']),configuration_files=len(details['seed_files']),limitations=['iPhone bootstrap execution, skin rendering, signing, Google Drive and rollback still require actual device evidence','Use foreground Kodi; no unverified native engine or remote service'])
 (output/'ipa-report.json').write_text(json.dumps(report,indent=2)+'\n')
 print(json.dumps({k:v for k,v in report.items() if k not in {'native_inventory','bootstrap'}}))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--app',type=Path,required=True);p.add_argument('--bundle',type=Path,required=True);p.add_argument('--expected-sha256',required=True);p.add_argument('--deb',type=Path,required=True);p.add_argument('--output',type=Path,required=True);p.add_argument('--work',type=Path,required=True);p.add_argument('--elementum',type=Path,help='inputs from fetch_elementum_inputs.py');p.add_argument('--portrait-inputs',type=Path,help='from ios_portrait.py --fetch');p.add_argument('--providers',type=Path,help='verified fallback inputs from provider_addons.py');p.add_argument('--fonts',type=Path,help='the numbered subtitle fonts from fetch_subtitle_fonts.py');a=p.parse_args();build(a.app,a.bundle,a.expected_sha256,a.deb,a.output,a.work,a.elementum,a.portrait_inputs,a.providers,a.fonts)

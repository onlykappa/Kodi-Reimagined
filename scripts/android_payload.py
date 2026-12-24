"""The Version 1.1 app for Android: the iPhone build's own assembly, laid over Kodi's official Android files.

  android_payload.py --source BASE --apk OFFICIAL.apk --output NEW_DIR

BASE is a checkout of the base commit in migration/android/foundation.json. It is copied, and only the copy is changed, so the
iPhone sources stay as they are. NEW_DIR/assets then holds the addons, system and media folders that replace the APK's own,
and one corrected file of Kodi's Python.
android_rig.py puts them in a test APK. No accounts, no personal profile, no iOS native files. Guide: docs/ANDROID-RIG.md.
"""
import argparse
import ast
import json
from pathlib import Path
import re
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile

ROOT = Path(__file__).resolve().parents[1]
FOLDERS = ('addons', 'system', 'media')
OLD, NEW = 'System.Platform.IOS', 'System.Platform.Android'
SHUTIL = 'python3.11/lib/python3.11/shutil.py'
# The pages follow the phone's screen shape (android_screen.py), and are written again when that shape changes.
SCREEN = (
    ("WIDTH,HEIGHT=1080,2090\n", "import android_screen;WIDTH,HEIGHT=1080,android_screen.height()\n"),
    ("RES=[('1080:2090',WIDTH,HEIGHT),", "RES=[('1080:%d'%HEIGHT,WIDTH,HEIGHT),"),
    (" skin=Path(skin);h=hashlib.sha256(REVISION.encode())\n", " skin=Path(skin);h=hashlib.sha256((REVISION+str(HEIGHT)).encode())\n"),
)
# What the pages say. Only these phrases: 'iPhone' also stands in the addresses' browser names, and 'Kodi iOS' starts the app's log lines.
# Longer phrases first. leftovers() stops the build when a new sentence names iOS or an iPhone.
WORDS = (
    ('iPhone notifications are off for Kodi. Turn them on in iPhone Settings > Notifications > Kodi, then try again.',
     'Phone notifications are off for Kodi. Turn them on in the phone settings, then try again.'),
    ('This build has no iPhone notifications yet. They need the newer Kodi framework (r8). In-app messages still work.',
     'Kodi cannot send phone notifications on Android yet. Messages inside Kodi still work.'),
    ('The first time iOS asks to allow notifications.', 'Not on Android yet.'), ('iPhone alerts work', 'phone alerts work'), ('in iPhone Settings', 'in phone settings'),
    ('that the TV and iPhone are', 'that the TV and the phone are'), ('Check Settings › Privacy & Security › Local Network › Kodi, and that', 'Check that'),
    ('this iPhone', 'this phone'), ('This iPhone', 'This phone'), ('THIS IPHONE', 'THIS PHONE'), ('your iPhone', 'your phone'), ("phone='iPhone'", "phone='phone'"),
    ("'iPhone); Library status", "'phone); Library status"), ('iPhone navigation / recovery', 'Phone navigation / recovery'), ('Scan iPhone files', 'Scan phone files'),
    ('Ready on iPhone and Apple TV', 'Ready on this phone and your TV'), ('Plays on iPhone already', 'Plays on this phone already'),
    ('Converting for Apple TV', 'Converting for your TV'), ('Converted for Apple TV', 'Converted for your TV'),
    ('iPhone and Google Drive', 'Phone and Google Drive'), ("problems.append('iPhone')", "problems.append('this phone')"),
    ('not available on iPhone yet', 'not available on Android yet'), ('(built-in iPhone engine)', '(P2P, not on Android yet)'), ('its built-in iPhone engine', 'its built-in engine'),
    ('in Safari', 'in your browser'), ('opens Safari', 'opens your browser'), ("else 'Safari'", "else 'your browser'"),
    ('A .txt file from the Files app', 'A .txt file on this phone'), ('Download it to the Files app', 'Download it'),
    ('Send one to Kodi with Share or AirDrop, or copy it into the Kodi folder with the Files app.', 'Save one in your Download folder, then open this page again.'),
    ('Zips sent with Share or AirDrop and ones copied into the Kodi folder are', 'Zips in your Download folder and in the Kodi folder are'),
    ('Sent with Share or AirDrop', 'Files sent to Kodi'), ('Saved to Files › On My iPhone › Kodi › Kodi Updates › ', 'Saved: '),
    ('Kodi iOS Reimagined', 'Kodi Reimagined'), ('Kodi iOS Automatic Setup', 'Kodi Reimagined Automatic Setup'), ('Kodi iOS Watch Options', 'Kodi Reimagined Watch Options'),
    ('Kodi iOS First Run', 'Kodi Reimagined First Run'), ("r'^Kodi iOS\\s+'", "r'^Kodi (?:iOS|Reimagined)\\s+'"), ("APP = 'Kodi iOS'", "APP = 'Kodi Reimagined'"),
    ("'Kodi iOS'", "'Kodi'"), ('Notification(Kodi iOS,', 'Notification(Kodi,'), ('Restart Kodi iOS to', 'Restart Kodi to'), ('the Kodi iOS skin', 'the Kodi Reimagined skin'),
    ('=== Kodi iOS support log ===', '=== Kodi Reimagined for Android support log ==='), ('Arctic Fuse iOS — Navigation', 'Navigation'), ('Kodi-iOS migration project', 'Kodi Reimagined'),
    ('iOS took the audio from Kodi (a call or another app), so', 'A call or another app took the audio from Kodi, so'), ('Calls or iOS resource limits can', 'A call or the phone can'),
    ("Apple's AI super resolution needs iOS 26. Videos", 'Not on Android yet. Videos'), ("Apple's AI super resolution · iOS 26", 'AI super resolution'), ("with Apple's AI super", 'with AI super'),
    ("Apple's AI model", 'the AI model'), ("'label': \"the AI model is", "'label': \"The AI model is"), ('A one-time download from Apple', 'A one-time download'),
    ('AI Upscale needs iOS 26 (not available on this device)', 'AI Upscale is not available on this device'), ('memory than iOS gives an app', 'memory than an app gets'),
    ('Automatic iOS setup', 'Automatic setup'), ('the reviewed iOS migration', 'Kodi Reimagined'), ('migration add-ons on iOS', 'migration add-ons'), ('Explicit iOS-only action', 'Explicit action'),
    ("'iOS only'", "'Android only'"), ('or other non-iOS Kodi', 'or other Kodi'),
)
# Strings that name iOS or an iPhone and are not shown: log lines, the browser names sites expect, page markers, and one word two files compare.
UNSEEN = re.compile(r'^\s*(Kodi iOS[ :]|\[?Kodi-iOS|<\?xml|<!--)|Mozilla/|Kodi/21|needs iOS 26$|\^Kodi \(\?:iOS|"IOSSignInTrakt|\s+if force:')
CHECK = '<setting id="check_on_start" type="boolean" label="32012"><level>0</level><default>true</default>'     # it looks for iPhone builds
# Kodi's own version check starts an outside program when Python says 'linux', which Android's does. Kodi froze while stopping it (rig run
# 51474661336, Android 14). First-run set-up switches it off anyway, and Kodi lists it as optional.
UNUSED = ('service.xbmc.versioncheck',)
SHARED = ('migration/bundled-bootstrap', 'migration/import-overlays')


# A free channel is a menu of eight playlists that Kodi opens one after another: 8 to 26 s in rig run 51481708471, and one gave up at the app's 30 s limit.
# The Windows app already cuts it to one quality and its sound track (live.py _trimmed); Android gets the same.
# The copy goes to Kodi over an address on the phone itself (android_channel.py): as a file it never opened (run 51484134192).
CHANNEL = (
    ("if not picked and os.name == 'nt' and seen:", 'if not picked and seen:'),
    ('        return path\n    except Exception as err:', '        import android_channel\n        return android_channel.serve(path)\n    except Exception as err:'),
    # Kodi asked our own address what kind of file it is and waited 8 s for the answer, on every channel in run 51502330512 (the same address
    # answers in 0.01 s outside Kodi; why not inside is not known). Told the kind, it does not ask.
    ("        xbmc.Player().play(picked or card['url'], item)", "        if str(picked).startswith('http://127.0.0.1:'):\n            item.setMimeType('application/vnd.apple.mpegurl')\n            item.setContentLookup(False)\n            xbmcgui.Window(10000).setProperty('KodiIOS.Android.Channel', picked + '\\n' + card['url'])     # Play on TV (android_tv.py)\n        xbmc.Player().play(picked or card['url'], item)"),
    # A tap while the page redraws itself (new logos, a new guide) crashed Kodi (run 51508788945): Kodi hands over the tapped card without holding on
    # to it, and the redraw deletes it. Stock desktop Kodi died of the same within a second; with this lock it did not in 5 million taps.
    ('    class Page(xbmcgui.WindowXMLDialog):\n        def onInit(self):', '    class Page(xbmcgui.WindowXMLDialog):\n        lists = threading.RLock()\n\n        def onInit(self):'),
    ('            ctl.reset()\n            ctl.addItems(built)', '            with self.lists:\n                ctl.reset()\n                ctl.addItems(built)'),
    ('            ctl.reset()\n            built = items(cards, xbmcgui)\n            self.filled[control_id] = (cards, built)\n            ctl.addItems(built)',
     '            built = items(cards, xbmcgui)\n            with self.lists:\n                ctl.reset()\n                self.filled[control_id] = (cards, built)\n                ctl.addItems(built)'),
    ('            item = self.getControl(control_id).getSelectedItem()', '            with self.lists:\n                item = self.getControl(control_id).getSelectedItem()'),
    ('                item = self.getControl(lp.TABLIST).getSelectedItem()', '                with self.lists:\n                    item = self.getControl(lp.TABLIST).getSelectedItem()'),
)
# The pages keep the iPhone's back arrows (owner, DEC-AND-010): Android's own Back button does not stay on the screen. Both do the same.
BACK = (
    # Back while a video fills the screen ends it, as the player's arrow does. Kodi's own rule only leaves the picture, and the video played on behind Home.
    ('navigation.py', "</touch></global><window11106>",
     "</touch></global><fullscreenvideo><keyboard><backspace>PlayerControl(Stop)</backspace></keyboard></fullscreenvideo><window11106>"),
)

# Play on TV reaches Roku, Chromecast and smart TVs directly instead of AirPlay (owner, DEC-AND-008). 1.1 has the search and the ways to play, switched
# off, and one approved sheet: here it lists the TVs found. The words are those left after WORDS. The sheet's foot holds two lines.
TV = (
    ('cast.py', 'SEARCH_OTHER_TVS=False', 'SEARCH_OTHER_TVS=True'),
    ('cast.py', "SEARCHING='Looking for more TVs on this Wi-Fi…'", "SEARCHING='Looking for TVs on this Wi-Fi…'"),
    ('cast.py', "AIRPLAY_NOTE='AirPlay streams from this phone, so keep Kodi open.'", "AIRPLAY_NOTE='The TV plays the video itself.'"),
    ('cast.py', "NONE_FOUND=('No other TV answered on this Wi-Fi. Check the TV is on the same network. On a Roku: Settings › System › '\n            'Advanced system settings › Control by mobile apps › Network access: Default.')",
     "NONE_FOUND='No TV found. Check that it is on and on the same Wi-Fi.'"),
    ('cast.py', "props={'subtitle':subtitle,'note':note,", "props={'subtitle':subtitle,'note':SEARCHING if searching else note if tvs else NONE_FOUND,"),
    ('cast.py', "  try:found['tvs']=cast.find_tvs(phone,cast.http_get)\n", "  try:\n   import android_tv\n   found['tvs']=android_tv.find(cast,phone,lambda text:xbmc.log(text,xbmc.LOGINFO))\n"),
    ('cast.py', ' if not slow_on_airplay_ok(xbmc,dialog,playing):return\n', ''),
    ('cast.py', " url,needs_phone=cast.stream_url(playing,phone)\n", " url,needs_phone=cast.stream_url(playing,phone)\n import android_tv\n"
     " url,needs_phone=android_tv.address(playing,url,needs_phone,home.getProperty(android_tv.CHANNEL))\n if needs_phone:dialog.ok('Play on TV',android_tv.PHONE_ONLY);return\n"),
    ('resources/lib/cast.py', "'Channel Store, then try again. A Roku TV with AirPlay (Settings › Apple AirPlay and HomeKit) can also use '\n          '\"Apple TV / AirPlay TV\".')", "'Channel Store, then try again.')"),
    ('resources/lib/pages.py', "img(56,56,40,40,MEDIA+'airplay.png')", "img(56,56,40,40,ICONS+'tv.png')"),
    ('resources/lib/player_osd.py', "(7102,MEDIA+'airplay.png',CAST,", "(7102,'special://skin/extras/icons/tv.png',CAST,"),
    ('resources/lib/player_osd.py', "icon.endswith('airplay.png')", "icon.endswith('/tv.png')"),
)

# No P2P on Android yet (owner, DEC-AND-002): every way 1.1 has into it ends in android_debrid.py, which asks for a sign-in or says what happened.
P2P = (
    ('resources/lib/own_play.py', "    if 'choose' not in deps and values.get('action') in ('own_play', 'play') and not (",
     "    import android_debrid\n    if 'pool' not in deps and values.get('action') in ('own_play', 'play') and android_debrid.missing():\n"
     "        own_pipeline.line(deps.get('log'), 'play result=none why=no_service (no P2P on Android)')\n        done()\n        android_debrid.ask()\n        return None\n"
     "    if 'choose' not in deps and values.get('action') in ('own_play', 'play') and not ("),
    ('resources/lib/own_play.py', "        no_service_notice(getattr(result, 'why', ''), state, bool(deps.get('token')))\n",
     "        done()\n        android_debrid.say(getattr(result, 'why', ''))\n        return result\n"),
    ('resources/lib/provider_fallback_hooks.py', 'def direct(selected,request,cancel=None):\n',
     "def direct(selected,request,cancel=None):\n import android_debrid;android_debrid.say();return None\n"),
    ('resources/lib/provider_fallback_hooks.py', '  return not debrid_pick.usable()', '  return False'),
    ('resources/lib/elementum_download.py', ' try:\n  import xbmc,xbmcgui,cache_tune,vpn_hint,torrent_prompt\n except ImportError:return\n',
     " import android_debrid;android_debrid.say();raise Canceled('P2P is in development on Android')\n"),
    ('resources/lib/peer_download.py', '        return not debrid_pick.services(alldebrid_token=debrid_token.get())\n', '        return False\n'),
    ('download.py', '   import peer_download\n   if peer_download.wanted():', '   import android_debrid,peer_download\n   if android_debrid.missing():android_debrid.ask();return True\n   if peer_download.wanted():'),
)

# Lock files go to internal storage: Android 14's shared storage refuses flock (android_lock.py).
LOCKS = (
    ('resources/lib/file_lock.py', "    with open(path, 'a+b') as guard:", "    import android_lock\n    with open(android_lock.place(path), 'a+b') as guard:"),
    ('resources/lib/cast.py', " with open(os.path.join(folder,'play-on-tv.lock'),'a') as lock:", " import android_lock\n with open(android_lock.place(os.path.join(folder,'play-on-tv.lock')),'a') as lock:"),
    ('resources/lib/sports_jet.py', "    guard = open(os.path.join(folder, 'sports-jet-scan.lock'), 'a')", "    import android_lock\n    guard = open(android_lock.place(os.path.join(folder, 'sports-jet-scan.lock')), 'a')"),
)


# Not pages but jobs the app starts by itself: each call counts.
AGAIN = ('sports_jet_run', 'sports_remind', 'reimagined_values', 'tabs_sync', 'refresh_rows', 'customise_counts', 'prepare_check', 'library_scan', 'resume_uploads', 'source_watch')
# Three faults of 1.1 fixed for Android only (docs/ISSUES.md AND-7), and three places that named a folder or a file an Android phone does not have.
FIXES = (
    # The card puts the icons folder in front, so a full address gave no picture: a blank orange tile. The same play sign lies in that folder.
    ('resources/lib/setup_items.py', "'special://skin/extras/portrait/play.png'", "'play.png'"),
    # A plain row has only its arrow on the right, so its grey line may run up to it; the others keep room for the word there.
    ('resources/lib/settings_page.py', "  rows+=p.label(x,y+84,w-x-340,50,P('sub',k),'p_cap',p.GREY,'left')\n",
     "  plain='String.IsEqual(Window(Home).Property(KodiIOS.Setup.%d.kind),grey)'%k\n"
     "  rows+=''.join(p.label(x,y+84,w-x-room,50,P('sub',k),'p_cap',p.GREY,'left','<visible>%s</visible>'%c) for room,c in ((110,plain),(340,'!'+plain)))\n"),
    # Premiumize cloud: the place downloads go stands under its name instead of running into it, and every grey line fits.
    ('resources/lib/settings_page.py', "          p.label(x,88,w-x-330,56,P(n,'sub'),'p_foot',p.GREY,'left','<scroll>false</scroll>')+\n          p.label(w-PAD-34-20-300,0,300,h,P(n,'value'),",
     "          p.label(x,88,w-x-(203 if n==1 else 90),56,P(n,'sub'),'p_foot',p.GREY,'left','<scroll>false</scroll>')+\n          p.label(w-PAD-34-20-300,0,300,h,P(n,'value'),"),
    ('resources/lib/premiumize_cloud_ui.py', "'Your cloud videos appear in Movies and TV shows.' if shown else 'Your cloud videos are hidden from Movies and TV shows.'",
     "'In Movies and TV shows' if shown else 'Hidden from Movies and TV shows'"),
    ('resources/lib/premiumize_cloud_ui.py', "'Every folder and video in your Premiumize cloud.'", "'All your folders and videos'"),
    ('resources/lib/premiumize_cloud_ui.py', "'New downloads are sent to one place.', download_route.LABEL.get(place, ''), 'chevron'", "download_route.LABEL.get(place, ''), '', 'chevron'"),
    ('resources/lib/premiumize_cloud_ui.py', "'Signs Premiumize out everywhere. Your files stay in your account.'", "'Your files stay in your account'"),
    ('resources/lib/premiumize_account.py', "    return ('Account %s \\u00b7 %s' % (info['account'], used)) if info.get('account') else used\n", "    return used   # an account number is up to nine digits and pushed the rest off the line\n"),
    # The page says "Signed in" while nothing is known yet, so it opens only for someone who is: anybody else gets the sign-in, as reimagined_values.py does.
    ('premiumize_cloud_page.py', " logic=debrid_services.Page(choose,Ops(xbmc,profile),profile)\n",
     " logic=debrid_services.Page(choose,Ops(xbmc,profile),profile)\n if not download_route.premiumize_signed(profile):\n"
     "  xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,more_signin_page,premiumize)');return\n"),
    ('resources/lib/updates.py', "def run(check_only=False):\n import urllib.parse,xbmc,xbmcaddon,xbmcgui,xbmcvfs\n",
     "def run(check_only=False):\n import urllib.parse,xbmc,xbmcaddon,xbmcgui,xbmcvfs\n"
     " if not check_only:xbmcgui.Dialog().ok('Check for updates','New Android versions are not announced here yet. You get them the same way as this one.')\n"
     " return None   # the builds listed there are for iPhones\n"),
    ('export_logs.py', ".with_name('Kodi Logs')\n", ".with_name('Kodi Logs')\n import android_files;destination=android_files.shared('Kodi Logs') or destination\n"),
    ('export_logs.py', "'\\nFiles → On My iPhone → Kodi → Kodi Logs. Share this .log when reporting a problem.'", "'\\n'+android_files.where(dest)+' Share this .log when reporting a problem.'"),
    # A page takes seconds to open on a slow phone, and three taps on Search Settings laid three of it over each other (owner's log, AND-17). 1.1 ignores
    # extra taps on the Sports pages only; here on every page. A tap counts as extra while the same page with the same words is less than 6 s old and still open.
    ('default.py', " twice=False\n if page.startswith('sports') and page not in ('sports_jet_run','sports_remind'):\n",
     " twice=False;guarded=page not in %r;mark='KodiIOS.Opening.'+'.'.join([page]+sys.argv[1:])\n if guarded:\n" % (AGAIN,)),
    # Looking and marking under one lock: two of three taps looked in the same instant, both saw nothing, and both opened (run 51671567508, Android 12).
    ('default.py', "   import xbmcgui;home=xbmcgui.Window(10000);mark='KodiIOS.Opening.'+page;began_at=home.getProperty(mark)\n   if began_at and time.time()-float(began_at)<6:twice=True\n   else:home.setProperty(mark,str(time.time()))\n",
     "   import file_lock,xbmcgui;home=xbmcgui.Window(10000)\n   with file_lock.exclusive(xbmcvfs.translatePath('special://temp/kodi-ios-opening.lock')):\n    began_at=home.getProperty(mark)\n"
     "    if began_at and time.time()-float(began_at)<6:twice=True\n    else:home.setProperty(mark,str(time.time()))\n"),
    ('default.py', "   if page.startswith('sports'):\n    try:import xbmcgui;xbmcgui.Window(10000).clearProperty('KodiIOS.Opening.'+page)\n",
     "   if guarded:\n    try:import xbmcgui;xbmcgui.Window(10000).clearProperty(mark)\n"),
    # Live > Edit: its arrow is a Close button, which Kodi hands to the page as Back, and the page went back once more for the tap itself. So Live opened twice,
    # one over the other, and after a search the arrow left the page instead of clearing the search (AND-18).
    ('live_edit.py', "            if control == ep.BACK:\n                self.back()\n", "            if control == ep.BACK:\n                pass   # its Close arrives in onAction\n"),
    ('addon_zip.py', " return [(str(docs/'Inbox'),'Shared with Kodi'),", " import android_files\n return [(android_files.DOWNLOADS,'Download folder'),"),
)


def android_copy(source, target):
    """The base checkout with every iPhone-only condition asking for Android instead. Returns {file: count}."""
    shutil.copytree(source, target, ignore=shutil.ignore_patterns('.git', '__pycache__'))
    changed = {}
    for folder in SHARED:
        for path in sorted((target / folder).rglob('*')):
            if path.suffix in ('.py', '.xml', '.po') and path.is_file():
                data = path.read_bytes()
                worded = data
                for old, new in WORDS:
                    worded = worded.replace(old.encode(), new.encode())
                if worded != data:
                    path.write_bytes(worded)
                    data = worded
                if OLD.encode() in data:
                    path.write_bytes(data.replace(OLD.encode(), NEW.encode()))
                    changed[path.relative_to(target).as_posix()] = data.count(OLD.encode())
    if 'migration/bundled-bootstrap/service.py' not in changed:
        raise ValueError('The shared start-up service no longer asks for iOS: check the Android copy')
    library = target / 'migration/bundled-bootstrap/resources/lib'
    settings = target / 'migration/bundled-bootstrap/resources/settings.xml'
    text = settings.read_text(encoding='utf-8')
    if text.count(CHECK) != 1:
        raise ValueError('The update check setting changed: check the Android copy')
    settings.write_text(text.replace(CHECK, CHECK.replace('>true<', '>false<')), encoding='utf-8')
    for name in ('android_skin.py', 'android_screen.py', 'android_channel.py', 'android_tv.py', 'android_debrid.py', 'android_lock.py', 'android_top.py', 'android_files.py', 'native_open.py'):
        shutil.copy2(ROOT / 'migration/android/bootstrap' / name, library)
    live = target / 'migration/bundled-bootstrap/live.py'
    text = live.read_text(encoding='utf-8')
    for old, new in CHANNEL:
        if text.count(old) != 1:
            raise ValueError('live.py changed: check how Android opens a channel')
        text = text.replace(old, new)
    live.write_text(text, encoding='utf-8')
    for name, old, new in TV + P2P + LOCKS + FIXES:
        path = target / 'migration/bundled-bootstrap' / name
        text = path.read_text(encoding='utf-8')
        if text.count(old) != 1:
            raise ValueError('%s changed: check what Android changes there (%s)' % (name, old[:60]))
        path.write_text(text.replace(old, new), encoding='utf-8')
    text = (library / 'portrait.py').read_text(encoding='utf-8')
    for old, new in SCREEN:
        if text.count(old) != 1:
            raise ValueError('portrait.py changed: check the Android screen height (%s)' % old)
        text = text.replace(old, new)
    (library / 'portrait.py').write_text(text, encoding='utf-8')
    for name, old, new in BACK:
        text = (library / name).read_text(encoding='utf-8')
        if text.count(old) != 1:
            raise ValueError('%s changed: check Back during a video on Android' % name)
        (library / name).write_text(text.replace(old, new), encoding='utf-8')
    with open(library / 'portrait.py', 'a') as stream:
        stream.write('\nimport android_top;android_top.use(globals())   # added by scripts/android_payload.py\n')
    with open(library / 'bootstrap.py', 'a') as stream:
        stream.write('\nimport android_skin;android_skin.use(globals())   # added by scripts/android_payload.py\n')
    loose = [p.name for p in (target / 'migration').rglob('*.py') if '.flock(' in p.read_text(encoding='utf-8', errors='replace') and 'android_lock.place(' not in p.read_text(encoding='utf-8', errors='replace')]
    if loose:
        raise ValueError('A lock on shared storage, which Android 14 refuses: %s' % loose)
    brand = target / 'scripts/build_customized_ipa.py'       # the skin's name, which bootstrap.py compares with FUSE_NAME
    text = brand.read_text(encoding='utf-8')
    if text.count("'Kodi iOS Reimagined'") != 1:
        raise ValueError('build_customized_ipa.py changed: check the app name on Android')
    brand.write_text(text.replace("'Kodi iOS Reimagined'", "'Kodi Reimagined'"), encoding='utf-8')
    named = leftovers(target)
    if named:
        raise ValueError('Sentences that name iOS or an iPhone (WORDS): %s' % named)
    return changed


def leftovers(target):
    """Every string of the shared code, settings and names that a person could read and that names iOS, an iPhone or its apps."""
    found, apple = [], re.compile(r'iOS|iPhone|in Safari|Files app|AirDrop')
    for folder in SHARED:
        for path in sorted((Path(target) / folder).rglob('*')):
            if path.suffix == '.py':
                tree = ast.parse(path.read_text(encoding='utf-8'))
                notes = {id(n.value) for n in ast.walk(tree) if isinstance(n, ast.Expr)}
                texts = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in notes]
            elif path.suffix in ('.xml', '.po'):
                texts = [line for line in path.read_text(encoding='utf-8').splitlines() if not line.startswith('#')]
            else:
                continue
            found += ['%s: %s' % (path.name, text.strip()[:90]) for text in texts if apple.search(text) and not UNSEEN.search(text)]
    return found


# The first start builds Home's rows with no_reload and stored the check value of the file as it was BEFORE. So the next visit to Home saw another value,
# built everything again (14 s on the owner's phone) and drew every page anew, over the show just tapped (AND-13). The value of the new file is stored first.
ROWS = 'addons/script.skinvariables/resources/lib/shortcuts/template.py'
BUILT_ONCE = (("        if no_reload:\n            return\n\n        xbmc.Monitor().waitForAbort(0.5)\n"
               "        xbmc.executebuiltin('Skin.SetString({},{})'.format(self.hashname, get_hashvalue()))  # Update hashvalue with new content to avoid loop\n"),
              ("        xbmc.executebuiltin('Skin.SetString({},{})'.format(self.hashname, get_hashvalue()))  # Update hashvalue with new content to avoid loop\n"
               "        if no_reload:\n            return\n\n        xbmc.Monitor().waitForAbort(0.5)\n"))


def built_once(text):
    if text.count(BUILT_ONCE[0]) != 1:
        raise ValueError("script.skinvariables changed: check that Home's rows are built once on Android")
    return text.replace(*BUILT_ONCE)


KEYS = 'system/keymaps/keyboard.xml'


def back_leaves(text):
    """Android's Back reaches Kodi as the backspace key. While a text field has the focus, Kodi asks <VirtualKeyboard> what a key means, and there
    backspace takes a letter away: Back never left Search Settings (AND-20). Words are typed on the phone's own keyboard, which has its own."""
    start = text.index('<VirtualKeyboard>')
    head, part = text[:start], text[start:]
    old = '<backspace>Backspace</backspace>'
    if part.count(old) != 1:
        raise ValueError("Kodi's keyboard.xml changed: check that Back leaves a page with a text field")
    return head + part.replace(old, '<backspace>Back</backspace>')


def forgiving_copies(text):
    """Kodi's own Python stops a file copy when Android refuses to copy the security label onto shared storage (errno 13, rig run
    51470831812, first-run skin copy). Refused labels are skipped, as Python already does for 'not permitted' and 'not supported'."""
    old = b'errno.EPERM, errno.ENOTSUP, errno.ENODATA,\n'
    if text.count(old) != 1:
        raise ValueError("Kodi's shutil.py changed: check the Android copy fix")
    return text.replace(old, old.replace(b'errno.EPERM,', b'errno.EPERM, errno.EACCES,'))


def foundation(apk, app):
    """Kodi's own files from the official APK, in the place the iPhone assembly expects them. Returns the add-ons Kodi supplies."""
    app.mkdir(parents=True)
    with zipfile.ZipFile(apk) as archive:
        for item in archive.infolist():
            parts = item.filename.split('/')
            if parts[0] == 'assets' and len(parts) > 2 and parts[1] in FOLDERS and '..' not in parts and not item.is_dir():
                if parts[1] == 'addons' and parts[2] in UNUSED:
                    continue
                target = app.joinpath(*parts[1:])
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(archive.read(item))
    found = {}
    for descriptor in sorted((app / 'addons').glob('*/addon.xml')):
        node = ET.parse(descriptor).getroot()
        found[node.get('id')] = [{'version': node.get('version')}]
    return found


def build(source, apk, output):
    output = Path(output).resolve()
    if output.exists() or ROOT in output.parents:
        raise ValueError('A new folder outside the checkout is required')
    output.mkdir(parents=True)
    changed = android_copy(Path(source), output / 'source')
    found = foundation(apk, output / 'foundation/Kodi.app')
    (output / 'foundation.json').write_text(json.dumps({'found': found}))
    sys.path.insert(0, str(output / 'source/scripts'))
    import build_import_review as review
    import build_customized_ipa as ipa
    review.build(output / 'bundle', output / 'foundation.json')
    bundle = output / 'bundle/Kodi-iOS-Customized-Import.zip'
    # The four steps of the iPhone assembly that touch iOS itself. Everything else runs unchanged.
    ipa.allow_local_network = lambda app: None                 # Info.plist permissions
    ipa.ios_portrait.allow_portrait = lambda app: None         # Info.plist orientations (Android: android_rig.upright)
    ipa.ios_portrait.black_launch_screen = lambda app: None    # iOS launch pictures
    # No glass bar, Kodi executable, Elementum or fallback providers are given: the skin draws its own tab bar.
    app, details = ipa.prepare(output / 'foundation/Kodi.app', bundle, ipa.digest(bundle.read_bytes()), output / 'work')
    assets = output / 'assets'
    assets.mkdir()
    for folder in FOLDERS:
        shutil.move(str(app / folder), str(assets / folder))
    with zipfile.ZipFile(apk) as archive:
        target = assets / SHUTIL
        target.parent.mkdir(parents=True)
        target.write_bytes(forgiving_copies(archive.read('assets/' + SHUTIL)))
    rows = assets / ROWS
    rows.write_text(built_once(rows.read_text(encoding='utf-8')), encoding='utf-8')
    keys = assets / KEYS
    keys.write_text(back_leaves(keys.read_text(encoding='utf-8')), encoding='utf-8')
    sys.path.insert(0, str(ROOT / 'migration/android/bootstrap'))
    import android_top
    still = android_top.missing(assets / 'addons/skin.arctic.fuse.3/portrait')
    if still:
        raise ValueError('Pages that would open with their title off the screen on Android: %s' % still)
    native = [p.relative_to(assets).as_posix() for p in assets.rglob('*') if p.suffix in ('.dylib', '.framework')]
    if native:
        raise ValueError('iOS native files in the Android payload: %s' % native[:5])
    report = {'platform_conditions': changed, 'addons': details['addon_ids'], 'pruned': details['pruned_addons'],
              'accounts_included': False, 'elementum': False, 'fallback_providers': False}
    (output / 'android-payload.json').write_text(json.dumps(report, indent=1, default=str))
    for folder in ('source', 'foundation', 'work', 'bundle'):
        shutil.rmtree(output / folder, ignore_errors=True)
    return assets


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for name in ('source', 'apk', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    print(build(args.source, args.apk, args.output))

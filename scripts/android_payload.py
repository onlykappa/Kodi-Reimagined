"""The app for Android: the iPhone build's own assembly, laid over Kodi's official Android files.

  android_payload.py [--source BASE] --apk OFFICIAL.apk --output NEW_DIR [--sideways]

--sideways: with the pages for a tablet held sideways. Without it nothing of them is in the app, and a tablet stays upright.

BASE is a checkout with the shared app, by default the one this script lies in. It is copied, and only the copy is changed, so the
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
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile

import addon_repairs
import shared_files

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
# Is it a tablet? (tablet.py): Android says its density itself; the two commands stay as the second way.
TABLET = (('    import subprocess\n    for command in', '    import android_screen, subprocess\n    said = android_screen.density()\n    if said:\n        return said\n    for command in'),)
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
    ('iPhone and Google Drive', 'Phone and Google Drive'), 
    ('not available on iPhone yet', 'not available on Android yet'), ('(built-in iPhone engine)', '(P2P, not on Android yet)'), ('its built-in iPhone engine', 'its built-in engine'),
    ('in Safari', 'in your browser'), ('opens Safari', 'opens your browser'), ("t('Safari')", "t('your browser')"),
    ('A .txt file from the Files app', 'A .txt file on this phone'), ('Download it to the Files app', 'Download it'),
    ('Send one to Kodi with Share or AirDrop, or copy it into the Kodi folder with the Files app.', 'Save one in your Download folder, then open this page again.'),
    ('Zips sent with Share or AirDrop and ones copied into the Kodi folder are', 'Zips in your Download folder and in the Kodi folder are'),
    ('Sent with Share or AirDrop', 'Files sent to Kodi'), ("else 'iPhone')", "else 'this phone')"),
    (r'Files \u203a On My iPhone \u203a Kodi \u203a Kodi Updates', r'Download \u203a Kodi Updates'), ('Saved to Files › On My iPhone › Kodi › Kodi Updates › ', 'Saved: '),
    ('Kodi iOS Reimagined', 'Kodi Reimagined'), ('Kodi iOS Automatic Setup', 'Kodi Reimagined Automatic Setup'),
    ('Kodi iOS First Run', 'Kodi Reimagined First Run'), ("r'^Kodi iOS\\s+'", "r'^Kodi (?:iOS|Reimagined)\\s+'"), ("APP = 'Kodi iOS'", "APP = 'Kodi Reimagined'"),
    ("'Kodi iOS'", "'Kodi'"), ('Notification(Kodi iOS,', 'Notification(Kodi,'), ('Restart Kodi iOS to', 'Restart Kodi to'), ('the Kodi iOS skin', 'the Kodi Reimagined skin'),
    ('=== Kodi iOS support log ===', '=== Kodi Reimagined for Android support log ==='), ('Arctic Fuse iOS — Navigation', 'Navigation'), ('Kodi-iOS migration project', 'Kodi Reimagined'),
    ('iOS took the audio from Kodi (a call or another app), so', 'A call or another app took the audio from Kodi, so'), ('Calls or iOS resource limits can', 'A call or the phone can'),
    ("Apple's AI super resolution needs iOS 26. Videos", 'Not on Android yet. Videos'), ("Apple's AI super resolution · iOS 26", 'AI super resolution'), ("with Apple's AI super", 'with AI super'),
    ("Apple's AI model", 'the AI model'),  ('A one-time download from Apple', 'A one-time download'),
    ('AI Upscale needs iOS 26 (not available on this device)', 'AI Upscale is not available on this device'), ('memory than iOS gives an app', 'memory than an app gets'),
    ('Automatic iOS setup', 'Automatic setup'), ('the reviewed iOS migration', 'Kodi Reimagined'), ('migration add-ons on iOS', 'migration add-ons'), ('Explicit iOS-only action', 'Explicit action'),
    ("'iOS only'", "'Android only'"), ('or other non-iOS Kodi', 'or other Kodi'),
)
# Strings that name iOS or an iPhone and are not shown: log lines, the browser names sites expect, page markers, and one word two files compare.
UNSEEN = re.compile(r'^\s*(Kodi iOS[ :]|\[?Kodi-iOS|<\?xml|<!--)|Mozilla/|Kodi/21|needs iOS 26$|\^Kodi \(\?:iOS|"IOSSignInTrakt|\s+if force:')
# Kodi's own version check starts an outside program when Python says 'linux', which Android's does. Kodi froze while stopping it (rig run
# 51474661336, Android 14). First-run set-up switches it off anyway, and Kodi lists it as optional.
UNUSED = ('service.xbmc.versioncheck',)
# Android's own modules (migration/android/bootstrap), laid into the app's library; parts_there looks for each in the finished files.
OWN = ('android_skin.py', 'android_screen.py', 'android_channel.py', 'android_tv.py', 'android_subs.py', 'android_lock.py', 'android_top.py',
       'android_files.py', 'android_updates.py', 'android_update_page.py', 'android_first.py', 'native_open.py',
       'android_notices.py', 'android_java.py', 'android_whole.py', 'android_turn.py')
# Written, but not in the app yet: nothing calls them and they are not packed. They wait for their trial on a running Android; then they move up into OWN.
NOT_PACKED_YET = ('android_downloads.py',)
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
)
# The pages keep the iPhone's back arrows (owner, DEC-AND-010): Android's own Back button does not stay on the screen. Both do the same.
BACK = (
    # Back while a video fills the screen ends it, as the player's arrow does. Kodi's own rule only leaves the picture, and the video played on behind Home.
    ('navigation.py', "</touch></global><window11106>",
     "</touch></global><fullscreenvideo><keyboard><backspace>PlayerControl(Stop)</backspace></keyboard></fullscreenvideo><window11106>"),
)

# What Android's WORDS leave about AirPlay in sentences a person can reach. Android has no AirPlay and no Apple TV (owner, DEC-AND-008).
AIRPLAY_WORDS = (
    ('while Kodi gets it ready for AirPlay.', 'while Kodi gets it ready.'),      # before the next lines, which would say "Kodi ... for Kodi"
    ('in Kodi and over AirPlay,', 'in Kodi,'), ('in Kodi and on AirPlay', 'in Kodi'), ('Kodi and AirPlay', 'Kodi'), ('ready for AirPlay', 'ready for Kodi'), ('Ready for AirPlay', 'Ready for Kodi'),
    ('there is no copy for AirPlay and no AI Upscale', 'there is nothing for AI Upscale to use'), ('It works with AirPlay, and AI Upscale can use it.', 'AI Upscale can use it.'),
    ('Seeks straight away over AirPlay', 'Seeks straight away'),
)
HOW_TV = "            ('Roku with Media Assistant', 'Best for 4K. Kodi on your phone is the server, so keep it open.'),\n            ('Or the Roku’s own AirPlay', 'It sends the prepared file in pieces as the TV asks for them.'),\n            ('If a TV refuses it', 'The app tries once more as 1080p H.264.'),\n            ('Captions', 'On a Roku they follow the Roku’s own caption setting.'),\n"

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
    ('cast.py', " url,needs_phone=cast.stream_url(playing,phone)\n", " url,needs_phone=cast.stream_url(playing,phone)\n import android_tv\n film=xbmc.getInfoLabel('VideoPlayer.TVShowTitle') or xbmc.getInfoLabel('VideoPlayer.Title')\n"
     " url,needs_phone=android_tv.address(playing,url,needs_phone,home.getProperty(android_tv.CHANNEL))\n if needs_phone:android_tv.not_sent(xbmc,playing,'phone_only');tell(xbmc,dialog,film,android_tv.say(android_tv.PHONE_ONLY),heading='Play on TV',again=False);return\n"
     " why=url and android_tv.refused(playing,url,home.getProperty(android_tv.CHANNEL))\n if why:android_tv.not_sent(xbmc,playing,'site_only' if why==android_tv.SITE_ONLY else 'no_answer');tell(xbmc,dialog,film,android_tv.say(why),heading='Play on TV',again=False);return\n"),
    # A download that AirPlay has not converted yet is put in the converter's queue first. Android has no converter, so it goes on to the TV's own checks.
    ('cast.py', "  if ident and cast_ready.not_ready(", "  if library and ident and cast_ready.not_ready("),
    # A TV that takes the link may still never play it. The phone's video is paused, not stopped, until the TV says it plays; else a message, and it plays on here.
    ('cast.py', "  if library:\n   paused_here=not xbmc", "  if True:\n   paused_here=not xbmc"),
    ('cast.py', " try:\n  if tv['kind']=='roku':\n   if preserve_picture:", " import android_tv,android_subs\n watch=android_tv.begin(tv,cast,dialog)\n android_subs.ready(xbmc,dialog,cast,tv,url,_SENT[0])\n try:\n  if tv['kind']=='roku':\n   if preserve_picture:"),
    ('cast.py', " if _BANNER[0]:   # \"Playing on <TV>\"", " if watch and not served:\n  import xbmcgui\n  why=android_tv.handed_over(watch,xbmc,dialog,player,lambda:xbmcgui.Window(10000).getProperty(TV_STOP)=='1',_sent)\n"
     "  if why:\n   restore_phone()\n   if why!='left':notices.note('problem',\"Play on TV couldn't start\",tv['name']+': '+why);problem(why,tv['name'])\n   return\n"
     " if _BANNER[0]:   # \"Playing on <TV>\""),
    # The subtitle a person chose goes along to a Roku or a Chromecast (android_subs.py): a small file on the home Wi-Fi, gone when the TV has read it.
    ('cast.py', "   else:route=cast.roku_play(tv['host'],url,title,cast.http_post)\n", "   else:route=cast.roku_play(tv['host'],url,title,android_subs.post(cast.http_post))\n"),
    ('cast.py', " __import__('p2p_leave').first(xbmc) or player.stop();notices.note('info',('Streaming to ' if served else 'Sent to ')+tv['name'],title or '')\n",
     " __import__('p2p_leave').first(xbmc) or player.stop();notices.note('info',('Streaming to ' if served else 'Sent to ')+tv['name'],title or '')\n __import__('android_subs').wait(xbmc)\n"),
    ('cast.py', " finally:_sent('failed','error');_SENT[0]=before", " finally:__import__('android_subs').close();_sent('failed','error');_SENT[0]=before"),
    ('resources/lib/cast.py', "      send(transport,'urn:x-cast:com.google.cast.media',{'type':'LOAD',", "      send(transport,'urn:x-cast:com.google.cast.media',__import__('android_subs').load({'type':'LOAD',"),
    ('resources/lib/cast.py', "                    'metadata':{'metadataType':0,'title':title or 'Kodi'}}})\n", "                    'metadata':{'metadataType':0,'title':title or 'Kodi'}}}))\n"),
    ('resources/lib/cast.py', "def chromecast_play(host,url,title,connect=None,timeout=20,start=0):\n", "def chromecast_play(host,url,title,connect=None,timeout=45,start=0):\n import android_tv;said=android_tv.CastState(url);session=None\n"),
    ('resources/lib/cast.py', "      transport=app['transportId']\n", "      transport=app['transportId'];session=app.get('sessionId')\n"),
    ('resources/lib/cast.py', "    raise RuntimeError(payload.get('type'))\n   elif payload.get('type')=='MEDIA_STATUS' and transport:\n    loaded=True;break\n  if not loaded:raise RuntimeError('Chromecast did not start the video')\n",
     "    break\n   elif payload.get('type')=='MEDIA_STATUS' and transport:\n    state=said.feed(payload)\n    if state:loaded=state=='playing';break\n"
     "  if not loaded:\n   if session:send('receiver-0','urn:x-cast:com.google.cast.receiver',{'type':'STOP','requestId':3,'sessionId':session})   # it must not start later by itself\n"
     "   raise TVRefused(android_tv.say(android_tv.NOT_STARTED))\n"),
    # AirPlay's two add-on settings are never shown (level 4); they stay, because the shared code reads them.
    ('resources/settings.xml', '<setting id="airplay_button" type="boolean" label="32027"><level>0</level>', '<setting id="airplay_button" type="boolean" label="32027"><level>4</level>'),
    ('resources/settings.xml', '<setting id="airplay_sdr_copy_for_hdr" type="boolean" label="32035"><level>0</level>', '<setting id="airplay_sdr_copy_for_hdr" type="boolean" label="32035"><level>4</level>'),
    # Check for updates is Android's own (board v1.5/mobile-09, A to D): its own page, only .apk files (android_updates.py).
    ('check_updates.py', " import updates\n updates.run(", " import android_updates\n android_updates.run("),
    # The quiet look at the start too: with the iPhone's checker it would offer the iPhone's file. On since 2027-01-01 (the owner: "2 solid"), as on the other devices.
    ('service.py', "getSettingBool('check_on_start'):updates.run(check_only=True)", "getSettingBool('check_on_start'):__import__('android_updates').run(check_only=True)"),
    ('resources/lib/settings_page.py', "updates_phone_page,coming_soon_page\n", "updates_phone_page,coming_soon_page,android_update_page\n"),
    ('resources/lib/settings_page.py', "p.FOLDER+'/'+updates_phone_page.WINDOW:updates_phone_page.page(p).encode(),", "p.FOLDER+'/'+android_update_page.WINDOW:android_update_page.page(p).encode(),"),
    ('navigation_menu.py', "('AirPlay & Bluetooth devices','airplay'),", ""),
    # "How it works › Watching on a TV": the iPhone's page is about AirPlay, and there the phone is the server. An Android TV opens the video itself.
    ('resources/lib/how_it_works_rows.py', "'Roku and AirPlay'", "'Roku, Chromecast, smart TV'"),
    ('resources/lib/how_it_works_rows.py', "'Play on TV is on the finished movie’s page.'", "'Play on TV is in the video controls.'"),
    ('resources/lib/how_it_works_rows.py', HOW_TV,
     "            ('Start a video', 'Then tap the TV button in the video controls.'),\n"
     "            ('Pick your TV', 'Roku, Chromecast, Google TV or a smart TV on the same Wi-Fi.'),\n"
     "            ('The TV plays it itself', 'On a Roku, add the free Media Assistant channel first.'),\n"
     "            ('If it cannot', 'Videos from Google Drive or saved on the phone do not reach a TV yet.'),\n"),
    ('resources/lib/library_rows.py', "('AirPlay', t('Ready, seeks instantly'))", "(t('Play on TV'), t('Ready, seeks instantly'))"),
    ('resources/lib/library_rows.py', "('AirPlay',t('Prepared during playback if needed'))", "(t('Play on TV'),t('The TV plays it itself'))"),
    ('resources/lib/cast.py', "'Channel Store, then try again. A Roku TV with AirPlay (Settings › Apple AirPlay and HomeKit) can also use '\n          '\"Apple TV / AirPlay TV\".')", "'Channel Store, then try again.')"),
    ('resources/lib/pages.py', "img(56,56,40,40,MEDIA+'airplay.png')", "img(56,56,40,40,ICONS+'tv.png')"),
    ('resources/lib/player_osd.py', "(7102,MEDIA+'airplay.png',CAST,", "(7102,'special://skin/extras/icons/tv.png',CAST,"),
    ('resources/lib/player_osd.py', "icon.endswith('airplay.png')", "icon.endswith('/tv.png')"),
)

# No P2P swaps: the shared 1.5 code shuts it on everything that is not Windows (p2p_switch.windows looks at os.name, which is 'posix' on Android), and its
# phone routing finds hosted files for somebody who is not signed in. scripts/test_android_copy.py holds the copy to that.

# Lock files go to internal storage: Android 14's shared storage refuses flock (android_lock.py).
LOCKS = (
    ('resources/lib/file_lock.py', "    with open(path, 'a+b') as guard:", "    import android_lock\n    with open(android_lock.place(path), 'a+b') as guard:"),
    ('resources/lib/cast.py', " with open(os.path.join(folder,'play-on-tv.lock'),'a') as lock:", " import android_lock\n with open(android_lock.place(os.path.join(folder,'play-on-tv.lock')),'a') as lock:"),
    ('resources/lib/sports_jet.py', "    guard = open(os.path.join(folder, 'sports-jet-scan.lock'), 'a')", "    import android_lock\n    guard = open(android_lock.place(os.path.join(folder, 'sports-jet-scan.lock')), 'a')"),
)


# Not pages but jobs the app starts by itself: each call counts.
AGAIN = ('sports_jet_run', 'sports_remind', 'reimagined_values', 'tabs_sync', 'refresh_rows', 'customise_counts', 'prepare_check', 'library_scan', 'resume_uploads', 'source_watch', 'item_state', 'stop_cut')
# Downloads "to This phone" go to Download/Kodi Downloads, where the person can find them; Kodi's own folder cannot be opened by other apps.
DOWNLOADS = (
    ('resources/lib/pc_downloads.py', '    """Videos\\\\Kodi Downloads; on the phone, the app\'s own Kodi Downloads folder."""\n',
     '    """Download/Kodi Downloads; Kodi\'s own folder when Android does not let Kodi write there."""\n'
     '    import android_files\n    found = None if videos else android_files.shared(TOP)\n    if found:\n        return str(found)\n'),
    ('resources/lib/library_scan.py', "selected=str(documents/'Kodi Downloads')", "import android_files;selected=str(android_files.shared('Kodi Downloads') or documents/'Kodi Downloads')"),
    ('../import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_downloaded.py', "  if os.name=='nt':   # Windows:",
     "  found.append('/storage/emulated/0/Download/Kodi Downloads/'+('Movies' if kind=='movie' else 'TV Shows'))\n  if os.name=='nt':   # Windows:"),
    # Android may stop Kodi in the background. The notice that a download started says so; the same sentence is how its row is found again.
    ('resources/lib/own_download.py', "t('%s \\u00b7 It is in Library when it finishes')", "t('%s \\u00b7 Keep Kodi open. If it closes, it carries on next time')"),
    ('resources/lib/notices.py', "waiting=label+' \\u00b7 It is in Library when it finishes'", "waiting=label+' \\u00b7 Keep Kodi open. If it closes, it carries on next time'"),
)

# Notices about downloads in Android's own notification area, and its question "Allow notifications?" at the first download a person starts (android_notices.py).
NOTICES = (
    ('resources/lib/download_notice.py', "        import native_notify\n        for head,", "        import android_notices,native_notify\n        for head,"),
    ('resources/lib/download_notice.py', "(send or native_notify.send)(", "(send or android_notices.send)("),
    ('resources/lib/own_download.py', "    def queue_fn(item, request, quality, deps_request=None):\n", "    def queue_fn(item, request, quality, deps_request=None):\n        __import__('android_notices').wanted(request)\n"),
    ('resources/lib/hosted_download.py', "    import own_download\n    folder = own_download.state_dir(profile)\n    movie =", "    __import__('android_notices').wanted(request)\n    import own_download\n    folder = own_download.state_dir(profile)\n    movie ="),
    ('service.py', "  threading.Thread(target=defer(40,pc_downloads_loop),daemon=True).start()\n",
     "  threading.Thread(target=defer(40,pc_downloads_loop),daemon=True).start()\n"
     "  def android_notices_loop():\n"
     "   import android_notices\n"
     "   try:android_notices.run(xbmc,xbmcgui,profile,profile/'addon_data/service.kodi.ios.bootstrap',life.waitForAbort,lambda:not gate_window.getProperty(LOCK),log)\n"
     "   except Exception as error:diagnostics.log_exception(xbmc,'android_notices',error)\n"
     "  threading.Thread(target=android_notices_loop,daemon=True).start()\n"
     "  def android_whole_loop():\n"
     "   import android_whole\n"
     "   try:android_whole.run(xbmc,xbmcvfs.translatePath('special://xbmc/'),life.waitForAbort,log)\n"
     "   except Exception as error:diagnostics.log_exception(xbmc,'android_whole',error)\n"
     "  threading.Thread(target=android_whole_loop,daemon=True).start()\n"
     "  def android_turn_loop():\n"
     "   import android_turn\n"
     "   try:android_turn.run(xbmc,xbmcvfs.translatePath('special://skin/'),life.waitForAbort,lambda:not gate_window.getProperty(LOCK),log)\n"
     "   except Exception as error:diagnostics.log_exception(xbmc,'android_turn',error)\n"
     "  threading.Thread(target=android_turn_loop,daemon=True).start()\n"),
)


# Three faults of 1.1 fixed for Android only (docs/ISSUES.md AND-7), and three places that named a folder or a file an Android phone does not have.
FIXES = (
    # Three errors a page wrote into Kodi's log for nothing (round 52594877960): asking Kodi for an add-on or a list that is not there is an error line, also when the
    # code catches it. The first two ask whether Elementum is there, which on a phone it never is; the third fills a list only the Windows Live page has.
    ('../import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_downloaded.py', "   xbmcaddon.Addon('plugin.video.elementum');return None\n",
     "   import xbmc\n   if xbmc.getCondVisibility('System.HasAddon(plugin.video.elementum)'):return None\n"),
    ('../import-overlays/plugin.video.kodi.ios.watch/resources/lib/ios_downloaded.py', "  e=xbmcaddon.Addon('plugin.video.elementum')\n",
     "  import xbmc\n  if not xbmc.getCondVisibility('System.HasAddon(plugin.video.elementum)'):raise LookupError\n  e=xbmcaddon.Addon('plugin.video.elementum')\n"),
    ('live.py', "            self.fill(QUICK, recent)\n", ""),
    # A plain row has only its arrow on the right, so its grey line may run up to it; the others keep room for the word there.
    ('resources/lib/settings_page.py', "  rows+=p.label(x,y+84,w-x-340,50,P('sub',k),'p_cap',p.GREY,'left')\n",
     "  plain='String.IsEqual(Window(Home).Property(KodiIOS.Setup.%d.kind),grey)'%k\n"
     "  rows+=''.join(p.label(x,y+84,w-x-room,50,P('sub',k),'p_cap',p.GREY,'left','<visible>%s</visible>'%c) for room,c in ((110,plain),(340,'!'+plain)))\n"),
    # Premiumize cloud: the place downloads go stands under its name instead of running into it, and every grey line fits.
    ('resources/lib/settings_page.py', "          p.label(x,88,w-x-330,56,P(n,'sub'),'p_foot',p.GREY,'left','<scroll>false</scroll>')+\n          p.label(w-PAD-34-20-300,0,300,h,P(n,'value'),",
     "          p.label(x,88,w-x-(203 if n==1 else 90),56,P(n,'sub'),'p_foot',p.GREY,'left','<scroll>false</scroll>')+\n          p.label(w-PAD-34-20-300,0,300,h,P(n,'value'),"),
    ('resources/lib/premiumize_cloud_ui.py', "t('Your cloud videos appear in Movies and TV shows.') if shown else t('Your cloud videos are hidden from Movies and TV shows.')",
     "t('In Movies and TV shows') if shown else t('Hidden from Movies and TV shows')"),
    ('resources/lib/premiumize_cloud_ui.py', "'Every folder and video in your Premiumize cloud.'", "'All your folders and videos'"),
    ('resources/lib/premiumize_cloud_ui.py', "t('New downloads are sent to one place.'), t(download_route.label(place)), 'chevron'", "t(download_route.label(place)), '', 'chevron'"),
    ('resources/lib/premiumize_cloud_ui.py', "'Signs Premiumize out everywhere. Your files stay in your account.'", "'Your files stay in your account'"),
    ('resources/lib/premiumize_account.py', "    return (t('Account %s \\u00b7 %s') % (info['account'], used)) if info.get('account') else used\n", "    return used   # an account number is up to nine digits and pushed the rest off the line\n"),
    # The page says "Signed in" while nothing is known yet, so it opens only for someone who is: anybody else gets the sign-in, as reimagined_values.py does.
    ('premiumize_cloud_page.py', " logic=debrid_services.Page(choose,Ops(xbmc,profile),profile)\n",
     " logic=debrid_services.Page(choose,Ops(xbmc,profile),profile)\n if not download_route.premiumize_signed(profile):\n"
     "  xbmc.executebuiltin('RunScript(service.kodi.ios.bootstrap,more_signin_page,premiumize)');return\n"),
    ('export_logs.py', " try:\n  dest=diagnostics.export(", " import android_files;destination=android_files.shared('Kodi Logs') or destination\n try:\n  dest=diagnostics.export("),
    ('export_logs.py', "'\\nFiles → On My iPhone → Kodi → Kodi Logs. Share this .log when reporting a problem.'", "'\\n'+android_files.report(dest)"),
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
    # Board v1.5/mobile-11: the navigation recovery row in Help is the iPhone's only.
    ('resources/lib/reimagined_settings.py', "'info', 'recovery', 'activity')", "'info', 'activity')"),
    # The iPhone's service says "ask me later" to TMDb Helper's sync question after its first imports; those take seconds on a slow phone, so here it is the first thing it does.
    ('service.py', "_IMPORT_STARTED=time.monotonic()\nsys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))\n",
     "_IMPORT_STARTED=time.monotonic()\nsys.path.insert(0,os.path.join(os.path.dirname(os.path.abspath(__file__)),'resources','lib'))\nif __name__=='__main__':import android_first;android_first.run()\n"),
    ('addon_zip.py', " return [(str(docs/'Inbox'),t('Shared with Kodi')),", " import android_files\n return [(android_files.DOWNLOADS,t('Download folder')),"),
)

# A list a person imports is looked for in Download first, and an export goes there.
PICKS = (
    ('favourites_import_page.py', "fallback=lambda: dialog.browse(1, t('Choose a text file'), 'files', '.txt|.text|.md', False, False, ''))",
     "fallback=lambda: __import__('android_files').pick(dialog, t('Choose a text file'), '.txt|.text|.md'))"),
)
# The same for files that come with a join: the saved links (29cd3e98) and the phone's Add-ons pages (feature/ios-1.5-b). A file that is not there yet is passed over; once it is, its line must fit like any other.
COMING = (
    ('saved_sources.py', "gui.Dialog().browse(1, t('Import shared catalogue'), 'files', '.json')", "__import__('android_files').pick(gui.Dialog(), t('Import shared catalogue'), '.json')"),
    ('saved_sources.py', "gui.Dialog().browse(0, t('Export shared catalogue'), 'files')", "__import__('android_files').export_folder(gui.Dialog(), t('Export shared catalogue'))"),
    ('saved_links_page.py', "self.gui.Dialog().browse(1,t('Import saved links'),'files','.json')", "__import__('android_files').pick(self.gui.Dialog(),t('Import saved links'),'.json')"),
    ('saved_links_page.py', "self.gui.Dialog().browse(0,t('Export saved links'),'files')", "__import__('android_files').export_folder(self.gui.Dialog(),t('Export saved links'))"),
    # The phone's zip page (board mobile-22 screen 4): "Other folder" showed only with Apple's file window. Android gets Kodi's own, starting in Download.
    ('resources/lib/zip_phone.py', "    lib = addon_zip.picker()\n", "    lib = 'android'\n"),
    ('resources/lib/zip_phone.py', "addon_zip.pick_from_files(lib, xbmc)", "__import__('android_files').pick(xbmcgui.Dialog(), t('Other folder'), '.zip')"),
    ('resources/lib/addons_phone_page.py', "'Opens the phone’s own file window'", "'Look in another folder on this phone'"),
)


def coming(root, swaps=COMING):
    """The swaps whose file is already in this copy."""
    return tuple(swap for swap in swaps if (Path(root) / 'migration/bundled-bootstrap' / swap[0]).is_file())


def android_copy(source, target):
    """The base checkout with every iPhone-only condition asking for Android instead. Returns {file: count}."""
    def skipped(folder, names):
        # the rig's own downloads and results lie beside the checkout's folders on the build machine
        outside = {'rig', 'avd', 'payload'} if Path(folder) == Path(source) else set()
        return {name for name in names if name in outside | {'.git', '__pycache__', 'bundled-bootstrap'} or name.startswith(shared_files.FLAT)}
    shutil.copytree(source, target, ignore=skipped)
    shared_files.lay(source, target / SHARED[0])      # as in the app; the changes below name the files by that
    changed = {}
    for folder in SHARED:
        for path in sorted((target / folder).rglob('*')):
            if path.suffix in ('.py', '.xml', '.po') and path.is_file():
                data = path.read_bytes()
                worded = data
                for old, new in WORDS + AIRPLAY_WORDS:
                    worded = worded.replace(old.encode(), new.encode())
                if worded != data:
                    path.write_bytes(worded)
                    data = worded
                if OLD.encode() in data:
                    path.write_bytes(data.replace(OLD.encode(), NEW.encode()))
                    changed[path.relative_to(target).as_posix()] = data.count(OLD.encode())
    if 'migration/bundled-bootstrap/service.py' not in changed:
        raise ValueError('The shared start-up service no longer asks for iOS: check the Android copy')
    sys.path.insert(0, str(ROOT / 'migration/android'))
    import words
    words.add(target)      # the other languages of what Android says differently
    words.reword(target, WORDS + AIRPLAY_WORDS)
    library = target / 'migration/bundled-bootstrap/resources/lib'
    for name in OWN:
        shutil.copy2(ROOT / 'migration/android/bootstrap' / name, library)
    # The app's own name is set in one place (migration/android/foundation.json).
    updater = library / 'android_updates.py'
    named = "PACKAGE = 'org.xbmc.kodi'"
    text = updater.read_text(encoding='utf-8')
    if text.count(named) != 1:
        raise ValueError('android_updates.py changed: check where the app name is written')
    updater.write_text(text.replace(named, 'PACKAGE = %r' % json.loads((ROOT / 'migration/android/foundation.json').read_text(encoding='utf-8'))['kodi']['package']), encoding='utf-8')
    live = target / 'migration/bundled-bootstrap/live.py'
    text = live.read_text(encoding='utf-8')
    for old, new in CHANNEL:
        if text.count(old) != 1:
            raise ValueError('live.py changed: check how Android opens a channel')
        text = text.replace(old, new)
    live.write_text(text, encoding='utf-8')
    for name, old, new in TV + LOCKS + DOWNLOADS + NOTICES + FIXES + PICKS + coming(target):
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
    text = (library / 'tablet.py').read_text(encoding='utf-8')
    for old, new in TABLET:
        if text.count(old) != 1:
            raise ValueError('tablet.py changed: check how Android says its density')
        text = text.replace(old, new)
    (library / 'tablet.py').write_text(text, encoding='utf-8')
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
    said = list(_sentences(target))        # read once for both
    named = leftovers(target, said)
    if named:
        raise ValueError('Sentences that name iOS or an iPhone (WORDS): %s' % named)
    named = airplay_left(target, said)
    if named:
        raise ValueError('Sentences about AirPlay or Apple TV (AIRPLAY_WORDS, AIRPLAY_ONLY): %s' % named)
    return changed


def leftovers(target, said=None):
    """Every string of the shared code, settings and names that a person could read and that names iOS, an iPhone or its apps."""
    apple = re.compile(r'iOS|iPhone|in Safari|^Safari$|Files app|AirDrop')
    return ['%s: %s' % (path.name, text.strip()[:90]) for path, text in (_sentences(target) if said is None else said) if apple.search(text) and not UNSEEN.search(text)]


# Every sentence of the copy that still says AirPlay, Apple TV or the like, by its first words. None can be reached: they speak while AirPlay runs (Android has no
# AirPlay library, so Play on TV never offers it), on the pages of AI Upscale and of the iPhone's updates, which Android does not open, or only in the log.
# airplay_left() stops the build at any other sentence: reword it in AIRPLAY_WORDS, or show that nobody can reach it and add it here.
AIRPLAY = re.compile(r"AirPlay|AirDrop|Apple TV(?!\+)|Apple's|Screen Mirroring|TestFlight|SideStore")
AIRPLAY_LOG = re.compile(r'^\s*Kodi[- ]iOS|^[\w./]*$|^<\?xml')
AIRPLAY_ONLY = {
    'cast.py': ('Slow on AirPlay', 'Playing with AirPlay', "AirPlay didn't start", 'Apple TV / AirPlay TV', '  (Screen Mirroring)', 'Uploads paused for AirPlay',
                'They start again on their own when AirPlay', "AirPlay couldn't play this", "Apple's AirPlay player can't play", '%s\n\nYou can still use Screen Mirroring',
                'Opening the video for AirPlay', 'Choose your TV in the AirPlay list', 'MFi_AirPlay_Device'),
    'navigation_menu.py': ('The AirPlay button is not part of this build.',),
    'strings.po': ('msgid "Also show Apple\'s AirPlay audio button during playback"', 'msgid "AirPlay: send HDR films to the TV as SDR"'),      # two settings at level 4 (TV)
    'settings.xml': ('<setting id="airplay_sdr_copy_for_hdr" type="boolean" label="32035"><level>4</level>',),
    'airplay_flow.py': ('in the AirPlay list', 'Choose your TV in the AirPlay list', 'Choose a TV in the AirPlay list', "AirPlay can't send this video", "AirPlay couldn't play this"),
    'airplay_recover.py': ('The TV is not receiving the video fast enough.',),
    'library_tools.py': ('Playing with AirPlay', "AirPlay couldn't play this", "AirPlay didn't start", 'An Apple TV', 'The TV connected but did not fetch the video.',
                         'Try again. If it stops at the same point, Screen Mirroring', 'A TV with AirPlay built in', 'AirPlay ended on the TV', "Apple's player did not start"),
    'library_tools_page.py': ('AirPlay check',),
    'prepare_cloud.py': ('The prepared file is not marked ready',),
    'reimagined_settings.py': ('AirPlay test',),      # a row marked hidden
    'slowdown.py': ('Slower while AirPlay plays',),
    'work_state.py': ('Slower while AirPlay plays',),
    'speech_check.py': ('speech check: this AirPlay framework',),
    'updates.py': ('\n\nOpen your sideloader (SideStore/AltStore)',),
    'updates_phone_page.py': ('Open SideStore or AltStore',),
    'upscale_cloud.py': ('AI Upscale is not available on this device (needs KodiAirPlay',),
    'upscale_main_page.py': ('Copies are made in the background and play on the TV with AirPlay.',),
    'upscale_measure.py': ('This build has no AI upscaler (KodiAirPlay',),
    'upscale_page.py': ('Copies are made in the background like a conversion and play on the TV with AirPlay.',),
    'service.py': ('AirPlay preparation framework is missing', 'preview strip: this AirPlay framework', 'AirPlay: the TV is not receiving', 'AirPlay: the TV connection dropped',
                   'AirPlay: this stream is too slow', 'AirPlay is over, so downloads'),
}


def _sentences(target):
    """(file, text) of every string of the shared code, settings and names that a person could read."""
    for folder in SHARED:
        for path in sorted((Path(target) / folder).rglob('*')):
            if path.suffix == '.py':
                texts, notes = [], set()
                for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):       # a statement comes before what is in it
                    if isinstance(node, ast.Expr):
                        notes.add(id(node.value))
                    elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in notes:
                        texts.append(node.value)
            elif path.suffix in ('.xml', '.po'):
                texts = [line for line in path.read_text(encoding='utf-8').splitlines() if not line.startswith('#')]
            else:
                continue
            for text in texts:
                yield path, text


def airplay_left(target, said=None):
    """Sentences about AirPlay that are not in AIRPLAY_ONLY."""
    return ['%s: %s' % (path.name, text.strip()[:90]) for path, text in (_sentences(target) if said is None else said) if AIRPLAY.search(text) and not AIRPLAY_LOG.search(text)
            and not text.startswith(AIRPLAY_ONLY.get(path.name, ())) and not text.strip().startswith(AIRPLAY_ONLY.get(path.name, ()))]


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


def old_sources(addons, left_out):
    """Stop the build when an add-on source the phones no longer pack is in the app (build_customized_ipa.PHONE_LEFT_OUT)."""
    packed = [name for name in left_out if (Path(addons) / name).exists()]
    if packed:
        raise ValueError('Old add-on sources in the Android payload: %s' % packed)


def inputs(folder):
    """The pinned parts the iPhone's build gives its assembly too: YouTube, ResolveURL, the modules, the "Choose a version" page, the providers' add-ons and the five subtitle fonts.
    Not its Apple parts (AirPlay, glass bar, Kodi's iOS program). Every file is checked against its pin by the fetchers."""
    import fetch_elementum_inputs
    import fetch_subtitle_fonts
    import provider_addons
    parts = {name: Path(folder) / name for name in ('elementum', 'providers', 'fonts')}
    fetch_elementum_inputs.run(parts['elementum'], airplay={'left out': 'Android has no AirPlay'})
    provider_addons.run(parts['providers'])
    fetch_subtitle_fonts.run(parts['fonts'])
    return parts


GONE = ('plugin.video.elementum', 'script.elementum.burst')      # besides the shared lists of dropped add-ons


def parts_there(assets):
    """Stop the build when a pinned part is not in the finished files, or one that was dropped is. Asked of the pins themselves, so a new part is asked for as well:
    until 2026-12-29 they were all left out without a word."""
    import build_customized_ipa as ipa
    import provider_addons
    assets = Path(assets)
    addons, boot = assets / 'addons', assets / 'addons' / ipa.BOOT / 'resources'
    lock = json.loads((ROOT / 'migration/elementum-ios/source-lock.json').read_text(encoding='utf-8'))
    fonts = json.loads((ROOT / 'migration/subtitle-fonts/source-lock.json').read_text(encoding='utf-8'))['fonts']
    left_out = set(ipa.PHONE_LEFT_OUT) | set(provider_addons.PHONE_DROPPED) | set(GONE)
    wanted = {name for spec in lock['modules'] for name in spec['trees']} | {name for name, spec in lock['extras'].items() if spec['install'] == 'app'}
    wanted |= {spec['id'] for spec in provider_addons.phone_lock()['packages']} | {'inputstream.adaptive'}
    wanted -= left_out
    listed = {node.text for node in ET.parse(assets / 'system/addon-manifest.xml').getroot()}
    missing = sorted(name for name in wanted if not (addons / name / 'addon.xml').is_file())
    missing += sorted(name + ' (not switched on)' for name in wanted - listed if (addons / name / 'addon.xml').is_file())
    missing += ['the "Choose a version" page: ' + name for name in ('lib/deck_picker.py', *('skins/Default/' + rel for rel in ipa.deck_page_files())) if not (boot / name).is_file()]
    missing += ['Android\'s own ' + name for name in OWN if not (boot / 'lib' / name).is_file()]
    missing += ['subtitle font ' + font['file'] for font in fonts if not (assets / 'media/Fonts' / font['file']).is_file()]
    if missing:
        raise ValueError('Not in the Android app: %s' % ', '.join(missing))
    still = sorted(name for name in left_out if (addons / name).exists() or name in listed)
    still += sorted(p.relative_to(assets).as_posix() for p in assets.rglob('*') if p.name.lower().startswith(('kodiairplay', 'kodiglassbar', 'elementum.framework')))
    if still:
        raise ValueError('Still in the Android app: %s' % ', '.join(still))


def settings_named(addons, sideways):
    """Startup.xml names every skin setting before a script can ask for one (skin_setting_names.py). The iPhone's assembly made the list and the upright page, the step
    for sideways pages its own. Asked of the finished files: what Android adds may name settings too, and a package without the list would only have an old start page."""
    import skin_setting_names as names
    for file in (names.LIB + '/' + names.setting_names.FILE, *(names.SKIN + '/%s/Startup.xml' % folder for folder in ('portrait', 'tablet')[:1 + bool(sideways)])):
        if not (Path(addons) / file).is_file():
            raise ValueError('Not in the Android app: ' + file)
    return names.complete(addons)


def sideways_pages(assets, scripts):
    """A tablet held sideways. In a Python of its own: it loads the page makers once more, as a PC's, out of Android's copy."""
    subprocess.run([sys.executable, '-B', str(scripts / 'tablet_package.py'), '--base', str(assets)], check=True)


def build(source, apk, output, sideways=False):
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
    # No glass bar and no Kodi executable are given: the skin draws its own tab bar.
    app, details = ipa.prepare(output / 'foundation/Kodi.app', bundle, ipa.digest(bundle.read_bytes()), output / 'work', **inputs(output / 'inputs'))
    assets = output / 'assets'          # from here on the finished files: the P2P stop below reads these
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
    if sideways:
        sideways_pages(assets, output / 'source/scripts')
    old_sources(assets / 'addons', ipa.PHONE_LEFT_OUT)
    import android_youtube
    android_youtube.add(assets)
    parts_there(assets)
    named = settings_named(assets / 'addons', sideways)
    addon_repairs.check(assets / 'addons', 'android')      # put in by the iPhone's assembly (ipa.prepare)
    sys.path.insert(0, str(ROOT / 'migration/android'))
    import words
    words.check(assets)
    import android_no_p2p
    android_no_p2p.check(assets)
    native = [p.relative_to(assets).as_posix() for p in assets.rglob('*') if p.suffix in ('.dylib', '.framework')]
    if native:
        raise ValueError('iOS native files in the Android payload: %s' % native[:5])
    report = {'platform_conditions': changed, 'addons': details['addon_ids'], 'pruned': details['pruned_addons'],
              'setting_names': named, 'accounts_included': False, 'elementum': False, 'fallback_providers': True}
    (output / 'android-payload.json').write_text(json.dumps(report, indent=1, default=str))
    for folder in ('source', 'foundation', 'work', 'bundle', 'inputs'):
        shutil.rmtree(output / folder, ignore_errors=True)
    return assets


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--source', type=Path, default=ROOT)
    for name in ('apk', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--sideways', action='store_true')
    args = parser.parse_args()
    print(build(args.source, args.apk, args.output, args.sideways))

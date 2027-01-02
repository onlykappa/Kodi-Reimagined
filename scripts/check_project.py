#!/usr/bin/env python3
"""Check every publishable file, source-secret matches and snapshot references.

Uses Python's standard library. Reports file/rule locations, never secret values.
This is a conservative local scanner, not a guarantee that all secrets are detectable.
"""
import argparse
import collections
import hashlib
import json
import io
import zipfile
import stat
import sys
from pathlib import Path
import re
import subprocess
import urllib.parse
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
SENSITIVE_KEY = re.compile(r'password|passwd|token|secret|api[_.-]?key|credential|authorization|cookie|client[_.-]?id', re.I)
# A pattern that needs this exact text cannot match without it, and looking for plain text is many times faster than the pattern. Only case-exact ones and signs, so nothing is let through.
NEEDS = {'private-key': ('-----BEGIN ',), 'google-api-key': ('AIza',), 'google-access-token': ('ya29.',), 'google-refresh-token': ('1//',), 'slack-token': ('xox',), 'jwt': ('eyJ',), 'credential-url': ('://', '@')}
PATTERNS = {
    'private-key': re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----'),
    'github-token': re.compile(r'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,})\b'),
    'google-api-key': re.compile(r'\bAIza[A-Za-z0-9_-]{30,}\b'),
    'google-access-token': re.compile(r'\bya29\.[A-Za-z0-9_.-]{20,}'),
    'google-refresh-token': re.compile(r'\b1//[A-Za-z0-9_-]{20,}'),
    'aws-access-key': re.compile(r'\b(?:AKIA|ASIA)[A-Z0-9]{16}\b'),
    'slack-token': re.compile(r'\bxox[baprs]-[A-Za-z0-9-]{20,}\b'),
    'jwt': re.compile(r'\beyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\b'),
    'credential-url': re.compile(r'(?:https?|smb|ftp)://[^\s/<]+:[^\s/<]+@', re.I),
    'assigned-secret': re.compile(r'''(?ix)(?:["']?(?:api[_-]?key|access[_-]?token|refresh[_-]?token|client[_-]?secret|password|passwd)["']?)\s*[:=]\s*["']([A-Za-z0-9_+/.=-]{12,})["']'''),
}
FORBIDDEN_EXTENSIONS = {'.ipa','.deb','.mobileprovision','.p12','.pfx','.zip','.zst','.tgz','.tar','.db','.sqlite','.sqlite3','.log','.mp4','.mkv','.mov','.avi','.mp3','.flac','.jpg','.jpeg','.png','.webp','.pem','.key','.so','.dll','.dylib','.exe','.strm'}
ALLOWED_TOP_LEVEL = {'README.md','ROADMAP.md','.gitignore','migration','docs','scripts','inventory','snapshot','reports',
                     'AGENTS.md','LICENSE','.agents','.claude'}   # agent instructions and project skills (DEC-026)
# DEC-075 (owner, 2026-11-30): images are allowed in docs/images/ only, so the README and docs can show what the app does.
# Mock screens and diagrams only: never film artwork, posters, logos, Apple fonts or marks (APPLE-UI-POLICY 5.4). 1.5 MB each.
DOC_IMAGE_DIR = 'docs/images/'
DOC_IMAGE_SUFFIXES = {'.png','.jpg','.jpeg','.webp'}
DOC_IMAGE_MAX = 1_500_000
ALLOWED_SUFFIXES = {'.md','.json','.py','.xml','.xsp','.po'}   # .po: Kodi add-on label strings (settings.xml needs numbered labels)
BROWSER_READER_FILES = {'migration/browser-chrome-reader/' + name for name in
                        ('lease.js', 'native-worker.js', 'pagination.js', 'popup.html', 'popup.js', 'reader-core.js')}
README_IMAGES = {'docs/images/%s.png' % n for n in ('home', 'live', 'customisation', 'library', 'sports', 'notifications', 'settings', 'setup-checklist', 'setup-drive', 'setup-alldebrid')}
# The approved Sports boards carry their pictures inside. By name, and no larger than they are.
SPORTS_BOARDS = {'docs/design/windows/windows-sports-%s.html' % n: size for n, size in (('home-round-3b', 1_220_000), ('league-page-round-3', 1_120_000), ('leagues-round-3', 1_840_000),
                 ('live-now-round-3', 1_170_000), ('pages-round-3', 2_260_000), ('upcoming-round-3', 1_170_000))}
# The services' own logos the app shows (where each comes from: SOURCES.txt beside them). By name: any other picture is still refused.
LOGOS = 'migration/bundled-bootstrap/resources/logos/'
BRAND_LOGOS = {LOGOS + 'brand_%s.png' % n for n in ('alldebrid', 'premiumize', 'protonvpn', 'realdebrid', 'simkl', 'tmdb', 'torbox')}
PORTRAIT_FILES = {'docs/design/settings-31-report-a-problem-mockups.html','docs/design/settings-32-safe-update-mockups.html','docs/design/settings-33-safe-update-copy-missing-mockups.html',
                  'migration/windows/mockups/kodi-settings-windows-proposed.html',LOGOS + 'SOURCES.txt',
                  '.github/workflows/android-kodi.yml','migration/android/kodi/build-kodi-android.sh',
                  'scripts/android_clips.sh','scripts/android_ready.sh','migration/android/private-build/android-test-build.yml','migration/android/private-build/new-android-key.ps1',
                  'migration/android/public-build/android-library-and-app.yml','migration/android/public-build/android-rounds.yml','migration/android/public-build/android-update.yml','migration/android/public-build/android-favourites.yml','migration/ios-portrait/public-build/kodi-executable.yml',
                  '.github/workflows/kodi-ios-portrait.yml','migration/ios-portrait/build-kodi-ios.sh','migration/ios-portrait/kodi-21.3-portrait.patch',
                  '.github/workflows/glassbar-ios.yml','migration/glassbar-ios/build-glassbar.sh',
                  'docs/design/debrid-services-mockups.html','docs/design/download-routing-mockups.html','docs/design/first-run-signin-mockups.html','docs/design/first-run-watch-history-mockups.html','docs/design/premiumize-cloud-mockups.html','docs/design/reimagined-settings-mockups.html',
                  'docs/design/simkl-mockups.html','docs/design/trakt-page-mockups.html','docs/design/transfers-page-mockups.html','docs/design/where-downloads-go-page-mockups.html','docs/design/windows-accounts-subtitles-mockups.html','docs/design/windows-airplay-mockups.html',
                  'docs/design/windows-airplay-now-v2-mockups.html','docs/design/windows-library-transfers-mockups.html','docs/design/windows-sports-live-now-mockups.html','docs/design/windows-sports-opening-mockups.html','docs/design/windows-sports-sources-mockups.html','docs/design/windows/kodi-settings-windows-proposed.html',
                  'docs/design/windows/movie-details-approved.html','docs/design/windows/movie-details-netflix.html','docs/design/windows/settings-accounts-proposed.html','docs/design/windows/settings-two-column.html','docs/design/windows/show-page-approved.html','docs/design/windows/show-page-netflix.html',
                  'docs/design/windows/status-pages-proposed.html','docs/design/windows/video-settings-proposed.html','docs/design/windows/windows-live-tab-round-4.html','docs/design/windows/windows-sports-game-page-round-3.html','docs/design/windows/windows-sports-home-round-3b.html','docs/design/windows/windows-sports-league-page-round-3.html',
                  'docs/design/windows/windows-sports-leagues-round-3.html','docs/design/windows/windows-sports-live-now-round-3.html','docs/design/windows/windows-sports-pages-round-3.html','docs/design/windows/windows-sports-sources-round-3b.html','docs/design/windows/windows-sports-upcoming-round-3.html','docs/design/windows/windows-sports-upcoming-view-all-round-3.html',
                  'docs/index.html','docs/privacy.html','docs/.nojekyll','docs/design/settings-mockups.html','docs/design/fuse-pages-mockups.html','docs/design/season-pack-mockups.html','docs/design/video-picture-mockups.html','docs/design/ai-upscale-settings-mockups.html','docs/design/library-files-mockups.html','docs/design/download-problems-mockups.html',
                  'docs/design/providers-mockups.html','docs/design/providers-sources-mockups.html','docs/design/providers-final-mockups.html','docs/design/stream-quality-mockups.html','docs/design/stream-quality-sheet-v2-mockups.html','docs/design/up-next-mockups.html','docs/design/quality-picker-v2-mockups.html','docs/design/quality-seeders-mockups.html','docs/design/debrid-choice-mockups.html','docs/design/debrid-signin-mockups.html', 'docs/design/streaming-first-run-open-mockups.html','docs/design/sports-game-streams-mockups.html','docs/design/poster-cards-mockups.html','docs/design/activity-indicator-mockups.html','docs/design/activity-mockups-r4.html',
                  'docs/design/library-status-mockup.html','docs/design/library-tools-mockups.html','docs/design/sports-opening-mockup.html',
                  'docs/design/transfers-simple-mockup.html','docs/design/library-status-mockups-r1.html',
                  'docs/design/sports-landing-mockups.html','docs/design/sports-approved-pages.html','docs/design/sports-list-day-options.html','docs/design/sports-live-now-redesign.html','docs/design/watch-and-live-now-redesign-mockups.html','docs/design/sports-live-now-mockups.html','docs/design/sports-upcoming-mockups.html','docs/design/sports-redesign-mockups.html','docs/design/sports-game-mockups.html','docs/design/sports-upcoming-filter-options.html','docs/design/sports-live-options.html','docs/design/sports-list-rows.html','docs/design/sports-home-tiles.html','docs/design/sports-opening-options.html','docs/design/sports-leagues-mockups.html',
                  'docs/design/player-subtitles-audio-mockups.html','docs/design/subtitles-menu-mockups.html','docs/design/subtitles-manage-mockups.html','docs/design/subtitles-autosync-mockup.html','docs/design/torrent-warning-mockup.html','docs/design/player-scrubber-mockup.html','docs/design/player-controls-mockup-r2.html','docs/design/player-continue-panel-mockup.html',
                  'docs/design/settings-pages-mockups.html','docs/design/how-it-works-mockups.html','docs/design/addon-info-mockups.html','docs/design/addon-pages-mockups.html','docs/design/addon-install-mockups.html','docs/design/sports-streams-mockups.html','docs/design/favourites-manager-mockups.html','docs/design/play-on-tv-connecting-mockups.html','docs/design/play-on-tv-sheet-mockups.html','docs/design/play-on-tv-current-mockups.html','docs/design/play-on-tv-round2-mockups.html',
                  'docs/design/fuse-windows-mockups.html','docs/design/windows-exit-mockups.html','docs/design/ai-upscale-library-mockups.html','docs/design/queue-favourites-mockups.html','docs/design/notification-detail-mockups.html','docs/design/notifications-redesign-mockups.html','docs/design/settings-redesign-mockups.html','docs/design/library-show-mockups.html','docs/design/quality-choice-mockups.html','docs/design/unified-status-mockups.html','docs/design/stream-opening-mockups.html','docs/design/build442-mockups.html','docs/design/favourites-import-bell-mockups.html','docs/design/one-pace-japanese-only-mockup.html','docs/design/addon-updates-mockups.html','docs/design/version-onepace-queue-mockups.html','docs/design/sports-events-mockups.html','docs/design/sports-live-now-format-mockup.html','docs/design/sports-game-pages-interactive.html','docs/design/f1-live-map-mockup.html','docs/design/season-selector-mockups.html','docs/design/season-pinned-mockups.html','docs/design/anticipated-bell-mockups.html','docs/design/season-announced-mockups.html','docs/design/bell-watch-mockups.html','docs/design/sign-in-pages-mockups.html','docs/design/first-run-setup-mockups.html','docs/design/getting-ready-mockups.html','docs/design/set-up-kodi-simple-mockups.html','docs/design/set-up-kodi-sign-in-mockups.html','docs/design/set-up-kodi-subscription-mockups.html','docs/design/streaming-service-mockups.html','docs/design/accounts-cleaner-mockups.html','docs/design/streaming-sections-mockups.html','docs/design/sheets-v2-mockups.html','docs/design/live-tv-mockups.html','docs/design/live-page-redesign-mockups.html','docs/design/torrent-opening-mockups.html','docs/design/torrent-peers-mockups.html','docs/design/sports-opening-loader-mockups.html','docs/design/setup-in-settings-mockups.html','docs/design/setup-items-in-settings-mockups.html','docs/design/source-check-mockups.html','docs/design/sports-sources-mockups.html','docs/design/drive-accounts-mockups.html','docs/design/drive-storage-mockups.html','docs/design/library-status-live-mockups.html','docs/design/library-status-upnext-mockups.html','docs/design/scroll-hint-mockups.html','docs/design/peer-download-mockups.html','docs/design/play-on-tv-loader-mockups.html','migration/windows/mockups/movie-details-approved.html','migration/windows/mockups/movie-details-netflix.html','migration/windows/mockups/show-page-approved.html','migration/windows/mockups/show-page-netflix.html','migration/windows/mockups/settings-accounts-proposed.html','migration/windows/mockups/video-settings-proposed.html','migration/windows/mockups/status-pages-proposed.html'}   # owner mockups (self-contained pages, no images)

# The licence texts that go into the Windows app, and the iPad turner of the simulator look. By name: another file beside them is still refused.
NAMED_TEXTS = {'migration/windows/licences/' + n for n in ('THIRD-PARTY-NOTICES.txt', 'LICENSES/BSD-3-Clause', 'LICENSES/BSD-4-Clause', 'LICENSES/GPL-2.0-only', 'LICENSES/GPL-2.0-or-later',
                                                           'LICENSES/LGPL-2.1-or-later', 'LICENSES/MIT', 'LICENSES/Unlicense')} | {'scripts/simulator/turn.m'}
# The simulator's test film (colour bars and a tone, made with ffmpeg; ios_simulator.FILM). By its content: any other film is refused, under this name too.
TEST_FILM = ('scripts/simulator/test-film.mp4', '8c43c45446d1ea8511eaf7b631da4c03c184adfc0ce80e5c8919dbd944d9ba9f')
# AirPlay MKV remuxer (migration/airplay-ios/remux): C sources, build and test scripts, licence files, its CI.
REMUX_FILES = {'migration/airplay-ios/remux/THIRD-PARTY-NOTICES',
               'migration/airplay-ios/remux/src/kr_boxes.c',
               'migration/airplay-ios/remux/src/kr_boxes.h',
               'migration/airplay-ios/remux/src/kr_prepare.c',
               'migration/airplay-ios/remux/src/kr_prepare.h',
               'migration/airplay-ios/remux/src/kr_upscale.h',
               'migration/airplay-ios/remux/src/kr_upscale.m',
               'migration/airplay-ios/remux/src/kr_upscale_stub.c',
               'migration/airplay-ios/remux/src/kr_speech.c',
               'migration/airplay-ios/remux/src/kr_speech.h',
               'migration/airplay-ios/remux/src/kr_speech.m',
               'migration/airplay-ios/remux/src/kr_thumbs.c',
               'migration/airplay-ios/remux/src/kr_thumbs.h',
               'migration/airplay-ios/remux/src/stb_image_write.h',
               'migration/airplay-ios/build-dav1d.sh',
               'migration/airplay-ios/ffmpeg-mov-pts.patch',
               'migration/airplay-ios/ffmpeg-mov-trun-cts.patch',
               'migration/airplay-ios/ffmpeg-dovi-padding.patch','migration/airplay-ios/ffmpeg-mkv-skip-attachments.patch',
               'migration/airplay-ios/remux/src/kr_color.c',
               'migration/airplay-ios/remux/src/kr_color.h',
               'migration/airplay-ios/remux/src/kr_dovi.c',
               'migration/airplay-ios/remux/src/kr_dovi.h',
               'migration/airplay-ios/remux/tests/make_dovi.py',
               'migration/airplay-ios/remux/LICENSE-LGPL-2.1',
               'migration/airplay-ios/remux/gmplayer/LICENSE',
               'migration/airplay-ios/remux/gmplayer/UPSTREAM-COMMIT',
               'migration/airplay-ios/remux/gmplayer/compat.c',
               'migration/airplay-ios/remux/gmplayer/gm_internal.h',
               'migration/airplay-ios/remux/gmplayer/gm_plan.c',
               'migration/airplay-ios/remux/gmplayer/gm_plan.h',
               'migration/airplay-ios/remux/gmplayer/gm_stream.c',
               'migration/airplay-ios/remux/gmplayer/gm_stream.h',
               'migration/airplay-ios/remux/gmplayer/gm_ts.c',
               'migration/airplay-ios/remux/gmplayer/gm_ts.h',
               'migration/airplay-ios/remux/gmplayer/gmremux.h',
               'migration/airplay-ios/remux/src/kr_audio.c',
               'migration/airplay-ios/remux/src/kr_audio.h',
               'migration/airplay-ios/remux/src/kr_hls.c',
               'migration/airplay-ios/remux/src/kr_hls.h',
               'migration/airplay-ios/remux/src/kr_mp4.c',
               'migration/airplay-ios/remux/src/kr_mp4.h',
               'migration/airplay-ios/remux/src/kr_remux.c',
               'migration/airplay-ios/remux/src/kr_remux.h',
               'migration/airplay-ios/remux/src/kr_source.c',
               'migration/airplay-ios/remux/src/kr_source.h',
               'migration/airplay-ios/remux/src/kr_video.c',
               'migration/airplay-ios/remux/src/kr_video.h',
               'migration/airplay-ios/remux/src/kr_subs.c',
               'migration/airplay-ios/remux/src/kr_subs.h',
               'migration/airplay-ios/remux/src/kr_extsub.c',
               'migration/airplay-ios/remux/src/kr_extsub.h',
               'migration/airplay-ios/remux/tests/make_fixtures.sh',
               'migration/airplay-ios/remux/tests/run_host_tests.sh',
               'migration/airplay-ios/remux/tests/test_remux.c',
               'migration/airplay-ios/build-remux-ffmpeg.sh',
               'migration/airplay-ios/build-libass.sh',
               '.github/workflows/airplay-remux.yml'}

def files():
    return sorted(p for p in ROOT.rglob('*') if '.git' not in p.relative_to(ROOT).parts and not any(part.startswith('shared-flat-') for part in p.relative_to(ROOT).parts) and (p.is_file() or p.is_symlink()))

KNOWN = {}      # a text's digest: what was found in it. The same text gives the same answer, however often one program checks.


def unquoted(s):
    for _ in range(4):
        if '%' not in s:break
        s=urllib.parse.unquote(s)
    return s


def secrets_in(s):
    """The names of the patterns found in this text, with its %-codes read."""
    key=hashlib.sha256(s.encode('utf-8','surrogatepass')).digest()
    if key not in KNOWN:
        KNOWN[key]=[name for name,rx in PATTERNS.items() if all(part in s for part in NEEDS.get(name,())) and rx.search(s)]
    return KNOWN[key]


def source_secrets(userdata):
    values=set()
    def add(value):
        if isinstance(value,str) and len(value.strip())>=8 and value.strip().lower() not in {'redacted','not configured','none','disabled'}:
            values.add(value.strip())
    def walk(value):
        if isinstance(value,dict):
            for key,child in value.items():
                if SENSITIVE_KEY.search(key):add(child)
                walk(child)
        elif isinstance(value,list):
            for child in value:walk(child)
    for p in userdata.rglob('*'):
        if not p.is_file() or p.suffix.lower() not in {'.xml','.json'} or p.stat().st_size>10_000_000:continue
        try:
            if p.suffix.lower()=='.json':walk(json.loads(p.read_text()))
            else:
                root=ET.parse(p).getroot()
                for e in root.iter():
                    if SENSITIVE_KEY.search(e.get('id','')+' '+e.tag):
                        add(e.text);add(e.get('value'))
                        for v in e.findall('.//value'):add(v.text)
            s=p.read_text(errors='replace')
            for rx in PATTERNS.values():
                for m in rx.finditer(s):
                    candidate=m.group(1) if m.lastindex else m.group(0)
                    add(candidate)
        except (ET.ParseError,json.JSONDecodeError,UnicodeError,OSError):continue
    return values

def check(source_userdata=None, git_history=False):
    issues=[];allfiles=files();snapshot=ROOT/'snapshot/userdata'
    def issue(path,rule):issues.append({'path':path.relative_to(ROOT).as_posix(),'rule':rule})
    needles=source_secrets(source_userdata) if source_userdata else set()
    for p in allfiles:
        rel=p.relative_to(ROOT)
        if p.is_symlink():issue(p,'symlink-not-publishable');continue
        if rel.as_posix()=='.gitattributes':
            if p.read_text()!='migration/source-baseline/*.zip filter=lfs diff=lfs merge=lfs -text\nmigration/addon-preserve/*.zip filter=lfs diff=lfs merge=lfs -text\n':issue(p,'unexpected-lfs-policy')
            continue
        if rel.parts[:2]==('migration','addon-preserve') and p.suffix=='.zip':
            try:
                sys.path.insert(0,str(ROOT/'scripts'));import preserve_addons;preserve_addons.verify(rel.as_posix(),needles)
            except Exception:issue(p,'invalid-preserved-addon-archive')
            continue
        if rel.parts[:2]==('migration','source-baseline') and p.suffix=='.zip':
            try:
                records=json.loads((ROOT/'migration/source-baseline/manifest.json').read_text())['archives']
                spec=next(x for x in records if x['path']==rel.as_posix())
                pinned=json.loads((ROOT/'migration/elementum-ios/source-lock.json').read_text())['modules']
                if not any(s['repository']==spec['repository'] and s['commit']==spec['commit'] and s['trees'].get(spec['id'])==spec['git_tree'] for s in pinned):raise ValueError('unreviewed source tree')
                data=p.read_bytes()
                if hashlib.sha256(data).hexdigest()!=spec['sha256'] or len(data)!=spec['bytes']:raise ValueError('digest')
                with zipfile.ZipFile(io.BytesIO(data)) as z:
                    if spec['notice'] not in z.namelist():raise ValueError('notice')
                    seen=set()
                    for entry in z.infolist():
                        name=Path(entry.filename)
                        if name.is_absolute() or '..' in name.parts or '\\' in entry.filename or stat.S_ISLNK(entry.external_attr>>16) or entry.filename in seen or name.parts[0]!=spec['id']:raise ValueError('path')
                        seen.add(entry.filename)
                        if name.suffix.lower() not in {'.py','.xml','.po','.txt','.md','.rst','.png','.jpg','.jpeg'}:raise ValueError('type')
                        body=z.read(entry)
                        if name.suffix.lower() in {'.png','.jpg','.jpeg'}:continue
                        text=body.decode('utf-8')
                        if any(rx.search(text) for rx in PATTERNS.values()):raise ValueError('secret pattern')
                        if any(v in text for v in needles):raise ValueError('private value')
            except Exception:issue(p,'invalid-preserved-source-archive')
            continue
        if rel.as_posix().startswith(DOC_IMAGE_DIR) and p.suffix.lower() in DOC_IMAGE_SUFFIXES:
            if p.stat().st_size>DOC_IMAGE_MAX:issue(p,'oversized-image')
            continue   # a documentation image: no text checks apply
        if rel.parts[0] not in ALLOWED_TOP_LEVEL and rel.as_posix() not in {'.github/workflows/drive-upstream.yml','.github/workflows/ios-foundation.yml','.github/workflows/elementum-ios-probe.yml','.github/workflows/import-review.yml','.github/workflows/prune-releases.yml','.github/workflows/elementum-ios-engine.yml','.github/workflows/airplay-ios.yml','.github/workflows/windows-regression.yml','.github/workflows/windows-package.yml','.github/workflows/windows-release.yml','.github/workflows/move-components.yml','.github/workflows/android-rig.yml'}:issue(p,'unexpected-top-level-file')
        if p.name!='.gitignore' and p.suffix.lower() not in ALLOWED_SUFFIXES and rel.as_posix() not in {'LICENSE','migration/elementum-ios/probe-build.sh','migration/elementum-ios/build-ios-engine.sh','migration/airplay-ios/build-airplay.sh'} and rel.as_posix() not in {'.github/workflows/drive-upstream.yml','.github/workflows/ios-foundation.yml','.github/workflows/elementum-ios-probe.yml','.github/workflows/import-review.yml','.github/workflows/prune-releases.yml','.github/workflows/elementum-ios-engine.yml','.github/workflows/airplay-ios.yml','.github/workflows/windows-regression.yml','.github/workflows/windows-package.yml','.github/workflows/windows-release.yml','.github/workflows/move-components.yml','.github/workflows/android-rig.yml'}:issue(p,'unexpected-file-type')
        if p.suffix.lower() in FORBIDDEN_EXTENSIONS or '.private.' in p.name:issue(p,'private-or-runtime-file')
        if p.stat().st_size>({'docs/ISSUES.md':1_900_000,'migration/import-overlays/plugin.video.kodi.ios.watch/resources/seeds/listings.json':3_000_000,**SPORTS_BOARDS}.get(rel.as_posix(),1_000_000)):issue(p,'oversized-file')   # the shipped first-open lists (make_row_seeds.py) are about 2 MB: the owner chose a bigger app over slow first pages   # the failure log passed 1 MB (never trimmed: ROADMAP rule)
        try:s=p.read_text(encoding='utf-8')
        except UnicodeError:issue(p,'binary-file');continue
        decoded=unquoted(s)
        for name in secrets_in(decoded):issue(p,name)
        if any(value in decoded or value in s for value in needles):issue(p,'matches-private-source-value')
        if p.suffix=='.json':
            try:json.loads(s)
            except json.JSONDecodeError:issue(p,'invalid-json')
        elif p.suffix in {'.xml','.xsp'}:
            try:ET.fromstring(s)
            except ET.ParseError:issue(p,'invalid-xml')
        if rel.parts[0]=='snapshot':
            if re.search(r'(?:/home/|/run/media/|/mnt/|/app/)',decoded):issue(p,'device-specific-absolute-path')
            if re.search(r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b',decoded):issue(p,'email-address')
            if re.search(r'(?:https?|smb|nfs|ftp|sftp|davs?)://',decoded,re.I):issue(p,'unsanitized-network-source')
    manifest=json.loads((ROOT/'reports/snapshot-manifest.json').read_text())
    listed=set()
    for entry in manifest['files']:
        p=ROOT/entry['path'];listed.add(p)
        if not p.is_file():issue(p,'missing-manifest-file');continue
        if hashlib.sha256(p.read_bytes()).hexdigest()!=entry['sha256']:issue(p,'snapshot-hash-mismatch')
        if p.stat().st_size!=entry['bytes']:issue(p,'snapshot-size-mismatch')
    if listed!=set(p for p in snapshot.rglob('*') if p.is_file()):issue(ROOT/'reports/snapshot-manifest.json','manifest-coverage-mismatch')
    inventory=json.loads((ROOT/'inventory/addons.json').read_text())
    valid={a['id'] for a in inventory['addons'] if a['manifest_valid']}
    expected=json.loads((ROOT/'reports/references.json').read_text())
    refs=collections.Counter();missing_playlists=set()
    for p in sorted(listed):
        if not p.is_file():continue
        s=urllib.parse.unquote(p.read_text())
        refs.update(re.findall(r'plugin://([A-Za-z0-9_.-]+)',s))
        for rel in re.findall(r'''special://profile/(playlists/[^<"'?&)]+\.xsp)''',s):
            if not (snapshot/rel).is_file():missing_playlists.add(rel)
    if dict(refs)!=expected['plugin_reference_counts']:issue(ROOT/'reports/references.json','plugin-reference-counts-changed')
    if sorted(set(refs)-valid)!=expected['missing_from_valid_source_manifests']:issue(ROOT/'reports/references.json','undocumented-plugin-reference')
    for rel in sorted(missing_playlists):issue(snapshot/rel,'missing-referenced-playlist')
    known={x['id'] for x in inventory['addons'] if x['location']=='user' and not x['manifest_valid']}
    if known!={'plugin.video.umbrella','script.module.jetextractors'}:issue(ROOT/'inventory/addons.json','invalid-manifest-set-changed')
    for entry in inventory['addons']:
        if 'umbrella' in entry['id'] and entry['ios_status']!='excluded_by_user':issue(ROOT/'inventory/addons.json','umbrella-must-be-excluded-from-ios')
    history_blobs=0
    if git_history:
        objects=subprocess.run(['git','rev-list','--objects','--all'],cwd=ROOT,check=True,capture_output=True,text=True).stdout.splitlines()
        for line in objects:
            oid=line.split(' ',1)[0]
            kind=subprocess.run(['git','cat-file','-t',oid],cwd=ROOT,check=True,capture_output=True,text=True).stdout.strip()
            if kind!='blob':continue
            history_blobs+=1
            raw=subprocess.run(['git','cat-file','blob',oid],cwd=ROOT,check=True,capture_output=True).stdout
            try:s=raw.decode('utf-8')
            except UnicodeError:issues.append({'path':'git-blob:'+oid,'rule':'binary-in-history'});continue
            decoded=s
            for _ in range(4):decoded=urllib.parse.unquote(decoded)
            for name,rx in PATTERNS.items():
                if rx.search(decoded):issues.append({'path':'git-blob:'+oid,'rule':name})
            if any(v in s or v in decoded for v in needles):issues.append({'path':'git-blob:'+oid,'rule':'matches-private-source-value'})
    # r11 portrait: its macOS workflow, build script and Kodi source patch are reviewed text files outside the usual types.
    issues=[i for i in issues if not ((i['path'] in PORTRAIT_FILES or i['path'] in REMUX_FILES) and i['rule'] in {'unexpected-top-level-file','unexpected-file-type'})]
    # The README's pictures: six approved design mockups rendered to PNG (artwork-free, no real posters, no personal data). This is an exact list; any other image is still refused.
    issues=[i for i in issues if not (i['path'] in README_IMAGES | BRAND_LOGOS and i['rule'] in {'unexpected-file-type','private-or-runtime-file','binary-file'})]
    # Vendored Apple UI skills keep their upstream licence files and agent metadata unchanged (docs/design/apple-ui-resources.md).
    issues=[i for i in issues if not (i['rule']=='unexpected-file-type' and i['path'].startswith('.agents/skills/') and (Path(i['path']).name in {'LICENSE','NOTICE'} or i['path'].endswith('/agents/openai.yaml')))]
    # Only these reviewed extension entrypoints are publishable JS/HTML. They
    # still pass every secret, encoding, size and private-file check above.
    issues=[i for i in issues if not (i['rule']=='unexpected-file-type' and i['path'] in BROWSER_READER_FILES)]
    issues=[i for i in issues if not (i['rule']=='unexpected-file-type' and i['path'] in NAMED_TEXTS)]
    film=ROOT/TEST_FILM[0]
    if film.is_file() and hashlib.sha256(film.read_bytes()).hexdigest()==TEST_FILM[1]:
        issues=[i for i in issues if not (i['path']==TEST_FILM[0] and i['rule'] in {'unexpected-file-type','private-or-runtime-file','binary-file'})]
    return {'passed':not issues,'files_scanned':len(allfiles),'git_history_blobs_scanned':history_blobs,'source_value_comparison_performed':source_userdata is not None,'source_sensitive_candidates_checked':len(needles),'scanner':'Python standard-library patterns, exact private-source value comparison, file allowlist and structural/reference checks','limitations':'No scanner can establish absence of every possible secret. No external secret-scanning engine was available. iOS runtime compatibility is not tested.','snapshot_files_checked':len(listed),'missing_referenced_playlists':sorted(missing_playlists),'known_baseline_issues':{'empty_manifests':sorted(known),'missing_plugin_manifests':sorted(set(refs)-valid),'ios_status':'unvalidated baseline; placeholders and desktop-specific behavior remain'},'issues':issues}

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--source-userdata',type=Path,help='Optional local userdata directory; values are read in memory and never printed')
    parser.add_argument('--git-history',action='store_true',help='Also scan every blob reachable from local Git refs')
    parser.add_argument('--report',type=Path,help='Write a sanitized JSON report')
    args=parser.parse_args()
    result=check(args.source_userdata,args.git_history)
    if args.report:args.report.write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))
    raise SystemExit(0 if result['passed'] else 1)

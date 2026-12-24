"""Kodi 21.3's source with the iPhone app's shared changes, for Android.

  patch_source.py KODI_SOURCE IPHONE_PATCH

IPHONE_PATCH is migration/ios-portrait/kodi-21.3-portrait.patch of the base commit (migration/android/foundation.json). There is no second
copy of it: the parts that are Apple's own (iOS app shell, window system, build recipes) are left out, everything in shared files is applied
unchanged. Two of the shared changes are switched on for Apple phones only; they are how the pages look and behave, so Android gets them too.
"""
from pathlib import Path
import subprocess
import sys

APPLE = ('tools/depends/*', 'xbmc/platform/darwin/*', 'xbmc/windowing/ios/*')
ONLY, ALSO = '#if defined(TARGET_DARWIN_EMBEDDED)\n', '#if defined(TARGET_DARWIN_EMBEDDED) || defined(TARGET_ANDROID)\n'
# file, the iPhone change's own first comment line below the condition
SHARED = (
    ('xbmc/guilib/listproviders/DirectoryProvider.cpp', '    // Kodi-iOS (performance 1D.1/1D.2):'),       # rows keep their items when a video starts
    ('xbmc/settings/dialogs/GUIDialogSettingsBase.cpp', '    // Kodi-iOS: sub-settings sit in their group'),  # no "- " before sub-settings
)


def android(text, comment):
    if text.count(ONLY + comment) != 1:
        raise ValueError('The iPhone change moved: ' + comment.strip())
    return text.replace(ONLY + comment, ALSO + comment)


def apply(source, patch):
    source, patch = Path(source), Path(patch).resolve()
    command = ['git', '-C', str(source), 'apply', *('--exclude=' + name for name in APPLE)]
    subprocess.run([*command, '--check', str(patch)], check=True)
    subprocess.run([*command, str(patch)], check=True)
    for name, comment in SHARED:
        path = source / name
        path.write_text(android(path.read_text(encoding='utf-8'), comment), encoding='utf-8')
    changed = subprocess.run(['git', '-C', str(source), 'status', '--porcelain'], check=True, capture_output=True, text=True).stdout
    if any(line[3:].startswith(tuple(name.rstrip('*') for name in APPLE)) for line in changed.splitlines()):
        raise ValueError('An Apple-only file was changed')
    return changed


if __name__ == '__main__':
    print(apply(*sys.argv[1:3]))

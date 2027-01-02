"""Trakt's sign-in dialog drawn as the app's sign-in page (owner-approved mockup, 2026-11-29; signin_dialogs.py draws it).

script.trakt is packed inside the app and changed while the IPA is built (build_customized_ipa.patch_trakt: the add-on folder is read-only on the phone). One line of its
traktapi.py names the window it opens; this points it at the app's IOSSignInTrakt.xml (a skin file, written with the other portrait pages) in the bootstrap add-on's folder. Only the exact pinned version and the
exact lines are changed; any other version is left alone.
"""
import os

VERSION = '3.9.0'
RELATIVE = os.path.join('resources', 'lib', 'traktapi.py')
OLD = '            "script-trakt-DeviceAuthDialog.xml",\n            __addon__.getAddonInfo("path"),\n'
NEW = '            "IOSSignInTrakt.xml",   # Kodi iOS: the app-style sign-in page\n            xbmcaddon.Addon("service.kodi.ios.bootstrap").getAddonInfo("path"),\n'
PROMPT = '            if last_reminder >= 0 and last_reminder < now - (24 * 60 * 60) or force:'
OPTIONAL = '            if force:  # Kodi iOS: optional sign-in is opened from Setup or Accounts'
DISPATCH = '                xbmc.executebuiltin("Dialog.Close(all, true)")'
KEEP_WELCOME = ('                if not xbmcgui.Window(10000).getProperty("KodiIOS.OnboardingOpen"):\n'
                + '    ' + DISPATCH)


def patch_dispatch(data):
    """Explicit Trakt sign-in opens over the checklist instead of dismissing it."""
    text = data.decode('utf-8')
    if KEEP_WELCOME in text:return data
    if text.count(DISPATCH) != 1:raise ValueError('Trakt dispatch differs from the pinned file')
    return text.replace(DISPATCH, KEEP_WELCOME).encode('utf-8')


def _version(folder):
    try:
        text = open(os.path.join(folder, 'addon.xml'), encoding='utf-8').read()
    except OSError:
        return ''
    marker = 'version="'
    start = text.find(marker, text.find('<addon '))
    return text[start + len(marker):text.find('"', start + len(marker))] if start >= 0 else ''


def apply(folder):
    """'patched', 'already', or a short reason the folder was left alone."""
    if not folder or not os.path.isdir(folder):
        return 'no Trakt folder'
    if _version(folder) != VERSION:
        return 'Trakt version %s is not the pinned %s' % (_version(folder) or 'unknown', VERSION)
    path = os.path.join(folder, RELATIVE)
    try:
        text = open(path, encoding='utf-8').read()
    except OSError:
        return 'traktapi.py unreadable'
    if NEW in text and OPTIONAL in text:
        return 'already'
    if text.count(OLD) != 1 and NEW not in text:
        return 'traktapi.py differs from the pinned file'
    if text.count(PROMPT) != 1 and OPTIONAL not in text:
        return 'Trakt automatic prompt differs from the pinned file'
    with open(path, 'w', encoding='utf-8') as handle:
        handle.write(text.replace(OLD, NEW).replace(PROMPT, OPTIONAL))
    return 'patched'


def ensure(folder, log):
    """Called at start and now and then (Trakt may be installed after the app starts)."""
    try:
        result = apply(folder() if callable(folder) else folder)
    except Exception as error:
        result = 'failed (%s)' % type(error).__name__
    if result != 'already':
        log('trakt sign-in page: %s' % result)
    return result

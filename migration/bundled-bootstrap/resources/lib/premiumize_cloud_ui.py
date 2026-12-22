"""The Premiumize cloud page (Version 1.1, board docs/design/premiumize-cloud-mockups.html, opened from the Premiumize cloud row in Accounts): the storage card (account, space used, premium
until) and four rows: Show in Library (a switch), Browse My Files, Where downloads go and Sign out. This is the words and the rules; the layout is IOSPremiumizeCloud.xml (phone:
settings_page.py, Windows: migration/windows/ui/premiumizecloudpage.py) and premiumize_cloud_page.py is the window. Plain Python: Kodi and every sheet are injected."""
import download_route
import premiumize_account
import premiumize_library

ROWS = 4
LIBRARY, BROWSE, ROUTE, SIGN_OUT = 1, 2, 3, 4
BROWSE_PATH = 'ActivateWindow(Videos,plugin://plugin.video.kodi.ios.watch/?action=pm_browse,return)'
BROWSE_URL = 'plugin://plugin.video.kodi.ios.watch/?action=pm_browse'


def browse_command(windows=None):
    """What Browse My Files runs: the app's own folder page on Windows (Kodi's stock Videos window is not drawn by the PC skin), the stock window on the phone as before."""
    import os
    import files_browser_rules
    if windows is None:
        windows = os.name == 'nt'
    return files_browser_rules.command('Premiumize cloud', BROWSE_URL) if windows else BROWSE_PATH
SIGN_OUT_LINE = 'This signs Premiumize out everywhere: streaming, downloads and your cloud in the Library. Nothing in your Premiumize account is deleted.'


def props(profile, drive_signed=False):
    """Window properties: card.name / card.line / card.until, and for row n (1-4) row.n.name / sub / value / kind (switch | chevron | danger) / on ('on' | 'off', a switch) / tint / icon."""
    shown = premiumize_library.shown(profile)
    place = download_route.current(profile, drive_signed, True)
    out = {'card.name': 'Premiumize cloud', 'card.line': premiumize_account.line(profile), 'card.until': premiumize_account.until_text(profile)}
    rows = [
        ('Show in Library', 'Your cloud videos appear in Movies and TV shows.' if shown else 'Your cloud videos are hidden from Movies and TV shows.', '', 'switch', 'on' if shown else 'off', 'FF30D158', 'film.png'),
        ('Browse My Files', 'Every folder and video in your Premiumize cloud.', '', 'chevron', '', 'FF0A84FF', 'folder.png'),
        ('Where downloads go', 'New downloads are sent to one place.', download_route.LABEL.get(place, ''), 'chevron', '', 'FF30B0C7', 'circle-down.png'),
        ('Sign out', 'Signs Premiumize out everywhere. Your files stay in your account.', '', 'danger', '', 'FF4A2523', 'xmark.png'),
    ]
    for n, (name, sub, value, kind, on, tint, icon) in enumerate(rows, 1):
        out.update({'row.%d.name' % n: name, 'row.%d.sub' % n: sub, 'row.%d.value' % n: value, 'row.%d.kind' % n: kind, 'row.%d.on' % n: on, 'row.%d.tint' % n: tint, 'row.%d.icon' % n: icon})
    return out


def sign_out_spec():
    return {'heading': 'Sign out of Premiumize?', 'sub': SIGN_OUT_LINE, 'rows': [{'label': 'Sign out', 'detail': '', 'danger': True}], 'button': 'Cancel', 'capsule': True}


def flip_library(profile, state_dir=None):
    """The Show in Library switch was pressed. Returns True when the cloud is shown after. Turning it on makes the list again at once; turning it off hides it at once."""
    on = not premiumize_library.shown(profile)
    premiumize_library.set_shown(profile, on)
    premiumize_library.invalidate(state_dir or profile)
    return on

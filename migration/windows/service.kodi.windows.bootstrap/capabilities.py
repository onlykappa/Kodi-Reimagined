"""What the Windows edition supports, says plainly, and does instead (DEC-WIN-003).

One table, published to the profile so pages and diagnostics can read it. No account or media data.
Status: supported | limited | experimental | unsupported. Compatible with Kodi's embedded Python 3.8.
"""
TABLE = {
    'sign_in_browser': ('supported', 'Account sign-in opens http/https links in the default browser (os.startfile).',
                        'Nothing to replace.'),
    'foreground_state': ('supported', 'Kodi is always the running desktop application; the iOS background CPU limit does not exist.',
                         'Windows app_state adapter reports on screen; only the playback slowdown rest remains.'),
    'free_space': ('supported', 'Free disk space comes from the operating system for the drive that holds the data.', ''),
    'network_transport': ('supported', 'Uploads and media reads use Python networking; the iOS system-networking accelerator is absent.',
                          'Throughput on a real PC is not measured yet.'),
    'preparation_remux': ('supported', 'Downloads that open slowly (an MKV, or the iPhone converter\'s fragmented MP4) are rewritten as a plain MP4 with the index first, using the ffmpeg '
                          'packed with the Windows edition (windows_convert.py). The picture is copied, never re-encoded.',
                          'Only video the PC can already play is touched; DTS / TrueHD audio becomes AAC, picture subtitles are left out.'),
    'preparation_conversion': ('unsupported', 'iOS converts downloads (re-encode, AI upscale) with a native converter inside the app. '
                               'The Windows edition only remuxes (see preparation_remux): no re-encode, no AI upscale.',
                               'Downloads are kept as downloaded unless a remux makes them open faster.'),
    'airplay': ('experimental', 'Play on TV sends to AirPlay TVs and Rokus from the PC through the packed helper. '
                'Streams have worked on the TV; videos downloaded to this PC and more than one stream in a row are not tested yet (owner, 2026-12-19).',
                'If a send fails, play on the PC, or mirror the whole screen with Win+K (Miracast, not tested).'),
    'notifications_when_closed': ('unsupported', 'iOS schedules lock-screen notifications that fire with the app closed. '
                                  'Windows has no equivalent without a separate background component.',
                                  'In-app notices and toasts while Kodi is open.'),
    'paths': ('limited', 'Paths with spaces, non-ASCII names, backslashes, UNC shares and case-insensitive names work in the adapters that are tested. '
              'Very long paths (over 260 characters) are not supported until Windows long-path mode is verified.',
              'Keep the portable folder near the drive root.'),
}
STATUSES = ('supported', 'limited', 'experimental', 'unsupported')


def table():
    return {name: {'status': s, 'reason': r, 'instead': i} for name, (s, r, i) in sorted(TABLE.items())}


def unsupported():
    return sorted(name for name, (s, _, _) in TABLE.items() if s == 'unsupported')

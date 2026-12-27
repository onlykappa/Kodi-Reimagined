"""AI Upscale stays off on Windows (Version 1.2, board 40 Design/Boards/v1.2/settings-12-reimagined-mockups.html, approved by the owner 2026-12-23).

The AI Upscale row is gone from Reimagined settings on the PC (reimagined_settings.ITEMS lists it for the phone only), so nobody could turn upscaling off again
there. The Windows edition has no converter either (capabilities.py: preparation_conversion is unsupported). At every start apply() therefore puts every upscale
value in the shared picture settings (picture-settings.json, written by the shared picture.save) back to Off: the default picture, every show and video, and
"Upscale new downloads". Saturation and the rest are left alone, and the feature code itself is untouched (the phone keeps it all).
"""
OFF = 'Off'


def plan(data):
    """Put every upscale value in the picture settings to off, in place. True when something changed."""
    changed = False
    for entry in [data.get('default') or {}] + list((data.get('shows') or {}).values()) + list((data.get('videos') or {}).values()):
        if isinstance(entry, dict) and entry.get('upscale', OFF) != OFF:
            entry['upscale'] = OFF
            changed = True
    downloads = data.get('downloads')
    if isinstance(downloads, dict) and downloads.get('prepare'):
        downloads['prepare'] = False
        changed = True
    return changed


def apply(profile, log=lambda text: None, shared_lib=''):
    """profile: Kodi's profile folder (picture.path adds addon_data/service.kodi.ios.bootstrap); shared_lib: the shared add-on's resources/lib."""
    import sys
    if shared_lib and shared_lib not in sys.path:
        sys.path.insert(0, shared_lib)
    import picture
    data = picture.load(profile)
    if not plan(data):
        return False
    picture.save(profile, data)
    log('[kodi-windows] AI Upscale is not on Windows: upscaling turned off')
    return True

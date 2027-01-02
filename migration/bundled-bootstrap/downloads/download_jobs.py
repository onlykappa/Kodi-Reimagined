"""The one list of downloads that live in the add-on's own job files (no network): saving to This PC (pc_downloads.py) and Premiumize cloud transfers
(premiumize_transfers.py), in the shape notices.downloads() gives torrents. The bell, the Notification centre, Library status (through notices.downloads) and Transfers
(through work_state.current) all read this one function, so they cannot drift apart (owner, 2026-12-22)."""
import os
from reimagined_words import t


def local_rows(profile):
    """`profile` is Kodi's profile folder or the add-on's own data folder."""
    try:
        import own_download
        folder = own_download.state_dir(profile)
    except Exception:
        folder = str(profile)
    out = []
    try:
        import premiumize_transfers
        out.extend(dict(r, step=r.get('trying') or t('Sending to Premiumize cloud')) for r in premiumize_transfers.active_rows(folder))
    except Exception:
        pass
    try:
        import device_words
        import pc_downloads
        out.extend(dict(r, step=r.get('trying') or t(device_words.here('Saving to This PC'))) for r in pc_downloads.active_rows(folder))
    except Exception:
        pass
    return out

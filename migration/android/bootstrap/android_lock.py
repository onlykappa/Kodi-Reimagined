"""Android: where the app's lock files go.

The profile is on Android's shared storage. On Android 14 that storage answers flock with errno 38, "Function not implemented" (rig run
51515274318; 11 and 16 lock fine), so Play on TV, Drive saves, watched episodes and the sports collection failed. The app's internal storage always
locks. A lock file holds nothing, so only its place changes. Added by scripts/android_payload.py; not in the iPhone app."""
import hashlib
import os

UNPACKED = '/cache/apk/assets/'         # Kodi runs the bundled add-ons from here, inside the app's internal storage


def place(path, here=__file__):
    """The internal lock file that stands for `path`: the same path gives the same file in every script. Elsewhere than on a phone: `path`."""
    inside, found, _ = os.path.abspath(here).partition(UNPACKED)
    if not found:
        return path
    folder = os.path.join(inside, 'cache', 'locks')
    os.makedirs(folder, exist_ok=True)
    return os.path.join(folder, hashlib.sha256(os.path.abspath(str(path)).encode()).hexdigest()[:32] + '.lock')

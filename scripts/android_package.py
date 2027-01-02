#!/usr/bin/env python3
"""The Android test app for a phone (docs/ANDROID-ROADMAP.md A3): the rig's own packing without its probe, signed with the owner's test key.

  android_package.py --assets DIR --library libkodi.so --output FILE.apk

DIR comes from android_payload.py. The key store and its password come from the environment (ANDROID_KEYSTORE, a file, and
ANDROID_KEYSTORE_PASSWORD) and are never in Git. Same key, same app id: a new build installs over the last one and keeps its settings.
Run by the owner's private build repository, only when the owner asks. This script publishes nothing."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys

import android_no_p2p
import android_rig as rig

ABI = 'arm64-v8a'


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for name in ('--assets', '--library', '--output'):
        parser.add_argument(name, required=True, type=Path)
    args = parser.parse_args()
    key, password = os.environ.get('ANDROID_KEYSTORE', ''), os.environ.get('ANDROID_KEYSTORE_PASSWORD', '')
    if not (key and password and Path(key).is_file()):
        raise SystemExit('No signing key: set ANDROID_KEYSTORE (a file) and ANDROID_KEYSTORE_PASSWORD')
    if hashlib.sha256(args.library.read_bytes()).hexdigest() != rig.SPEC['kodi']['library']['sha256'][ABI]:
        raise SystemExit('This is not the Kodi library pinned in foundation.json')
    app = rig.portrait(ABI, args.assets, args.library, (Path(key), password))
    subprocess.run(['apksigner', 'verify', '--print-certs', app], check=True)
    print('%d files of the app read: no P2P in it' % android_no_p2p.check(app))        # raises before the app reaches --output
    shutil.move(app, args.output)
    print('%s: %d MB, sha256 %s' % (args.output, args.output.stat().st_size / 1e6, hashlib.sha256(args.output.read_bytes()).hexdigest()))


if __name__ == '__main__':
    sys.exit(main())

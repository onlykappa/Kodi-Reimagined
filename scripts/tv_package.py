#!/usr/bin/env python3
"""The Android TV test app for a real TV: what the emulator tests (tv_rig.py), without its probe, signed with the owner's test key.

  tv_package.py ABI --app DIR --output FILE.apk        ABI: arm64-v8a or armeabi-v7a (many TV sticks run 32-bit apps only)

DIR is the app folder tv_payload.py made. The key store and its password come from the environment (ANDROID_KEYSTORE, a file, and ANDROID_KEYSTORE_PASSWORD) and are
never in Git. Run by the owner's private builds repository, only when the owner asks. This script publishes nothing."""
import argparse
import hashlib
import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

import android_rig as rig
import tv_rig


def check(path, abi):
    """What is wrong with the finished app, as a list of sentences."""
    with zipfile.ZipFile(path) as app:
        names = app.namelist()
    wrong = []
    if len(names) != len(set(names)):
        wrong.append('a file is in it twice')
    if any(rig.PROBE in name for name in names):
        wrong.append('the test probe is in it')
    if {name.split('/')[1] for name in names if name.startswith('lib/')} != {abi}:
        wrong.append('it has the libraries of another processor')
    for needed in ('AndroidManifest.xml', 'lib/%s/libkodi.so' % abi, 'assets/windows-manifest.json', 'assets/addons/skin.arctic.fuse.3/1080i/Home.xml'):
        if needed not in names:
            wrong.append(needed + ' is missing')
    return wrong


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('abi', choices=('arm64-v8a', 'armeabi-v7a'))
    parser.add_argument('--app', required=True, type=Path)
    parser.add_argument('--output', required=True, type=Path)
    args = parser.parse_args()
    key, password = os.environ.get('ANDROID_KEYSTORE', ''), os.environ.get('ANDROID_KEYSTORE_PASSWORD', '')
    if not (key and password and Path(key).is_file()):
        raise SystemExit('No signing key: set ANDROID_KEYSTORE (a file) and ANDROID_KEYSTORE_PASSWORD')
    shutil.move(tv_rig.apk(args.abi, args.app, (Path(key), password)), args.output)
    wrong = check(args.output, args.abi)
    if wrong:
        raise SystemExit('Not a good app: ' + '; '.join(wrong))
    subprocess.run(['apksigner', 'verify', '--print-certs', args.output], check=True)
    print('%s: %d MB, sha256 %s' % (args.output.name, args.output.stat().st_size / 1e6, hashlib.sha256(args.output.read_bytes()).hexdigest()))


if __name__ == '__main__':
    sys.exit(main())

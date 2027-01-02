"""Download the AirPlay sender libraries for the Windows package: a normal embeddable Python 3.11 and pyatv with its Windows cp311 wheels, unpacked into the Windows bootstrap add-on's
lib_airplay folder (python311 and py311).

Why not Kodi's own Python: its DLL is python3.8.dll, and the compiled parts of the wheels (zeroconf, cryptography, cffi, aiohttp, _miniaudio ...) are linked to python38.dll, so they cannot
load in it (PC #125). airplay_client.py starts `lib_airplay/python311/python.exe airplay_helper.py` instead and talks to it over pipes. Run by the package workflow; needs only the
network: every file has one fixed version and checksum in migration/windows/build-sources.json, and a kept copy when its own address fails (windows_sources.py). Nothing is written into Git: the folder is ignored. Usage: python scripts/windows_airplay_libs.py [--target DIR]
"""
import argparse
import io
import shutil
import zipfile
from pathlib import Path

import windows_sources

ROOT = Path(__file__).resolve().parents[1]
TARGET = ROOT / 'migration/windows/service.kodi.windows.bootstrap/lib_airplay'
# The embeddable Python ignores PYTHONPATH and reads python311._pth: the standard library zip, its own folder and the pyatv wheels' folder (relative to that file).
# srptools 2.0 changed SRPClientSession (PC #130: pairing failed with "takes 2 positional arguments but 3 were given"); pyatv 0.18 calls the 1.x form, so the list pins 1.0.1.
PTH = 'python311.zip\n.\n../py311\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--target', type=Path, default=TARGET)
    args = parser.parse_args()
    if args.target.exists():
        shutil.rmtree(args.target)
    args.target.mkdir(parents=True)
    sources = windows_sources.lock()
    with zipfile.ZipFile(io.BytesIO(windows_sources.take(sources['python']))) as archive:
        archive.extractall(args.target / 'python311')
    (args.target / 'python311' / 'python311._pth').write_text(PTH, encoding='utf-8')
    for wheel in sources['airplay']:
        with zipfile.ZipFile(io.BytesIO(windows_sources.take(wheel))) as archive:
            archive.extractall(args.target / 'py311')
    size = sum(f.stat().st_size for f in args.target.rglob('*') if f.is_file())
    print('lib_airplay: Python %s + %d wheels, %.1f MB, in %s' % (sources['python']['version'], len(sources['airplay']), size / 1e6, args.target))


if __name__ == '__main__':
    main()

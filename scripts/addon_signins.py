"""Puts the account sign-in lines into the built-in add-ons (addon_signin.py says what they do). The build runs run().

The lines go in before the fix lists are written (windows_fixpacks.py), so a newer version that updates itself gets them too. A missing file or function stops the build."""
import importlib.util
import re
import sys
from pathlib import Path

BOOT = Path(__file__).resolve().parents[1] / 'migration/windows/service.kodi.windows.bootstrap'
BEGIN = b'# >>> Kodi Reimagined: account sign-in'
END = b'# <<< Kodi Reimagined: account sign-in'


def module(name):
    if str(BOOT) not in sys.path:
        sys.path.append(str(BOOT))
    spec = importlib.util.spec_from_file_location(name, str(BOOT / (name + '.py')))
    found = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(found)
    return found


def block(ident):
    return [BEGIN,
            b'def _kodi_reimagined_signin():',
            b'    try:',
            b'        import os, runpy, xbmcaddon, xbmcvfs',
            b"        root = xbmcvfs.translatePath(xbmcaddon.Addon('service.kodi.windows.bootstrap').getAddonInfo('path'))",
            b"        runpy.run_path(os.path.join(root, 'addon_signin.py'))['install']('" + ident.encode('ascii') + b"')",
            b'    except Exception:',
            b'        pass',
            b'_kodi_reimagined_signin()',
            END]


def defines(folder, spec, name, functions):
    """Stops unless the add-on's file `name` (a module, as its program imports it) has every one of these functions."""
    where = folder / Path(spec['program']).parent / (name.replace('.', '/') + '.py')
    text = where.read_text(encoding='utf-8', errors='replace') if where.is_file() else ''
    gone = [f for f in functions if not re.search(r'^[ \t]*def %s\(' % f, text, re.M)]
    if gone:
        raise ValueError('%s: %s no longer has %s' % (folder.name, name, ', '.join(gone)))


def put(folder, ident, spec, with_block):
    defines(folder, spec, spec['module'], spec['readers'])
    if 'elsewhere' in spec:
        defines(folder, spec, *spec['elsewhere'])
    program = folder / spec['program']
    data = with_block(program.read_bytes(), ident, block(ident), BEGIN, END) if program.is_file() else None
    if data is None:
        raise ValueError('%s: the sign-in lines do not fit %s' % (ident, spec['program']))
    program.write_bytes(data)


def run(addons, payload=None):
    """-> the folders changed. `payload`: the writable copies some add-ons also travel as."""
    signin, vpn = module('addon_signin'), module('vpn_remind')
    done = []
    for ident, spec in signin.ADDONS.items():
        copy = [Path(payload) / ident] if payload and (Path(payload) / ident).is_dir() else []
        for folder in [Path(addons) / ident] + copy:
            if ident in ('plugin.video.prism', 'plugin.video.pov', 'plugin.video.otaku') and not folder.exists():
                continue      # the native provider pack replaces these Windows add-ons
            put(folder, ident, spec, vpn.with_block)
            done.append(folder)
    return done

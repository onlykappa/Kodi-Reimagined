"""The small copy of service.kodi.windows.bootstrap a phone package needs for a tablet's sideways pages (scripts/tablet_pages.py): the words of those pages and the scripts
their commands start. No service, nothing of Windows, no P2P. migration/tablet/commands.py is its one way in.

    python scripts/tablet_addon.py --addons <package>/addons

The scripts are found by what the commands ask for and what those scripts ask for in turn. A script that is to stay out needs a stand-in (migration/tablet/stand_ins); when
one is asked for that has none, the build stops here and not on somebody's tablet."""
import argparse
import ast
import importlib.util
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parents[1]
NAME = 'service.kodi.windows.bootstrap'
WINDOWS = ROOT / 'migration/windows' / NAME
OWN = ROOT / 'migration/tablet'
STAND_INS = OWN / 'stand_ins'
STAY_OUT = frozenset((
    'playontv_ui airplay_client airplay_convert airplay_fetch airplay_helper airplay_hls airplay_prewarm airplay_relay airplay_spike airplay_stream airplay_subs airplay_tvos26 '
    'elementum_stale engine_job peer_folder updater safe_update safe_update_win setup_again windows_updates exit_page quit_guard quitter last_input input_feel pointer_nudge '
    'touch_scroll gpu_probe saturation report_win service runtime startup_loader precompile upscale_win windows_alerts vpn_gate vpn_remind').split())
SAYS = (('this PC', 'this tablet'), ('This PC', 'This tablet'), ('THIS PC', 'THIS TABLET'), ('this computer', 'this tablet'), (' Windows may ask to let Kodi use the network. Choose Allow.', ''))      # Kodi shows the English list as it is
ADDON = ('<?xml version="1.0" encoding="UTF-8"?>\n<addon id="%s" name="Kodi Reimagined pages for tablets" version="1.0.0" provider-name="Kodi Reimagined">\n'
         '<requires><import addon="xbmc.python" version="3.0.0"/></requires>\n<extension point="xbmc.python.script" library="commands.py"/>\n'
         '<extension point="xbmc.addon.metadata"><summary lang="en_GB">The pages of a tablet held sideways</summary><platform>all</platform></extension>\n</addon>\n') % NAME


def commands():
    spec = importlib.util.spec_from_file_location('tablet_commands', OWN / 'commands.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def asked(path):
    """The names this script imports, anywhere in it."""
    for node in ast.walk(ast.parse(path.read_text(encoding='utf-8'))):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            yield node.module
        elif isinstance(node, ast.Call) and node.args and isinstance(node.args[0], ast.Constant) and getattr(node.func, 'attr', getattr(node.func, 'id', '')) in ('__import__', 'import_module'):
            yield node.args[0].value


def scripts():
    """{file name: source path} of everything the commands need."""
    table = commands()
    todo = [row[0] for row in (*table.RUNS.values(), *table.WITH_KODI.values())]
    found, missing = {}, []
    while todo:
        name = todo.pop()
        if name + '.py' in found:
            continue
        path = STAND_INS / (name + '.py') if (STAND_INS / (name + '.py')).is_file() else WINDOWS / (name + '.py')
        if not path.is_file():
            continue                    # Python's, Kodi's or the shared add-on's
        if name in STAY_OUT and path.parent != STAND_INS:
            missing.append(name)
            continue
        found[name + '.py'] = path
        todo += asked(path)
    if missing:
        raise ValueError('The tablet pages ask for scripts that stay out and have no stand-in: %s' % sorted(missing))
    return found


def own_words(shared):
    """shared.py with its t() saying "this tablet": every sentence the scripts put together goes through it. It is looked up as before, so the translations stay."""
    old = "    return found.t(english, ctx) if found else english\n"
    if shared.count(old) != 1:
        raise ValueError('shared.t has a new form')
    return shared.replace(old, "    said = found.t(english, ctx) if found else english\n    for pc, tablet in %r:\n        said = said.replace(pc, tablet)\n    return said\n" % (SAYS,))


def make(addons):
    """Writes the add-on into the package's `addons`. Returns its files."""
    target = Path(addons) / NAME
    if target.exists():
        raise ValueError('%s is there already: give the add-ons of a fresh phone package' % target)
    files = scripts()                   # before anything is written
    target.mkdir(parents=True)
    (target / 'addon.xml').write_text(ADDON, encoding='utf-8', newline='\n')
    shutil.copyfile(OWN / 'commands.py', target / 'commands.py')
    for name, path in files.items():
        shutil.copyfile(path, target / name)
    shared = target / 'shared.py'
    shared.write_text(own_words(shared.read_text(encoding='utf-8')), encoding='utf-8', newline='\n')
    shutil.copytree(WINDOWS / 'resources/language', target / 'resources/language', ignore=shutil.ignore_patterns('__pycache__'))
    english = target / 'resources/language/resource.language.en_gb/strings.po'
    text = english.read_text(encoding='utf-8')
    for old, new in SAYS:
        text = text.replace(old, new)
    english.write_text(text, encoding='utf-8', newline='\n')
    return sorted(path.relative_to(target).as_posix() for path in target.rglob('*') if path.is_file())


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--addons', type=Path, required=True)
    made = make(parser.parse_args().addons)
    print('%s: %d files: %s' % (NAME, len(made), ', '.join(made)))

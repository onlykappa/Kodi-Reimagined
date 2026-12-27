#!/usr/bin/env python3
"""Delete old IPA builds (releases and tags named build-N), keeping the newest few.

Component releases (kodi-airplay-*, kodi-ios-portrait-*, kodi-glassbar-*, elementum-engine-*) are only touched with
--components: every tag a source lock (migration/**/source-lock.json) or workflow names is kept, plus the newest
--keep-components of each kind (default 0). The *-sources-* releases are never touched. A build-N release that a file in this
repository pins by download URL is kept too.

Default is a dry run that only lists what would be deleted. Add --delete to do it (asks to type yes first).
Needs the GitHub CLI (gh) signed in with permission to delete releases, run from a clone of the repository.

  python3 -B scripts/prune_releases.py              # preview, keeps the newest 3
  python3 -B scripts/prune_releases.py --keep 5     # preview, keeps the newest 5
  python3 -B scripts/prune_releases.py --delete     # really delete
"""
import argparse, json, re, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILD = re.compile(r'build-(\d+)')
FAMILIES = {
    'airplay': re.compile(r'kodi-airplay-r(\d+)'),
    'portrait': re.compile(r'kodi-ios-portrait-r(\d+)'),
    'glassbar': re.compile(r'kodi-glassbar-r(\d+)'),
    'engine': re.compile(r'elementum-engine-[0-9a-f]+-r(\d+)'),
}


def run(*cmd, check=True):
    return subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, check=check).stdout


def repo():
    import os
    if os.environ.get('GITHUB_REPOSITORY'):
        return os.environ['GITHUB_REPOSITORY']
    url = run('git', 'remote', 'get-url', 'origin').strip()
    return re.search(r'github\.com[:/]+([^/]+/[^/]+?)(?:\.git)?/*$', url).group(1)


def builds(name):
    out = run('gh', 'api', 'repos/%s/releases?per_page=100' % name, '--paginate', '--jq', '.[] | [.tag_name, .draft] | @tsv')
    found = {}
    for line in out.splitlines():
        tag, draft = line.split('\t')
        m = BUILD.fullmatch(tag)
        if m:
            found[int(m.group(1))] = (tag, draft == 'true')
    return found


def pinned():
    out = run('git', 'grep', '-h', '-o', '-E', r'releases/download/build-[0-9]+', '--', 'migration', 'scripts', '.github', check=False)
    return {int(BUILD.search(x).group(1)) for x in out.split()}


def all_tags(name):
    out = run('gh', 'api', 'repos/%s/releases?per_page=100' % name, '--paginate', '--jq', '.[].tag_name')
    return out.split()


def components(tags, keep_n):
    """-> (to delete, to keep) among component release tags."""
    text = run('git', 'grep', '-h', '-o', '-E', r'kodi-airplay-r[0-9]+|kodi-ios-portrait-r[0-9]+|kodi-glassbar-r[0-9]+|elementum-engine-[0-9a-f]+-r[0-9]+',
               '--', ':(glob)migration/**/source-lock.json', '.github', check=False)
    named = set(text.split())
    doomed, kept = [], []
    for fam, rx in FAMILIES.items():
        mine = sorted((t for t in tags if rx.fullmatch(t)), key=lambda t: int(rx.fullmatch(t).group(1)), reverse=True)
        for i, t in enumerate(mine):
            (kept if i < keep_n or t in named else doomed).append(t)
    return doomed, kept


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--keep', type=int, default=3, help='newest builds to keep (default 3)')
    ap.add_argument('--components', action='store_true', help='also prune old component releases (airplay, portrait, glassbar, engine)')
    ap.add_argument('--keep-components', type=int, default=0, help='newest of each component kind to keep besides the ones the source locks name (default 0)')
    ap.add_argument('--yes', action='store_true', help='with --delete: do not ask for confirmation (used by the workflow)')
    ap.add_argument('--delete', action='store_true', help='really delete (default is a preview)')
    args = ap.parse_args()
    name = repo()
    found = builds(name)
    newest = sorted(found, reverse=True)[:args.keep]
    pins = pinned()
    keep = set(newest) | (pins & set(found))
    doomed = sorted(set(found) - keep)
    print('repository: %s' % name)
    print('builds found: %d' % len(found))
    print('keeping newest %d: %s' % (args.keep, ', '.join('build-%d' % n for n in sorted(newest, reverse=True))))
    if pins & set(found):
        print('keeping because the repo pins them: %s' % ', '.join('build-%d' % n for n in sorted(pins & set(found))))
    doomed_tags = [found[n][0] for n in doomed]
    print('builds to delete: %d' % len(doomed))
    if args.components:
        c_doomed, c_kept = components(all_tags(name), args.keep_components)
        print('component releases kept: %d (%s)' % (len(c_kept), ', '.join(sorted(c_kept))))
        print('component releases to delete: %d' % len(c_doomed))
        doomed_tags += c_doomed
    if not doomed_tags:
        return 0
    if not args.delete:
        print('preview only. Run again with --delete to remove them.')
        return 0
    if not args.yes and input('Type yes to delete %d releases and their tags: ' % len(doomed_tags)).strip().lower() != 'yes':
        print('cancelled'); return 1
    for tag in doomed_tags:
        r = subprocess.run(['gh', 'release', 'delete', tag, '--repo', name, '--cleanup-tag', '--yes'], text=True, capture_output=True)
        print('deleted %s' % tag if r.returncode == 0 else 'FAILED %s: %s' % (tag, r.stderr.strip()))
    return 0


if __name__ == '__main__':
    sys.exit(main())

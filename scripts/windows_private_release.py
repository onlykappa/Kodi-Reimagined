"""Publish the real Windows installer, in the private builds repo only. It is the one place with Google's values; from there the same file goes out to the public page, by hand and with Sir's yes.

Started by hand: windows-package.yml with private_release. `check` runs first and is red within a minute when something is missing; the release stays a draft until the installer and
the build's own evidence are both uploaded. Release assets do not depend on the quota for Actions artifacts.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import windows_package as pack          # noqa: E402
import windows_package_probe as probe   # noqa: E402

REPOSITORY = 'onlykappa/kodi-reimagined-builds'
INSTALLER = 'Kodi-Reimagined-Setup-x64-TEST.exe'
ASSET = 'Kodi-Reimagined-Setup-x64.exe'      # the name the app's updater asks for


def gh(args):
    return subprocess.run(['gh'] + args, check=True, capture_output=True, text=True).stdout.strip()


def private_only(repo, github):
    if repo != REPOSITORY:
        raise ValueError('Requires the private builds repository')
    if json.loads(github(['api', 'repos/' + repo])).get('private') is not True:
        raise ValueError('Refusing to publish outside a private repository')


def free_tag(repo, number, github):
    tag = 'windows-' + str(number)
    existing = json.loads(github(['api', 'repos/' + repo + '/git/matching-refs/tags/' + tag]))
    if any(item.get('ref') == 'refs/tags/' + tag for item in existing):
        raise ValueError('Release tag already exists; refusing to reuse or move it')
    return tag


def check(env, github=gh):
    """Before the half hour of building: the right repository, the word release, a number nobody has yet, Google's values."""
    private_only(env.get('GITHUB_REPOSITORY'), github)
    if not pack.is_release(env):
        raise ValueError('The workflow does not call this package a release (PACKAGE_KIND: %s)' % pack.RELEASE)
    number = pack.build_number(env)
    free_tag(REPOSITORY, number, github)
    probe.google_wanted(env)
    return 'Version %s, build %d: nothing is missing to begin' % (pack.APP_VERSION, number)


NEEDS = {'passed': True, 'kind': pack.RELEASE, 'google_drive': 'in the package', 'google_client_configured': True, 'licences': 'in the package', 'skin_files': 'ready-made'}


def publish(evidence, setup, staging, repo, sha, run_id, github=gh):
    if not re.fullmatch(r'[0-9a-f]{40}', sha) or not str(run_id).isdigit():
        raise ValueError('Requires an exact commit and the run number')
    private_only(repo, github)
    result = json.loads(Path(evidence).read_text(encoding='utf-8'))
    wrong = sorted(name for name, value in NEEDS.items() if result.get(name) != value)
    if wrong:
        raise ValueError('The build does not say what a release needs: ' + ', '.join(wrong))
    setup = Path(setup)
    if result.get('setup') != INSTALLER or setup.name != INSTALLER:
        raise ValueError('Requires a passed Windows package probe and its installer')
    digest = hashlib.sha256(setup.read_bytes()).hexdigest()
    if setup.stat().st_size != result.get('setup_bytes') or digest != result.get('setup_sha256'):
        raise ValueError('Installer differs from the package probe evidence')
    version, number = result['version'], result['build']
    tag = free_tag(repo, number, github)
    staging = Path(staging)
    staging.mkdir(parents=True, exist_ok=False)
    asset = staging / ASSET
    shutil.copyfile(setup, asset)
    proof = staging / 'windows-package-result.json'
    shutil.copyfile(evidence, proof)
    notes = staging / 'notes.md'
    notes.write_text(
        'Kodi Reimagined for Windows, Version %s, build %s, commit %s.\n\n'
        'The release package, kept privately until Sir says yes. Google Drive sign-in, the ready-made skin files and the licence texts are in it. '
        'The public release is this very file under the same tag and name.\n\n'
        'Run: https://github.com/%s/actions/runs/%s\n\nInstaller sha256: %s\n' % (version, number, sha, repo, run_id, digest), encoding='utf-8')
    github(['release', 'create', tag, str(asset), str(proof), '--repo', repo,
            '--draft', '--prerelease', '--target', sha,
            '--title', 'Kodi Reimagined for Windows: Version %s (private, build %s)' % (version, number),
            '--notes-file', str(notes)])
    uploaded = json.loads(github(['release', 'view', tag, '--repo', repo, '--json', 'assets,isDraft,isPrerelease,targetCommitish']))
    sizes = {item['name']: item['size'] for item in uploaded['assets']}
    if (uploaded.get('isDraft') is not True or uploaded.get('isPrerelease') is not True or
            uploaded.get('targetCommitish') != sha or
            sizes.get(asset.name) != asset.stat().st_size or sizes.get(proof.name) != proof.stat().st_size):
        raise ValueError('Draft release verification failed; leaving it unpublished')
    github(['release', 'edit', tag, '--repo', repo, '--draft=false'])
    return 'https://github.com/%s/releases/tag/%s' % (repo, tag)


def main():
    if os.environ.get('GITHUB_EVENT_NAME') != 'workflow_dispatch':
        raise ValueError('Private releases require a manual workflow dispatch')
    if sys.argv[1:] == ['check']:
        return print(check(os.environ))
    sha = os.environ['GITHUB_SHA']
    if subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip() != sha:
        raise ValueError('Checkout differs from the requested workflow commit')
    temp = Path(os.environ['RUNNER_TEMP'])
    print(publish(Path('windows-package-evidence/result.json'),
                  temp / 'windows-installer-out' / INSTALLER,
                  temp / ('private-windows-release-' + os.environ.get('GITHUB_RUN_ATTEMPT', '1')),
                  os.environ['GITHUB_REPOSITORY'], sha,
                  os.environ['GITHUB_RUN_ID']))


if __name__ == '__main__':
    main()

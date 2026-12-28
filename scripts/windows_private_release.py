"""Publish the owner's Windows test installer only in the private builds repo.

Release assets do not depend on Actions artifact quota. A release stays draft
until both the verified installer and the probe evidence have been uploaded.
"""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess

REPOSITORY = 'onlykappa/kodi-reimagined-builds'
INSTALLER = 'Kodi-Reimagined-Setup-x64-TEST.exe'


def gh(args):
    return subprocess.run(['gh'] + args, check=True, capture_output=True, text=True).stdout.strip()


def publish(evidence, setup, staging, repo, sha, number, run_id, github=gh):
    if repo != REPOSITORY or not re.fullmatch(r'[0-9a-f]{40}', sha):
        raise ValueError('Requires the private builds repository and an exact commit')
    if not str(number).isdigit() or not str(run_id).isdigit():
        raise ValueError('Requires workflow build and run numbers')
    metadata = json.loads(github(['api', 'repos/' + repo]))
    if metadata.get('private') is not True:
        raise ValueError('Refusing to publish outside a private repository')
    result = json.loads(Path(evidence).read_text(encoding='utf-8'))
    setup = Path(setup)
    if result.get('passed') is not True or result.get('setup') != INSTALLER or setup.name != INSTALLER:
        raise ValueError('Requires a passed Windows package probe and its installer')
    digest = hashlib.sha256(setup.read_bytes()).hexdigest()
    if setup.stat().st_size != result.get('setup_bytes') or digest != result.get('setup_sha256'):
        raise ValueError('Installer differs from the package probe evidence')
    tag = 'windows-' + str(number)
    existing = json.loads(github(['api', 'repos/' + repo + '/git/matching-refs/tags/' + tag]))
    if any(item.get('ref') == 'refs/tags/' + tag for item in existing):
        raise ValueError('Release tag already exists; refusing to reuse or move it')
    staging = Path(staging)
    staging.mkdir(parents=True, exist_ok=False)
    asset = staging / 'Kodi-Reimagined-Setup-x64.exe'
    shutil.copyfile(setup, asset)
    proof = staging / 'windows-package-result.json'
    shutil.copyfile(evidence, proof)
    notes = staging / 'notes.md'
    notes.write_text(
        'Windows 1.4 private test build %s, commit %s.\n\n'
        'Includes the Windows 1.4 base, native provider/address recovery integration, '
        "the owner's Home focus and automatic-check fixes, and retired add-on packaging repairs. "
        'Every provider starts on (a switch you set stays); P2P requires a confirmed VPN.\n\n'
        'Close Kodi and install over the existing installation to keep accounts, settings and library. '
        'Launch Kodi Reimagined and select Home. Live playback and upgrade acceptance need owner testing.\n\n'
        'Desktop Google Drive sign-in configured: %s.\n\n'
        'Windows package probe passed. Evidence is attached. Run: '
        'https://github.com/%s/actions/runs/%s\n\nInstaller sha256: %s\n'
        % (number, sha,
           'yes' if os.environ.get('GOOGLE_DESKTOP_CLIENT_ID') and os.environ.get('GOOGLE_DESKTOP_CLIENT_SECRET') else 'no',
           repo, run_id, digest), encoding='utf-8')
    github(['release', 'create', tag, str(asset), str(proof), '--repo', repo,
            '--draft', '--prerelease', '--target', sha,
            '--title', 'Kodi Reimagined for Windows: Version 1.4 (private test, build %s)' % number,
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
    sha = os.environ['GITHUB_SHA']
    if subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip() != sha:
        raise ValueError('Checkout differs from the requested workflow commit')
    temp = Path(os.environ['RUNNER_TEMP'])
    print(publish(Path('windows-package-evidence/result.json'),
                  temp / 'windows-installer-out' / INSTALLER,
                  temp / ('private-windows-release-' + os.environ.get('GITHUB_RUN_ATTEMPT', '1')),
                  os.environ['GITHUB_REPOSITORY'], sha,
                  os.environ['GITHUB_RUN_NUMBER'], os.environ['GITHUB_RUN_ID']))


if __name__ == '__main__':
    main()

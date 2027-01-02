"""Validate research/approval/failure consistency, not live integration readiness."""
from pathlib import Path
import json,re
ROOT=Path(__file__).resolve().parents[1]
# The two reports are records of runs on the commit they name. The lock has moved on since (both public file lists compared, 2026-12-30): these files came later, none went away.
# A lock that changes again without its own run, or a report of another commit, fails here.
REPORTED={'script.module.clouddrive.common':'7d22102557bb95b89abcd2f055597db6f54da05c'}
PINNED={'script.module.clouddrive.common':'35c94f265eab8324e504f3929ce05da359c17eed','plugin.googledrive':'4afe90331a9bb8aed4324e3686f2fb6d410f338d'}
LATER={'plugin.googledrive':{'.github/FUNDING.yml'},
       'script.module.clouddrive.common':{'.github/FUNDING.yml','clouddrive/common/ui/nfo.py','tests/test_listing.py','tests/test_nfo.py','tests/test_own_client.py'}}
def validate(lock,research,suite,roadmap,ci=None):
 assert lock['owner_approved'] and research['owner_approved'],'Missing owner approval'
 assert lock['selected_architecture']=='direct-google-pkce'
 assert lock['oauth']=={'authorization_endpoint':'https://accounts.google.com/o/oauth2/v2/auth','token_endpoint':'https://oauth2.googleapis.com/token','scope':'https://www.googleapis.com/auth/drive.file','redirect':'loopback-127.0.0.1','runtime_verified':False},'Unexpected direct OAuth configuration'
 # The research/suite reports are historical records, not current runtime configuration.
 assert not research['ios_runtime_verified'] and not suite['ios_runtime_verified']
 identities=[];later=0;newer=False
 for repo in lock['repositories']:
  assert re.fullmatch('[0-9a-f]{40}',repo['commit'])
  assert repo['files'],'Missing source identities'
  paths=[]
  for f in repo['files']:
   p=Path(f['path']);assert not p.is_absolute() and '..' not in p.parts
   assert re.fullmatch('[0-9a-f]{40}',f['git_blob_sha'])
   paths.append(f['path'])
  assert len(paths)==len(set(paths)) and 'addon.xml' in paths
  identities+=paths
  ident=repo['addon_id']
  if repo['commit']!=suite['source_commit'] and repo['commit']==PINNED.get(ident):
   assert LATER[ident]<=set(paths),'Files said to be later are not in the lock'
   later+=len(LATER[ident]);newer=newer or ident in REPORTED
 assert suite['complete_upstream_file_identities_recorded']==len(identities)-later,'The lock changed without a run of its own'
 assert suite['passed']+suite['failures']+suite['errors']==suite['tests_run'],'Wrong suite accounting'
 assert suite['suite_passed']==(suite['failures']==0 and suite['errors']==0),'False suite pass'
 assert len(suite['failed_tests'])==suite['errors']+suite['failures']
 effective=suite
 if ci is not None:
  pin=next(x['commit'] for x in lock['repositories'] if x['addon_id']=='script.module.clouddrive.common')
  tested=REPORTED['script.module.clouddrive.common'] if newer else pin
  assert ci['source_commit']==suite['source_commit']==tested,'CI tested a different source revision'
  assert ci['status']=='completed' and ci['conclusion']=='success' and ci['suite_passed'],'CI not successful'
  assert ci['passed']==ci['tests_run'] and ci['errors']==ci['failures']==0
  assert set(suite['failed_tests'])<=set(ci['previously_blocked_tests_now_passed'])
  effective=ci
 if not effective['suite_passed']:
  assert not research['phase3_ready'],'Cannot declare Phase 3 ready with failed required tests'
  assert re.search(r'P3-00[456] — [^\n]+\n  - Status: BLOCKED\.',roadmap),'Failure not reflected in roadmap'
 if research['phase3_ready']:
  assert research['implementation_complete']
  for n in range(1,7):assert f'- [x] P3-{n:03d}' in roadmap
 return {'research_consistent':True,'upstream_suite_ran_on_the_pinned_commit':not newer,'phase3_ready':research['phase3_ready'],'upstream_suite_passed':effective['suite_passed'],'source_file_identities':len(identities),'owner_approved_architecture':lock['selected_architecture']}
if __name__=='__main__':
 result=validate(json.loads((ROOT/'migration/google-drive/source-lock.json').read_text()),json.loads((ROOT/'reports/google-drive-research.json').read_text()),json.loads((ROOT/'reports/drive-upstream-validation.json').read_text()),(ROOT/'docs/archive/ROADMAP-HISTORY.md').read_text(encoding='utf-8'),json.loads((ROOT/'reports/drive-ci-validation.json').read_text()) if (ROOT/'reports/drive-ci-validation.json').exists() else None)
 print(json.dumps(result))

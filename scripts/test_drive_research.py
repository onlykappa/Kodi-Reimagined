import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import copy,json,unittest
from pathlib import Path
from check_drive_research import validate
ROOT=Path(__file__).resolve().parents[1]
class ResearchPolicyTests(unittest.TestCase):
 def setUp(self):
  self.lock=json.loads((ROOT/'migration/google-drive/source-lock.json').read_text())
  self.research=json.loads((ROOT/'reports/google-drive-research.json').read_text())
  self.suite=json.loads((ROOT/'reports/drive-upstream-validation.json').read_text())
  self.ci=json.loads((ROOT/'reports/drive-ci-validation.json').read_text())
  self.roadmap=(ROOT/'docs/archive/ROADMAP-HISTORY.md').read_text(encoding='utf-8')
 def run_check(self):return validate(self.lock,self.research,self.suite,self.roadmap,self.ci)
 def test_current_evidence(self):self.assertTrue(self.run_check()['research_consistent'])
 def test_the_reports_are_of_an_earlier_commit_and_that_is_said(self):
  self.assertFalse(self.run_check()['upstream_suite_ran_on_the_pinned_commit'])
 def test_a_lock_that_moves_again_needs_its_own_run(self):
  common=next(x for x in self.lock['repositories'] if x['addon_id']=='script.module.clouddrive.common')
  common['files'].append(dict(common['files'][0],path='tests/one_more.py'))
  with self.assertRaises(AssertionError):self.run_check()
  common['files'].pop();common['commit']='b'*40
  with self.assertRaises(AssertionError):self.run_check()
 def test_unapproved_architecture(self):
  self.research['owner_approved']=False
  with self.assertRaises(AssertionError):self.run_check()
 def test_false_readiness(self):
  self.research['phase3_ready']=True
  self.research['implementation_complete']=False
  with self.assertRaises(AssertionError):self.run_check()
 def test_scope_expansion(self):
  self.lock['oauth']['scope']='https://www.googleapis.com/auth/drive'
  with self.assertRaises(AssertionError):self.run_check()
 def test_ci_revision_mismatch(self):
  self.ci['source_commit']='a'*40
  with self.assertRaises(AssertionError):self.run_check()
 def test_failed_ci(self):
  self.ci['conclusion']='failure'
  with self.assertRaises(AssertionError):self.run_check()
 def test_hidden_errors(self):
  self.suite['suite_passed']=True
  with self.assertRaises(AssertionError):self.run_check()
if __name__=='__main__':unittest.main()

import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import re
import unittest
from pathlib import Path
from check_roadmap import summarize,validate,progress_line
ROOT=Path(__file__).resolve().parents[1]
class Today(unittest.TestCase):
 """ROADMAP.md since Version 1 (2026-12-18): plain sections, no task numbers. The numbered plan went to the archive whole."""
 def setUp(self):self.text=(ROOT/'ROADMAP.md').read_text(encoding='utf-8')
 def test_it_says_where_we_are_what_is_next_and_what_is_wrong(self):
  heads=re.findall(r'^## (.+)$',self.text,re.M)
  for head in ('Where we are','What\'s in Version 1','Next, in order','Known issues'):self.assertEqual(sum(h.startswith(head) for h in heads),1,head)
  self.assertIn('| | iPhone | Windows |',self.text)
  steps=re.findall(r'^(\d+)\. \S',self.text.split('## Next, in order',1)[1].split('\n## ',1)[0],re.M)
  self.assertTrue(steps);self.assertEqual(steps,[str(n+1) for n in range(len(steps))])
 def test_every_file_it_points_to_is_there(self):
  links=[link.split('#')[0] for link in re.findall(r'\]\(([^)\s]+)\)',self.text) if '://' not in link and not link.startswith('#')]
  self.assertIn('docs/archive/ROADMAP-HISTORY.md',links)
  self.assertEqual([link for link in links if not (ROOT/link).exists()],[])
 def test_the_numbered_plan_is_only_in_the_archive(self):
  self.assertNotRegex(self.text,r'(?m)^- \[[ x]\] P[1-5]-\d{3} ')
class RoadmapTests(unittest.TestCase):
 """The checker of the numbered plan, on the plan as it was kept. The good text passes first, so a spoiled one fails for its own reason."""
 def setUp(self):
  self.text=(ROOT/'docs/archive/ROADMAP-HISTORY.md').read_text(encoding='utf-8')
  validate(self.text,progress_line(summarize(self.text)))
 def test_status_change(self):
  original=summarize(self.text)
  text=re.sub(r'- \[x\] (P\d-\d{3} — .*?Status:) COMPLETE\.',r'- [ ] \1 NOT STARTED.',self.text,count=1,flags=re.S)
  result=summarize(text);self.assertEqual(result['completed_count'],original['completed_count']-1)
  line=progress_line(result);text=re.sub(r'Progress: .*',line,text,count=1)
  validate(text,line)
 def test_add_task(self):
  before=summarize(self.text)
  text=self.text+'\n- [ ] P5-999 — Regression fixture\n  - Status: NOT STARTED. Dependencies: P5-001.\n  - Deliverable and acceptance: fixture\n  - Validation: fixture\n  - Evidence: pending.\n'
  result=summarize(text);self.assertEqual(result['tasks'],before['tasks']+1)
  validate(re.sub(r'Progress: .*',progress_line(result),text,count=1),progress_line(result))
 def test_inconsistent_status(self):
  with self.assertRaisesRegex(AssertionError,'Status mismatch'):summarize(re.sub(r'- \[x\] (P\d-)',r'- [ ] \1',self.text,count=1))
 def test_unknown_dependency(self):
  text=self.text.replace('Dependencies: P1-001.','Dependencies: P1-999.',1)
  with self.assertRaisesRegex(AssertionError,'Unknown dependency'):summarize(text)
 def test_dependency_cycle(self):
  text=self.text.replace('Dependencies: P1-001.','Dependencies: P1-002.',1)
  with self.assertRaisesRegex(AssertionError,'Dependency cycle'):summarize(text)
 def test_visual_review_gates(self):
  self.assertIn('P4-007 — Compare real Kodi and Arctic Fuse source code',self.text)
  self.assertIn('P4-008 — Investigate iPhone 16 Pro simulator feasibility',self.text)
  self.assertIn('Dependencies: P5-007.',self.text)
  self.assertIn('P5-007 — Obtain final owner screenshot review',self.text)
 def test_stale_tracker(self):
  with self.assertRaisesRegex(AssertionError,'Stale progress'):validate(self.text,'Progress: invalid')
if __name__=='__main__':unittest.main()

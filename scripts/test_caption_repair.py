"""A prepared copy with zero-length subtitle cues is re-packed once the converter can fix them, once per framework revision (build 639 log 9f7b4ab2)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json,sys,tempfile,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
LIB=ROOT/'migration/bundled-bootstrap/resources/lib'
sys.dont_write_bytecode=True;sys.path.insert(0,str(LIB))
import caption_repair as cr

BAD={'tracks':[{'id':1,'zero_length':False},{'id':2,'zero_length':True}]}
GOOD={'tracks':[{'id':1,'zero_length':False}]}

class Repair(unittest.TestCase):
    def setUp(self):cr.REMAKE=True   # the re-make is off by default (owner, 2026-11-30); these test the rule itself
    def tearDown(self):cr.REMAKE=False
    def test_the_revision_is_read_from_the_build_file(self):
        d=tempfile.mkdtemp();p=Path(d)/'build.json'
        p.write_text(json.dumps({'frameworks':{'airplay':{'tag':'kodi-airplay-r72'}}}));self.assertEqual(cr.revision(str(p)),72)
        p.write_text(json.dumps({'frameworks':{'airplay':{'tag':'kodi-airplay-r71'}}}));self.assertEqual(cr.revision(str(p)),71)
        p.write_text('{no');self.assertEqual(cr.revision(str(p)),0);self.assertEqual(cr.revision(str(Path(d)/'none.json')),0)
    def test_nothing_happens_before_the_converter_can_fix_it(self):
        tried={};self.assertFalse(cr.due('u','k',tried,installed=71,probe=lambda u:BAD));self.assertEqual(tried,{})
    def test_a_copy_with_zero_length_cues_is_due_once_per_revision(self):
        tried={}
        self.assertTrue(cr.due('u','k',tried,installed=72,probe=lambda u:BAD));self.assertEqual(tried,{'k':72})
        self.assertFalse(cr.due('u','k',tried,installed=72,probe=lambda u:BAD))   # the converter did not fix it: not again at r72
        self.assertTrue(cr.due('u','k',tried,installed=73,probe=lambda u:BAD))   # a newer converter tries once more
    def test_good_unreadable_or_failing_copies_are_left_alone(self):
        tried={}
        for probe in (lambda u:GOOD,lambda u:None,lambda u:{}):self.assertFalse(cr.due('u','k',tried,installed=72,probe=probe))
        def boom(u):raise OSError('gone')
        self.assertFalse(cr.due('u','k',tried,installed=72,probe=boom));self.assertEqual(tried,{})
    def test_the_library_check_asks_only_for_ready_copies_with_a_good_layout(self):
        text=(LIB/'prepare_downloads.py').read_text()
        self.assertIn("elif streamable_video(probe) and probe.get('fast_open') is not False and ready(item):",text)
        self.assertIn("caption_repair.due(source,key(item),self.state.setdefault('captions',{}))",text)
    def test_a_repack_the_caption_check_asked_for_survives_the_second_look(self):
        # ISSUE-486 (owner log 0d8c75c0, Iron Man): the run's own inspection finds due() already answered, so it must keep the ask
        asked={'fast_open':False,'layout_reason':cr.REASON}
        again={'fast_open':True,'codec':'h264'}
        self.assertEqual(cr.carry(asked,dict(again))['fast_open'],False)
        self.assertEqual(cr.carry(asked,dict(again))['layout_reason'],cr.REASON)
        self.assertTrue(cr.carry({'fast_open':False,'layout_reason':'fragment_index'},dict(again))['fast_open'])   # other reasons are re-judged
        self.assertTrue(cr.carry(None,dict(again))['fast_open'])
        self.assertIn("caption_repair.carry(job.get('probe'),q.inspect_source(item,keep_going))",(LIB/'prepare_cloud.py').read_text())
class Off(unittest.TestCase):
    def test_the_remake_is_off_by_default_and_asks_for_nothing(self):
        self.assertFalse(cr.REMAKE)
        self.assertFalse(cr.due('u','k',{},installed=99,probe=lambda u:BAD))
        asked={'fast_open':False,'layout_reason':cr.REASON}
        self.assertTrue(cr.carry(asked,{'fast_open':True})['fast_open'])

    def test_videos_already_asked_only_for_captions_go_back_to_done(self):
        waiting={'status':'waiting','repack':True,'stream_only':True,'probe':{'fast_open':False,'layout_reason':cr.REASON}}
        failed={'status':'failed','repack':True,'error':'x','probe':{'fast_open':False,'layout_reason':cr.REASON}}
        other={'status':'waiting','repack':True,'probe':{'fast_open':False,'layout_reason':'fragment_index'}}
        running={'status':'committing','repack':True,'probe':{'fast_open':False,'layout_reason':cr.REASON}}
        kept={'status':'waiting','kept':True,'probe':{'fast_open':False,'layout_reason':cr.REASON}}
        state={'jobs':{'a':waiting,'b':failed,'c':other,'d':running,'e':kept}}
        self.assertEqual(cr.release(state),2)
        self.assertEqual((waiting['status'],failed['status']),('done','done'))
        self.assertNotIn('repack',waiting);self.assertNotIn('error',failed)
        self.assertEqual((other['status'],running['status'],kept['status']),('waiting','committing','waiting'))

class Order(unittest.TestCase):
    def test_huge_files_are_made_after_the_others(self):
        import prepare_downloads as pd
        small={'source':{'name':'Show S01E01.mkv','size':2*1024**3}}
        big={'source':{'name':'Film.2160p.mkv','size':20*1024**3}}
        self.assertLess(pd.order_key('a',small),pd.order_key('b',big))
        self.assertLess(pd.order_key('b',dict(big,priority=5)),pd.order_key('a',small))   # the owner's own choice still goes first


if __name__=='__main__':unittest.main()

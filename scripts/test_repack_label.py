"""Owner (build 192): "all my stuff is re converting even though it says ready in library status". Movies prepared
before build 191 are re-packed so Kodi opens them quickly (owner: keep it automatic); Transfers' Up next now says
"faster start" for them instead of "convert", and they wait behind real work."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
import shared_files
ROOT=Path(__file__).resolve().parents[1];BOOT=shared_files.BOOT
sys.dont_write_bytecode=True;sys.path[:0]=[str(BOOT/'resources/lib'),str(BOOT)]
import prepare_downloads,transfers

class Label(unittest.TestCase):
 def test_up_next_says_faster_start_for_repacks(self):
  with tempfile.TemporaryDirectory() as p:
   prepare_downloads.save(p,{'jobs':{'a':{'source':{'id':'a','name':'Fall.2.mkv','size':2*1024**3},'status':'waiting','repack':True},
                                     'b':{'source':{'id':'b','name':'Scary.Movie.mkv','size':1024**3},'status':'waiting','probe':{'copy_video':False}},
                                     'c':{'source':{'id':'c','name':'New.Film.mkv','size':3*1024**3},'status':'waiting'}},'sessions':{}})
   lines=dict(transfers.queue_lists(p,0))
  self.assertTrue(any(v.startswith('faster start · 2.0 GB') for v in lines.values()),lines)
  self.assertTrue(any(v.startswith('convert · 1.0 GB') for v in lines.values()),lines)
  self.assertTrue(any(v.startswith('prepare · 3.0 GB') for v in lines.values()),lines)   # not read yet
 def test_repacks_wait_behind_real_work(self):
  # The app's own order: the owner's choice, what is watched next, ordinary work, repacks, and very large files last. The slots run the other way round, so they decide nothing.
  job=lambda name,**more:dict({'source':{'id':name,'name':name+'.mkv','size':more.pop('size',1024**3)},'status':'waiting'},**more)
  jobs={'e':job('Chosen',repack=True,priority=5),'d':job('Next',repack=True),'c':job('Plain'),'b':job('Again',repack=True),'a':job('Huge',size=prepare_downloads.HEAVY)}
  with patch.object(prepare_downloads,'WATCH_NEXT',[lambda name:name=='Next.mkv']):
   order=sorted(jobs,key=lambda slot:prepare_downloads.order_key(slot,jobs[slot]))
  self.assertEqual([jobs[s]['source']['id'] for s in order],['Chosen','Next','Plain','Again','Huge'])

if __name__=='__main__':unittest.main()

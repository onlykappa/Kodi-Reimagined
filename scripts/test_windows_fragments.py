"""WIN-150: the fragment map of a fragmented MP4 (mfra at the end) is read into the cache so Kodi's moof hops hit it."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import queue,struct,sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'migration/bundled-bootstrap/resources/lib'))
import drive_proxy as dp

def box(kind,body):return struct.pack('>I4s',8+len(body),kind)+body

def mfra(offsets,version=1):
    width=8 if version else 4
    entries=b''.join(int(n).to_bytes(width,'big')+int(o).to_bytes(width,'big')+b'\x01\x01\x01' for n,o in enumerate(offsets))
    tfra=box(b'tfra',bytes([version])+b'\0\0\0'+struct.pack('>III',1,0,len(offsets))+entries)
    body=tfra+struct.pack('>I4sBBBBI',16,b'mfro',0,0,0,0,0)[:12]
    size=8+len(body)+4
    return struct.pack('>I4s',size,b'mfra')+body+struct.pack('>I',size)

class Fragments(unittest.TestCase):
    def test_offsets_come_from_the_mfra_in_the_tail(self):
        for version in (0,1):
            tail=b'x'*100+mfra([50,3<<20,9<<20],version)
            self.assertEqual(dp.fragment_offsets(tail,0,1<<30),[50,3<<20,9<<20])

    def test_no_mfra_or_a_cut_one_gives_nothing(self):
        self.assertEqual(dp.fragment_offsets(b'x'*500,0,1000),[])
        self.assertEqual(dp.fragment_offsets(mfra([5,6])[10:],0,1000),[])

    def test_the_map_reads_every_fragments_block_once_and_logs_it(self):
        offsets=[100,3*dp.BLOCK+5,9*dp.BLOCK]
        total=20*dp.BLOCK
        tail=mfra(offsets)
        class Blocks:
            def __init__(self):self.queue=queue.Queue();self.got={}
            def has(self,f,s,i):return (i) in self.got
            def put(self,f,s,i,d):self.got[i]=len(d)
        class Resp:
            status=206
            def __init__(self,n):self.n=n
            def read(self):return b'\0'*self.n
            def close(self):pass
        class Up:
            def __init__(self):self.lines=[]
            def get(self,f,rng):
                a,b=rng.split('=')[1].split('-');return Resp(int(b)-int(a)+1)
            def drop(self):pass
            def log(self,t):self.lines.append(t)
        warm=dp.Warm();warm.blocks=Blocks();up=Up()
        warm._fragments(up,'F',total,total-len(tail),tail)
        self.assertEqual(set(warm.blocks.got),{0,3,9})
        self.assertTrue(any('fragment map: 3 fragments' in l for l in up.lines))

if __name__=='__main__':unittest.main()

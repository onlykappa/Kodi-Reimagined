import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import sys,os,struct,time,tempfile,io,shutil,unittest,urllib.request
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'migration/bundled-bootstrap/resources/lib'))
import drive_proxy as dp
MB=1<<20
SIZE=60*MB
offs=[50000,7*MB+300,15*MB+900000,22*MB,31*MB+5,38*MB,47*MB+1000,55*MB]
def box(k,b):return struct.pack('>I4s',8+len(b),k)+b
ent=b''.join(struct.pack('>QQ',n,o)+b'\1\1\1' for n,o in enumerate(offs))
tfra=box(b'tfra',bytes([1])+b'\0\0\0'+struct.pack('>III',1,0,len(offs))+ent)
mfro=struct.pack('>I4sI',16,b'mfro',0)
size=8+len(tfra)+16
mfra=struct.pack('>I4s',size,b'mfra')+tfra+mfro+struct.pack('>I',size)
mfra=mfra  # mfro already holds 12 bytes + size
DATA=bytearray(os.urandom(1024))*(SIZE//1024)
DATA[-len(mfra):]=mfra
DATA=bytes(DATA)
class R(io.BytesIO):
    def __init__(s,st,b,h):super().__init__(b);s.status=st;s.h=h
    def getheader(s,k,d=None):return s.h.get(k,d)
class C:
    log=[]
    def request(s,m,p,headers):s.last=headers.get('Range');C.log.append(s.last)
    def getresponse(s):
        a,b=s.last.split('=')[1].split('-');a=int(a);b=int(b) if b else SIZE-1;b=min(b,SIZE-1)
        return R(206,DATA[a:b+1],{'Content-Length':str(b-a+1),'Content-Range':'bytes %d-%d/%d'%(a,b,SIZE),'Content-Type':'video/mp4'})
    def close(s):pass
class FOS:
    name='nt'
    def __getattr__(s,k):return getattr(os,k)

class Reopen(unittest.TestCase):
    """WIN-153: a fragmented mp4 opened twice (stop between): the second open asks Drive for nothing, also when Kodi reads more than the moof's block."""
    def setUp(self):
        self.real=dp.os;dp.os=FOS();C.log=[];self.cd=tempfile.mkdtemp();self.log=[]
        self.srv,self.port=dp.start(lambda f:'t',connect=C,cache_dir=self.cd,log=self.log.append)
    def tearDown(self):
        self.srv.shutdown();self.srv.server_close();dp.os=self.real;shutil.rmtree(self.cd,ignore_errors=True)
    def get(self,path,rng=None):
        req=urllib.request.Request('http://127.0.0.1:%d%s'%(self.port,path),headers={'Range':rng} if rng else {})
        with urllib.request.urlopen(req) as r:return r.read()
    def hops(self,length):
        n=len(self.log)
        for o in offs:
            body=self.get('/drive/F1/Fall.mp4','bytes=%d-%d'%(o,o+length-1))
            self.assertEqual(body,DATA[o:o+length])
        return sum(1 for l in self.log[n:] if 'Drive range' in l and ('cached=0' in l or 'then Drive' in l))   # reads that needed Drive (the filler's own reads are not Kodi's)
    def warm(self):
        urllib.request.urlopen('http://127.0.0.1:%d/warm/F1/Fall.mp4'%self.port).read()
        end=time.time()+5
        while time.time()<end and not any('fragment map' in l for l in self.log):time.sleep(0.02)
    def test_short_hops_are_cached_and_stay_after_a_stop(self):
        self.warm();self.assertEqual(self.hops(200000),0)
        dp.clear_cache();self.assertEqual(self.hops(200000),0)
    def test_long_hops_fetch_whole_blocks_once_and_stay_after_a_stop(self):
        self.warm();self.assertGreater(self.hops(2500000),0)
        self.assertEqual(self.hops(2500000),0)
        dp.clear_cache();self.assertEqual(self.hops(2500000),0)

if __name__=='__main__':unittest.main()

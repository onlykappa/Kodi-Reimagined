"""A host the phone's DNS answers wrongly is connected by DNS over HTTPS's address (owner, build 634 log 89646295: Crew's embedsports host failed TLS on the phone's
addresses and worked on DoH's)."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json,os,socket,sys,tempfile,types,unittest
from pathlib import Path
sys.dont_write_bytecode=True
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'migration/bundled-bootstrap/resources/lib'))
import dns_override as d,host_check as hc

OK='ok TLSv1.3';BAD='tls refused ([SSL] unknown error)'
class Decide(unittest.TestCase):
    def test_the_logged_case_is_an_override(self):   # phone DNS: 4 addresses that refuse TLS; DoH: one that works
        own=['1.1.1.1','1.1.1.2','1.1.1.3','1.1.1.4']
        self.assertEqual(d.decide('taifood-blog.asia',lambda h:own,lambda h:['104.21.9.9'],lambda h,a:OK if a=='104.21.9.9' else BAD),('override','104.21.9.9'))
    def test_working_dns_needs_no_override_and_nothing_resolved_is_none(self):
        self.assertEqual(d.decide('h',lambda h:['1.1.1.1'],lambda h:['2.2.2.2'],lambda h,a:OK),('fine',''))
        self.assertEqual(d.decide('h',lambda h:['1.1.1.1'],lambda h:['1.1.1.1'],lambda h,a:BAD),('none',''))   # DoH says the same address: nothing better to use
        self.assertEqual(d.decide('h',lambda h:['1.1.1.1'],lambda h:['2.2.2.2'],lambda h,a:BAD),('none',''))   # DoH's does not work either
        def boom(h):raise OSError('x')
        self.assertEqual(d.decide('h',boom,boom,lambda h,a:BAD),('none',''))
class Refresh(unittest.TestCase):
    def test_the_table_follows_the_checks(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            f=os.path.join(t,'x','dns-overrides.json');logs=[]
            sysd={'a.example':['1.1.1.1'],'b.example':['3.3.3.3']};dohd={'a.example':['9.9.9.9'],'b.example':['3.3.3.3']}
            tls=lambda h,a:OK if a in ('9.9.9.9','3.3.3.3') else BAD
            now=[1000.0]
            out=d.refresh(f,('a.example','b.example'),lambda h:sysd[h],lambda h:dohd[h],tls,lambda:now[0],logs.append)
            self.assertEqual(out,{'a.example':'9.9.9.9'});self.assertEqual(json.load(open(f)),{'a.example':{'ip':'9.9.9.9','at':1000}})
            self.assertIn('dns override: a.example connects by public address',logs[0]);self.assertNotIn('9.9.9.9',' '.join(logs))   # no address in the log
            sysd['a.example']=['9.9.9.9']                              # the phone's DNS is right again
            out=d.refresh(f,('a.example','b.example'),lambda h:sysd[h],lambda h:dohd[h],tls,lambda:now[0],logs.append)
            self.assertEqual(out,{});self.assertEqual(json.load(open(f)),{});self.assertIn('override removed',logs[-1])
    def test_only_listed_hosts_are_kept(self):
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
            f=os.path.join(t,'o.json');d.save(f,{'evil.example':{'ip':'6.6.6.6','at':1}})
            d.refresh(f,('a.example',),lambda h:[],lambda h:[],lambda h,a:BAD);self.assertEqual(d.load(f),{})
class Hosts(unittest.TestCase):
    def test_the_service_no_longer_runs_the_crew_patch_and_the_host_lists_agree(self):
        svc=(ROOT/'migration/bundled-bootstrap/service.py').read_text()
        self.assertNotIn('sports_crew_patch',svc);self.assertNotIn('dns_override',svc)   # its only reader was The Crew's lookup wrapper (retired 2026-12-06)
        self.assertEqual(hc.HOSTS,d.HOSTS)
if __name__=='__main__':unittest.main()

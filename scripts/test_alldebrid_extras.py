"""Controlled API/queue contracts; no account, network or copyrighted test media."""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'migration/bundled-bootstrap/resources/lib'))
import alldebrid
import debrid_drive
import debrid_pick

class Hosts(unittest.TestCase):
    def setUp(self):
        alldebrid._HOST_CACHE.update(until=0,domains=None)
        self.calls=[]
        self.domains={'hosts':['files.example'], 'streams':['video.example'], 'redirectors':['short.example']}
    def api(self, fail=False):
        def request(method,url,data,headers):
            self.calls.append((method,url,data))
            if '/hosts/domains' in url:
                if fail:raise OSError('offline')
                return json.dumps({'status':'success','data':self.domains}).encode()
            return json.dumps({'status':'success','data':{'link':'https://cdn.example/video','filename':'fixture.mp4','filesize':5}}).encode()
        return alldebrid.AllDebrid('synthetic-key',request=request,validate_hosts=True)
    def test_domains_subdomains_streams_redirectors_and_spoofed_suffix(self):
        api=self.api()
        for host in ['files.example','cdn.files.example','VIDEO.EXAMPLE','short.example']:
            self.assertTrue(api.host_support('https://'+host+'/private-path',now=lambda:100))
        self.assertFalse(api.host_support('https://evilfiles.example/x',now=lambda:100))
        self.assertEqual(len(self.calls),1)
        self.assertNotIn('private-path',self.calls[0][1])
    def test_internal_links_do_not_fetch_host_metadata(self):
        api=self.api()
        for host in ['alldebrid.com','www.alldebrid.fr','alldebrid.link']:
            self.assertTrue(api.host_support('https://'+host+'/x'))
        self.assertEqual(self.calls,[])
    def test_unsupported_host_is_refused_before_unlock(self):
        api=self.api()
        with self.assertRaises(alldebrid.Problem) as caught:api.unlock('https://unlisted.example/secret')
        self.assertEqual(caught.exception.code,'LINK_HOST_NOT_SUPPORTED')
        self.assertNotIn('secret',str(caught.exception))
        self.assertEqual(len(self.calls),1)
    def test_metadata_failure_does_not_block_unlock_or_poison_health(self):
        api=self.api(fail=True);health=[];api.observe=health.append
        self.assertEqual(api.unlock('https://files.example/x')[2],5)
        self.assertEqual(health,[None])
        api.unlock('https://files.example/y')
        self.assertEqual(sum('/hosts/domains' in c[1] for c in self.calls),1)
    def test_expired_cache_is_refetched_and_bad_metadata_is_unknown(self):
        api=self.api()
        self.assertTrue(api.host_support('https://files.example/x',now=lambda:100))
        self.domains={'hosts':[], 'streams':[], 'redirectors':[]}
        self.assertIsNone(api.host_support('https://files.example/x',now=lambda:22000))
        self.assertEqual(len(self.calls),2)
    def test_partial_or_malformed_lists_fail_open(self):
        api=self.api()
        for data in [{'hosts':['files.example']},
                     {'hosts':['files.example',42],'streams':[],'redirectors':[]},
                     {'hosts':['https://files.example'],'streams':[],'redirectors':[]}]:
            alldebrid._HOST_CACHE.update(until=0,domains=None)
            self.domains=data
            self.assertIsNone(api.host_support('https://unlisted.example/x',now=lambda:100))

    def test_unknown_or_nonweb_link_is_not_filtered(self):
        api=self.api()
        for link in ['opaque-token','magnet:?xt=urn:btih:example','https://[invalid']:
            self.assertIsNone(api.host_support(link))
        self.assertEqual(self.calls,[])

class APIRecovery(unittest.TestCase):
    def test_status_and_restart_use_documented_methods_and_parameters(self):
        calls=[]
        def request(method,url,data,headers):
            calls.append((method,url,data))
            result={'magnets':{'id':7,'hash':'a'*40,'statusCode':5}} if '/status?' in url else {'message':'restarted'}
            return json.dumps({'status':'success','data':result}).encode()
        api=alldebrid.AllDebrid('synthetic-key',request=request)
        self.assertEqual(api.magnet_info('7')['hash'],'a'*40)
        api.restart('7')
        self.assertEqual(calls[0][0],'GET')
        self.assertIn('/v4.1/magnet/status?',calls[0][1])
        self.assertEqual(calls[1][0],'POST')
        self.assertEqual(calls[1][2],{'id':'7'})
        self.assertIn('/v4/magnet/restart?',calls[1][1])

class Recovery(unittest.TestCase):
    def setUp(self):
        self.job={'hash':'a'*40,'magnet':'7','magnet_account':'account-a','status':'fetching'}
        self.state={};self.calls=[];self.saved=[]
        outer=self
        class API:
            account_key='account-a'
            def add(self,h):return '7',False
            def magnet_info(self,ident):
                outer.calls.append('info')
                return {'id':7,'hash':'a'*40,'statusCode':5}
            def restart(self,ident):outer.calls.append('restart')
        self.api=API()
    def commit(self):self.saved.append(json.loads(json.dumps(self.state)))
    def run_recovery(self):return debrid_drive.restart_failed_magnet(self.api,self.job,self.state,self.commit,lambda:100)
    def test_failure_is_restarted_once_and_durable_before_mutation(self):
        self.job.update(fetch_moved=1,stalled=True,finished=2)
        self.assertTrue(self.run_recovery())
        self.assertEqual(self.job['fetch_moved'],100)
        self.assertNotIn('stalled',self.job)
        self.assertNotIn('finished',self.job)
        self.assertEqual(self.calls,['info','restart'])
        self.assertEqual(self.job['status'],'fetching')
        self.assertEqual(len(self.saved[0]['magnet_restart_attempts']),1)
        self.assertFalse(self.run_recovery())
        self.assertEqual(self.calls,['info','restart'])
    def test_other_account_or_legacy_records_never_contact_server(self):
        for account in [None,'account-b']:
            self.job['magnet_account']=account
            self.assertFalse(self.run_recovery())
        self.assertEqual(self.calls,[])
    def test_wrong_hash_id_and_ready_or_processing_never_restart(self):
        for field,value in [('hash','b'*40),('id',8),('statusCode',4),('statusCode',1)]:
            info={'hash':'a'*40,'id':7,'statusCode':5};info[field]=value
            with patch.object(self.api,'magnet_info',return_value=info):self.assertFalse(self.run_recovery())
        self.assertEqual(self.calls,[])
    def test_ambiguous_post_cannot_repeat_after_reload_or_shared_episode(self):
        with patch.object(self.api,'restart',side_effect=alldebrid.Busy('timeout')):
            with self.assertRaises(alldebrid.Busy):self.run_recovery()
        self.state=json.loads(json.dumps(self.saved[-1]))
        self.job=dict(self.job,episode=2)
        self.assertFalse(self.run_recovery())
        self.assertEqual(self.calls,['info'])
    def test_failed_persistence_never_sends_restart(self):
        def fail():raise OSError('disk full')
        with self.assertRaises(OSError):
            debrid_drive.restart_failed_magnet(self.api,self.job,self.state,fail,lambda:100)
        self.assertEqual(self.calls,['info'])
    def test_fetch_poll_uses_recovery_and_next_failure_still_ends(self):
        self.api.status=lambda ident:(5,0,'failed')
        recover=lambda job:self.run_recovery()
        changed,ended=debrid_drive.poll_fetching([self.job],self.api,lambda:100,recover)
        self.assertTrue(changed);self.assertEqual(ended,[])
        changed,ended=debrid_drive.poll_fetching([self.job],self.api,lambda:120,recover)
        self.assertEqual(ended,[self.job]);self.assertEqual(self.job['status'],'failed')
        self.assertEqual(self.calls,['info','restart'])

    def test_concurrent_enqueue_cannot_erase_durable_attempt(self):
        with tempfile.TemporaryDirectory() as profile:
            debrid_drive.save(profile,{'jobs':[],'magnet_restart_attempts':['attempt-a']})
            debrid_drive.save(profile,{'jobs':[]},enqueue=True)
            self.assertEqual(debrid_drive.load(profile)['magnet_restart_attempts'],['attempt-a'])

    def test_atomic_claim_blocks_a_second_stale_worker(self):
        with tempfile.TemporaryDirectory() as profile:
            first=debrid_drive.load(profile)
            second=debrid_drive.load(profile)
            claim=lambda key:debrid_drive.claim_magnet_restart(profile,key)
            self.assertTrue(debrid_drive.restart_failed_magnet(self.api,self.job,first,
                            lambda:debrid_drive.save(profile,first),lambda:100,claim=claim))
            self.assertFalse(debrid_drive.restart_failed_magnet(self.api,dict(self.job),second,
                             lambda:debrid_drive.save(profile,second),lambda:100,claim=claim))
            self.assertEqual(self.calls.count('restart'),1)

    def test_worker_queue_reaches_recovery_from_real_fetch_poll(self):
        with tempfile.TemporaryDirectory() as profile:
            debrid_drive.queue(profile,{'id':'a'*40,'name':'Fixture'},'movie','Fixture')
            self.api.status=lambda ident:(5,0,'failed')
            debrid_drive.step(profile,self.api,object(),clock=lambda:1000)
            self.assertEqual(debrid_drive.load(profile)['jobs'][0]['magnet_account'],'account-a')
            debrid_drive.step(profile,self.api,object(),clock=lambda:1020)
            state=debrid_drive.load(profile)
            self.assertEqual(state['jobs'][0]['status'],'fetching')
            self.assertEqual(self.calls,['info','restart'])
            debrid_drive.step(profile,self.api,object(),clock=lambda:1040)
            self.assertEqual(debrid_drive.load(profile)['jobs'][0]['status'],'failed')
            self.assertEqual(self.calls,['info','restart'])

    def test_new_submission_records_account_without_claiming_exclusivity(self):
        job={'hash':'a'*40}
        self.assertFalse(debrid_drive.start_magnet(self.api,job))
        self.assertEqual(job['magnet'],'7');self.assertEqual(job['magnet_account'],'account-a')
        self.assertNotIn('exclusive',job)


class WithTorBoxPool(unittest.TestCase):
    """The merge of AllDebrid recovery with the TorBox pool (PR #76 onto #82): the pooled api passes AllDebrid's recovery calls through and never TorBox's."""
    class Fake(object):
        account_key='acct-hash'
        def __init__(self):self.restarted=[];self.looked=[]
        def magnet_info(self,ident):self.looked.append(ident);return {'id':ident,'hash':'h','statusCode':9}
        def restart(self,ident):self.restarted.append(ident);return {}
    def pool(self):
        fake=self.Fake()
        services=[debrid_pick.Service('debrid','AllDebrid',lambda:fake,(),lambda e:None,lambda:False)]
        return debrid_pick.Pooled(services),fake
    def test_drive_api_asks_alldebrid_to_check_hosts_and_other_callers_do_not(self):
        made=[]
        class Recorder(object):
            def __init__(self,key,observe=None,validate_hosts=False):made.append(validate_hosts)
        with patch.object(alldebrid,'AllDebrid',Recorder):
            for api,expect in ((debrid_pick.drive_api('p'),True),):
                pass
            pooled=debrid_pick.Pooled(debrid_pick.services(None,alldebrid_token='k',torbox_key=None,validate_hosts=True))
            pooled._api(pooled.pool[0])
            pooled2=debrid_pick.Pooled(debrid_pick.services(None,alldebrid_token='k',torbox_key=None))
            pooled2._api(pooled2.pool[0])
        self.assertEqual(made,[True,False])
    def test_alldebrid_ids_pass_through_and_the_account_key_is_the_alldebrid_one(self):
        pooled,fake=self.pool()
        self.assertEqual(pooled.account_key,'acct-hash')
        self.assertEqual(pooled.magnet_info('123')['id'],'123')
        pooled.restart('123')
        self.assertEqual(fake.restarted,['123'])
    def test_a_torbox_id_never_reaches_alldebrid_recovery(self):
        pooled,fake=self.pool()
        self.assertEqual(pooled.magnet_info('tb:77'),{})
        with self.assertRaises(Exception):pooled.restart('tb:77')   # no TorBox service in this pool: refused, never sent to AllDebrid
        self.assertEqual((fake.looked,fake.restarted),([],[]))
    def test_the_account_key_is_recorded_only_for_an_alldebrid_id(self):
        class Api(object):
            account_key='acct-hash'
            def __init__(self,ident):self.ident=ident
            def add(self,info_hash):return self.ident,True
        a={'hash':'h'};debrid_drive.start_magnet(Api('55'),a)
        t={'hash':'h'};debrid_drive.start_magnet(Api('tb:55'),t)
        self.assertEqual(a.get('magnet_account'),'acct-hash')
        self.assertNotIn('magnet_account',t)
    def test_a_failed_torbox_torrent_is_not_offered_to_alldebrid_recovery(self):
        calls=[]
        job={'status':'fetching','magnet':'tb:9','hash':'h','polled':0}
        class Api(object):
            def status(self,ident):return alldebrid.FAILED,0.0,'failed'
        debrid_drive.poll_fetching([job],Api(),clock=lambda:1000,recover=lambda j:calls.append(j) or False)
        self.assertEqual(job['status'],'failed');self.assertIn('TorBox',job['error'])

if __name__=='__main__':unittest.main()

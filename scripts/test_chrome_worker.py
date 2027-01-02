"""Offline service-worker protocol and injected-fetch regressions in Node's VM.

Uses Node only as a test tool. The app and connector remain Python stdlib.
"""
import os as _os, sys as _sys; _sys.path.append(_os.path.dirname(_os.path.abspath(__file__))); import engine_fence  # noqa: E401,E402,F401  no test reaches the engine on this PC
from pathlib import Path
import subprocess
import unittest

ROOT = Path(__file__).resolve().parents[1]
HARNESS = r'''
const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict');
const scenario=process.argv[1], source=fs.readFileSync(process.argv[2],'utf8');
const sent=[],scripts=[];let listener,interval,reads=0,fetches=0,approved=true;
let status=200,mime='text/html',large=false;
if(scenario==='denied')approved=false;
if(scenario==='refused')status=403;
if(scenario==='mime')mime='application/octet-stream';
if(scenario==='oversize')large=true;
const observation={state:'readable',rows:[{torrent_hash:'1'.repeat(40),name:'Ubuntu ISO'}]};
const page=vm.createContext({URL,Blob,AbortController,setTimeout,clearTimeout,
 location:{origin:'https://uindex.org'},
 UIndexPageReader:{approved:()=>true,read:()=>observation},
 document:{createElement:()=>({content:{},set innerHTML(value){}})},
 fetch:async(url,options)=>{fetches++;assert.equal(options.credentials,'same-origin');assert.equal(options.redirect,'error');
   return {ok:status===200,status,headers:{get:key=>key==='Content-Type'?mime:key==='Retry-After'?'30':null},
     body:{getReader:()=>({read:async()=>{reads++;return reads===1?{value:new Uint8Array(large?2*1024*1024+1:10),done:false}:{done:true};}})}};}
});
const port={onMessage:{addListener:fn=>listener=fn},onDisconnect:{addListener:()=>{}},
 postMessage:message=>{sent.push(message);queueMicrotask(()=>listener({id:message.id,ok:true,value:message.type==='authorize'?{allowed:approved}:{accepted:true}}));},disconnect:()=>{}};
const chrome={runtime:{id:'test',connectNative:()=>port,onMessage:{addListener:()=>{}}},
 tabs:{get:async()=>({url:scenario==='wrong-origin'?'https://example.org/':'https://uindex.org/'})},
 storage:{local:{get:async()=>({}),set:async()=>{}}},
 scripting:{executeScript:async options=>{scripts.push(options);if(options.files)return [];
   return [{result:await vm.runInContext('('+options.func.toString()+')',page)(...options.args)}];}}};
const worker=vm.createContext({chrome,URL,Map,Date,setTimeout,clearTimeout,setInterval:fn=>{interval=fn;},console});
vm.runInContext(source,worker);
(async()=>{
 if(scenario==='wrong-origin'){await assert.rejects(vm.runInContext('connect(1)',worker));assert.equal(sent.length,0);return;}
 await vm.runInContext('connect(1)',worker);sent.length=0;
 if(scenario==='spacing')vm.runInContext('lastFinished=Date.now()',worker);
 const started=Date.now();
 await vm.runInContext('run({id:"job",url:"https://uindex.org/search.php?search=Ubuntu",deadline:Date.now()/1000+20})',worker);
 if(scenario==='denied'){assert.equal(scripts.length,0);assert.equal(fetches,0);return;}
 assert.equal(fetches,1);
 const result=sent.find(message=>message.type==='result');
 if(scenario==='oversize'){assert.equal(result,undefined);assert.ok(sent.some(message=>message.type==='error'));return;}
 assert.ok(result);
 if(scenario==='mime'){assert.equal(reads,0);assert.equal(result.value.state,'unrecognized');}
 else if(scenario==='refused'){assert.equal(reads,0);assert.equal(result.value.http,403);assert.equal(result.value.retry_after_seconds,30);}
 else{assert.equal(result.value.state,'readable');assert.equal(result.value.rows.length,1);assert.equal(result.value.cookies,undefined);}
 if(scenario==='spacing')assert.ok(Date.now()-started>=1950,'two-second gap was lost');
})().catch(error=>{console.error(error);process.exitCode=1;});
'''


class Worker(unittest.TestCase):
    def scenario(self, name):
        result = subprocess.run(['node', '-e', HARNESS, name,
                                 str(ROOT / 'migration/browser-chrome-reader/native-worker.js')],
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_metadata_only_round_trip(self):
        self.scenario('normal')

    def test_permission_loss_sends_nothing(self):
        self.scenario('denied')

    def test_403_remains_refused_with_retry_after(self):
        self.scenario('refused')

    def test_non_html_is_not_read(self):
        self.scenario('mime')

    def test_oversize_page_cancels_job(self):
        self.scenario('oversize')

    def test_two_second_gap_between_jobs(self):
        self.scenario('spacing')

    def test_connection_rejects_other_origins(self):
        self.scenario('wrong-origin')


if __name__ == '__main__':
    unittest.main()

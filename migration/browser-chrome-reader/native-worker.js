"use strict";
const HOST = "com.kodi_reimagined.uindex";
let port = null, tabId = null, active = null, polling = false, nextId = 0, lastFinished = 0;
const pending = new Map();
function call(type, fields={}) {
  if (!port) return Promise.reject(new Error("Kodi connection is not enabled."));
  const id=++nextId;
  return new Promise((resolve,reject)=>{
    const timer=setTimeout(()=>{pending.delete(id);reject(new Error("Kodi did not answer."));},15000);
    pending.set(id,{resolve,reject,timer});port.postMessage({id,type,...fields});
  });
}
function disconnect(){
  for(const item of pending.values()){clearTimeout(item.timer);item.reject(new Error("Kodi connection closed."));}
  pending.clear();port=null;
  if(active)abort(active);
}
async function abort(job){
  job.stopped=true;
  try{await chrome.scripting.executeScript({target:{tabId:job.tabId},func:id=>{
    const job=globalThis.UIndexNativeJob;if(job?.id===id)job.controller.abort();
  },args:[job.id]});}catch(_){}
}
async function connect(id){
  const tab=await chrome.tabs.get(id);
  if(new URL(tab.url||"about:blank").origin!=="https://uindex.org")throw new Error("Open a UIndex tab first.");
  if(active&&active.tabId!==id)throw new Error('Wait for the current Kodi request before changing tabs.');
  tabId=id;
  if(!port){
    port=chrome.runtime.connectNative(HOST);
    port.onDisconnect.addListener(()=>{void chrome.runtime.lastError;disconnect();});
    port.onMessage.addListener(message=>{
      const item=pending.get(message.id);if(!item)return;
      pending.delete(message.id);clearTimeout(item.timer);
      if(message.ok)item.resolve(message.value);else item.reject(new Error(message.error||"Metadata transfer failed."));
    });
  }
  await call("poll",{ready:false});
  await chrome.storage.local.set({kodiBridgeTab:id,kodiBridgeEnabled:true});
}
async function run(job){
  const current=active={...job,tabId};
  try{
    while(!current.stopped&&Date.now()-lastFinished<2000)await new Promise(resolve=>setTimeout(resolve,100));
    if(current.stopped)return;
    if(!(await call("authorize",{job:job.id})).allowed)return;
    if(current.stopped)return;
    await chrome.scripting.executeScript({target:{tabId},files:["reader-core.js"]});
    if(current.stopped)return;
    const results=await chrome.scripting.executeScript({target:{tabId},func:async (job)=>{
      const reader=globalThis.UIndexPageReader;
      if(!reader?.approved(job.url)||location.origin!=="https://uindex.org")throw new Error("Unsupported page.");
      if(globalThis.UIndexReaderJob?.running)throw new Error('An interactive scan is running.');
      const controller=new AbortController();globalThis.UIndexNativeJob={id:job.id,controller};
      const timer=setTimeout(()=>controller.abort(),Math.max(1,Math.min(20000,job.deadline*1000-Date.now())));
      try{
        if(Date.now()>=job.deadline*1000)throw new Error('Request expired.');
        const response=await fetch(job.url,{credentials:"same-origin",cache:"no-store",redirect:"error",signal:controller.signal});
        if(!response.ok){
          const header=response.headers.get('Retry-After')||'',seconds=/^\d+$/.test(header)?Number(header):Math.ceil((Date.parse(header)-Date.now())/1000);
          return {http:response.status,state:response.status===403?"verification-needed":response.status===429?'rate-limited':"request-failed",rows:[],checked_at:new Date().toISOString(),retry_after_seconds:Number.isFinite(seconds)?Math.max(0,Math.min(86400,seconds)):0};
        }
        if(!/^(text\/html|application\/xhtml\+xml)(;|$)/i.test(response.headers.get('Content-Type')||'')){
          controller.abort();return {state:'unrecognized',http:response.status,rows:[],checked_at:new Date().toISOString()};
        }
        const chunks=[],stream=response.body.getReader();let bytes=0;
        while(true){const part=await stream.read();if(part.done)break;bytes+=part.value.length;
          if(bytes>2*1024*1024){controller.abort();throw new Error("Page too large.");}chunks.push(part.value);}
        const text=await new Blob(chunks).text(),template=document.createElement("template");
        template.innerHTML=text;
        return {...reader.read(template.content,job.url),http:response.status};
      }finally{clearTimeout(timer);if(globalThis.UIndexNativeJob?.id===job.id)delete globalThis.UIndexNativeJob;}
    },args:[job]});
    await call("result",{job:job.id,value:results[0].result});
  }catch(_){try{await call('error',{job:job.id});}catch(_){}}finally{lastFinished=Date.now();active=null;}
}
async function poll(){
  if(!port||polling)return;polling=true;
  try{
    const tab=await chrome.tabs.get(tabId),ready=new URL(tab.url||"about:blank").origin==="https://uindex.org";
    const reply=await call("poll",{ready,active:active?.id||null});
    if(active&&reply.active_state!=="active")await abort(active);
    if(!active&&reply.job)void run(reply.job);
  }catch(_){}finally{polling=false;}
}
setInterval(poll,250);
chrome.runtime.onMessage.addListener((message,sender,respond)=>{
  if(sender.id!==chrome.runtime.id)return false;
  (async()=>{
    if(message.type==="KODI_CONNECT"){await connect(message.tabId);return {connected:true};}
    if(message.type==="KODI_STATUS")return {connected:!!port,tabId};
    if(message.type==="KODI_DISCONNECT"){
      await chrome.storage.local.set({kodiBridgeEnabled:false});if(port)port.disconnect();disconnect();return {connected:false};
    }
    if(message.type==="KODI_IMPORT"){
      if(!port)return {imported:false,connected:false};
      return {...await call("snapshot",{value:message.value}),connected:true};
    }
    throw new Error("Unsupported operation.");
  })().then(respond,error=>respond({error:error.message}));
  return true;
});
async function restore(){
  const saved=await chrome.storage.local.get(["kodiBridgeEnabled","kodiBridgeTab"]);
  if(saved.kodiBridgeEnabled&&Number.isInteger(saved.kodiBridgeTab)){
    try{await connect(saved.kodiBridgeTab);}catch(_){}
  }
}
void restore();

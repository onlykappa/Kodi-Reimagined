"use strict";
let snapshot = null;
const status = document.getElementById("status");
const sample = document.getElementById("sample");
const read = document.getElementById("read");
const save = document.getElementById("save");
const scan = document.getElementById("scan");
const stop = document.getElementById("stop");
const mode = document.getElementById("mode");
const pageLimit = document.getElementById("pageLimit");
mode.addEventListener("change",()=>{pageLimit.disabled=mode.value==='all';});
let activeJob = null;
const bridgeStatus=document.getElementById('bridgeStatus'),connectKodi=document.getElementById('connectKodi'),disconnectKodi=document.getElementById('disconnectKodi');
async function updateBridge(){
  const reply=await chrome.runtime.sendMessage({type:'KODI_STATUS'});
  const connected=reply?.connected===true;
  connectKodi.hidden=connected;disconnectKodi.hidden=!connected;
  bridgeStatus.textContent=connected?'Connected. Completed reads and scans are sent directly to Kodi.':'Optional: connect to Kodi on this PC. The local connector must be installed first.';
}
connectKodi.addEventListener('click',async()=>{
  connectKodi.disabled=true;
  try{
    const granted=await chrome.permissions.request({permissions:['nativeMessaging'],origins:['https://uindex.org/*']});
    if(!granted)throw new Error('Connection was not enabled. You can still read and save pages.');
    const tab=await activeTab(),reply=await chrome.runtime.sendMessage({type:'KODI_CONNECT',tabId:tab.id});
    if(reply?.error)throw new Error('The local Kodi connector did not connect. Check its installation, then try again.');
    await updateBridge();
  }catch(error){bridgeStatus.textContent=error.message;}finally{connectKodi.disabled=false;}
});
disconnectKodi.addEventListener('click',async()=>{await chrome.runtime.sendMessage({type:'KODI_DISCONNECT'});await updateBridge();});
void updateBridge().catch(()=>{});
function display(value) {
  snapshot = value;
  if (value.kind === "uindex-browser-scan") {
    const reasons = {"page-cap":"Chosen page count reached", "safety-cap":"100-page safety cap reached", "no-next-page":"No further page link found",
      "verification-needed":"Verification needed on the next page", "stopped":"Stopped",
      "popup-closed":"Popup closed", "time-limit":"Scan time limit reached",
      "page-time-limit":"A page did not finish within twenty seconds",
      "rate-limited":"UIndex asked us to slow down", "repeated-page":"A repeated page was detected"};
    status.textContent = `${value.count} unique torrent hashes.\n${value.pages_read}/${value.page_cap} pages read; ${value.duplicates_removed} duplicates removed.\n${value.start_page ? 'Pages '+value.start_page+'–'+value.end_page+'.\n' : ''}${reasons[value.stop_reason] || value.stop_reason}.`;
  } else {
    const labels = {readable:`${value.count} unique torrent hashes read from this page.`,
      "verification-needed":"Verification is still showing. Close this popup, complete it yourself, then read again.",
      empty:"The page reports no results. The reader has not called it broken.",
      catalogue:"These are Featured film cards, not torrent releases. Open a film's releases, then read that page.",
      unrecognized:"No readable torrent rows found. Check that this is a results page.",
      "wrong-site":"Open an HTTPS UIndex page first."};
    status.textContent = labels[value.state] || "The page could not be read.";
  }
  sample.replaceChildren();
  for (const row of value.rows.slice(0,5)) { const li=document.createElement("li");li.textContent=row.name;sample.append(li); }
  save.disabled=false;
  chrome.runtime.sendMessage({type:'KODI_IMPORT',value}).then(reply=>{
    if(reply?.imported)bridgeStatus.textContent=`Sent ${reply.count} unique hashes to Kodi. No JSON download needed.`;
    else if(reply?.error)bridgeStatus.textContent='Kodi could not import this scan. Your scan is still available to save.';
  }).catch(()=>{});
}
async function activeTab() {
  const [tab] = await chrome.tabs.query({active:true,currentWindow:true});
  if (!tab || new URL(tab.url || "about:blank").origin !== "https://uindex.org") throw new Error("Open a page on https://uindex.org in this tab first.");
  return tab;
}
read.addEventListener("click", async () => {
  snapshot = null;
  sample.replaceChildren();
  save.disabled = true;
  read.disabled = true;
  scan.disabled = true;
  status.textContent = "Reading visible torrent metadata…";
  try {
    const tab = await activeTab();
    const results = await chrome.scripting.executeScript({ target: { tabId: tab.id }, files: ["reader-core.js"] });
    const value = results[0]?.result;
    if (!value || !Array.isArray(value.rows)) throw new Error("The reader returned no usable result.");
    display(value);
  } catch (error) {
    status.textContent = error.message || "The page could not be read.";
  } finally {
    read.disabled = false;
    scan.disabled = false;
  }
});
function send(type) {
  if (activeJob) {
    const id=activeJob.id;
    chrome.tabs.sendMessage(activeJob.tabId,{type,jobId:id}).then(reply=>{
      if(type==='UINDEX_PING'&&activeJob?.id===id&&reply?.progress){const p=reply.progress;status.textContent=`Reading page ${p.last_page}…\n${p.pages_read}/${p.page_cap} pages; ${p.count} unique hashes; ${p.duplicates_removed} duplicates removed.`;}
    }).catch(()=>{});
  }
}
stop.addEventListener("click",()=>{status.textContent="Stopping…";send("UINDEX_STOP");});
window.addEventListener("pagehide",()=>send("UINDEX_STOP"));
scan.addEventListener("click",async()=>{
  const options={mode:mode.value,pageLimit:Number(pageLimit.value)};
  if(options.mode==='count'&&(!Number.isInteger(options.pageLimit)||options.pageLimit<1||options.pageLimit>100)){status.textContent="Enter a whole number from 1 to 100.";return;}
  snapshot=null;save.disabled=true;sample.replaceChildren();read.disabled=true;scan.disabled=true;
  mode.disabled=true;pageLimit.disabled=true;
  status.textContent="Starting scan. Keep this popup open…";
  let heartbeat=null;
  try {
    const tab=await activeTab();
    await chrome.scripting.executeScript({target:{tabId:tab.id},files:["reader-core.js","lease.js"]});
    activeJob={tabId:tab.id,id:crypto.randomUUID()};
    await chrome.scripting.executeScript({target:{tabId:tab.id},func:config=>{globalThis.UIndexReaderScanRequest=config;},args:[{jobId:activeJob.id,...options}]});
    heartbeat=setInterval(()=>send("UINDEX_PING"),500);stop.disabled=false;
    const results=await chrome.scripting.executeScript({target:{tabId:tab.id},files:["pagination.js"]});
    const value=results[0]?.result;
    if(!value||!Array.isArray(value.rows))throw new Error("No usable scan result returned.");
    display(value);
  } catch(error) {status.textContent=error.message||"The scan could not finish.";}
  finally {if(heartbeat)clearInterval(heartbeat);activeJob=null;stop.disabled=true;read.disabled=false;scan.disabled=false;mode.disabled=false;pageLimit.disabled=mode.value==='all';}
});
save.addEventListener("click", () => {
  if (!snapshot) return;
  const blob = new Blob([JSON.stringify(snapshot, null, 2)], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "uindex-metadata-" + new Date().toISOString().replace(/[:.]/g, "-") + ".json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(url), 30000);
});

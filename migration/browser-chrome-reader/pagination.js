(async () => {
  "use strict";
  const reader=globalThis.UIndexPageReader,request=globalThis.UIndexReaderScanRequest;
  if(!reader||!reader.approved(location.href)||!request?.jobId)throw new Error("Start from the extension on UIndex.");
  if(globalThis.UIndexReaderJob?.running)throw new Error("A scan is already running.");
  const explicit=request.mode!==undefined;
  if(explicit&&location.pathname!=="/search.php")throw new Error("Open a UIndex search or All torrents page before starting a scan.");
  if(explicit&&!['count','all'].includes(request.mode))throw new Error("Unknown scan mode.");
  const mode=explicit?request.mode:'count';
  const limit=explicit?(mode==='all'?100:request.pageLimit):5;
  if(!Number.isInteger(limit)||limit<1||limit>100)throw new Error("Choose 1 to 100 pages.");
  const timeLimit=explicit?Math.min(900000,Math.max(20000,limit*10000)):20000;
  const startPage=reader.position(location.href);
  const job={id:request.jobId,controller:new AbortController(),stopped:false,running:true,ping:Date.now()};
  globalThis.UIndexReaderJob=job;
  const began=Date.now(),deadline=began+timeLimit,visited=new Set(),fingerprints=new Set(),best=new Map(),pages=[];
  let reason="no-next-page",requests=0,valid=0,next=null,current=location.href,retryAfter=0,pageTimer=null;
  const timer=setInterval(()=>{if(Date.now()>=deadline||Date.now()-job.ping>2000){job.stopReason=Date.now()>=deadline?"time-limit":"popup-closed";job.controller.abort();}},100);
  function guard(){if(Date.now()-job.ping>2000){job.stopReason="popup-closed";job.controller.abort();}if(job.stopped||job.controller.signal.aborted)throw new Error("stopped");if(Date.now()>=deadline){job.stopReason="time-limit";job.controller.abort();throw new Error("deadline");}}
  async function pause(ms){const end=Date.now()+ms;while(Date.now()<end){guard();await new Promise(r=>setTimeout(r,Math.min(100,end-Date.now())));}}
  try {
    let root=document;
    for(let n=0;n<limit;n++){
      guard();if(visited.has(current)){reason="repeated-page";break;}visited.add(current);
      const value=reader.read(root,current);next=value.next_url;
      const fingerprint=value.rows.map(r=>r.torrent_hash).sort().join(","),repeated=value.rows.length>0&&fingerprints.has(fingerprint);
      if(value.rows.length)fingerprints.add(fingerprint);
      const before=best.size;valid+=value.valid_rows||0;
      for(const row of value.rows){const prior=best.get(row.torrent_hash);if(!prior||(row.seeders??-1)>(prior.seeders??-1))best.set(row.torrent_hash,row);}
      pages.push({number:reader.position(current),source_path:new URL(current).pathname,state:value.state,valid_rows:value.valid_rows,unique_on_page:value.count,new_unique:best.size-before,row_limit_reached:value.row_limit_reached,checked_at:value.checked_at});
      job.progress={pages_read:pages.length,page_cap:limit,count:best.size,duplicates_removed:valid-best.size,last_page:reader.position(current)};
      if(value.state!=="readable"){reason=value.state;break;}
      if(repeated){reason="repeated-page";break;}
      if(!next){reason="no-next-page";break;}
      if(n===limit-1){reason=mode==='all'?"safety-cap":"page-cap";break;}
      if(!reader.approved(next)||reader.signature(next)!==reader.signature(location.href)){reason="unapproved-link";break;}
      await pause(2000);guard();requests++;
      pageTimer=setTimeout(()=>{job.stopReason="page-time-limit";job.controller.abort();},20000);
      const response=await fetch(next,{credentials:"same-origin",cache:"no-store",redirect:"error",signal:job.controller.signal});guard();
      if(response.status===403||response.status===429){reason=response.status===403?"verification-needed":"rate-limited";const h=response.headers.get("Retry-After")||"";retryAfter=/^\d+$/.test(h)?Math.min(86400,Number(h)):Math.max(0,Math.min(86400,Math.ceil((Date.parse(h)-Date.now())/1000)))||0;break;}
      if(!response.ok){reason="http-"+response.status;break;}
      const text=await response.text();guard();if(text.length>2*1024*1024){reason="response-too-large";break;}
      clearTimeout(pageTimer);pageTimer=null;
      const template=document.createElement("template");template.innerHTML=text;root=template.content;current=next;
    }
  }catch(error){reason=job.stopped?"stopped":job.stopReason||(job.controller.signal.aborted?"stopped":"request-failed");}
  finally{clearInterval(timer);if(pageTimer)clearTimeout(pageTimer);job.running=false;job.controller.abort();}
  const u=new URL(location.href);
  return {version:explicit?3:2,kind:"uindex-browser-scan",mode,requested_pages:mode==='count'?limit:null,start_page:startPage,end_page:pages.at(-1)?.number??null,time_limit_seconds:timeLimit/1000,request_cap:limit-1,source_origin:u.origin,source_path:u.pathname,query:{search:u.searchParams.get("search")||"",category:u.searchParams.get("c")||"0"},checked_at:new Date().toISOString(),started_at:new Date(began).toISOString(),state:best.size?"readable":reason,stop_reason:reason,retry_after_seconds:retryAfter,page_cap:limit,pages_read:pages.length,pages,requests,end_reached:reason==="no-next-page",complete:reason==="no-next-page"&&startPage===1,more_available:!!next,duplicates_removed:valid-best.size,count:best.size,rows:Array.from(best.values()),seconds:Math.round((Date.now()-began)/100)/10};
})();

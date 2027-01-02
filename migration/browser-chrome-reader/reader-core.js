(() => {
  "use strict";
  const pageKeys = ["p", "page", "offset", "start"];
  const clean = x => String(x || "").replace(/[\u0000-\u001f\u007f]/g, " ").trim().slice(0, 600);
  function approved(value) {
    try { const u = new URL(value); return u.origin === "https://uindex.org" && !u.username && !u.password &&
      !Array.from(u.searchParams.keys()).some(k => /token|pass|secret|key|cookie|auth/i.test(k)); } catch (_) { return false; }
  }
  function signature(value) {
    const u = new URL(value), p = new URLSearchParams(u.search);
    for (const k of pageKeys) p.delete(k);
    if (!p.get("c") || p.get("c") === "0") p.delete("c");
    if (!p.get("search")) p.delete("search");
    p.sort(); return u.origin + u.pathname + "?" + p;
  }
  function position(value) {
    const u = new URL(value);
    for (const k of pageKeys) if (/^\d+$/.test(u.searchParams.get(k) || "")) return Number(u.searchParams.get(k));
    return 1;
  }
  function nextLink(root, current) {
    if (new URL(current).pathname !== "/search.php") return null;
    const options = [];
    for (const a of root.querySelectorAll("a[href]")) {
      try {
        const u = new URL(a.getAttribute("href"), current);
        if (!approved(u.href) || signature(u.href) !== signature(current) || u.hash) continue;
        const explicit = (a.getAttribute("rel") || "").split(/\s+/).includes("next") || /^(next(?: page)?|[›»→])$/i.test(clean(a.textContent));
        let rank = Infinity;
        for (const k of pageKeys) {
          const value = u.searchParams.get(k);
          if (!/^\d+$/.test(value || "")) continue;
          const before = Number(new URL(current).searchParams.get(k) || ((k === "p" || k === "page") ? 1 : 0));
          if (Number(value) > before && Number.isSafeInteger(Number(value))) rank = Math.min(rank, Number(value));
        }
        if (Number.isFinite(rank) || (explicit && u.href !== current)) options.push({url:u.href,rank,explicit});
      } catch (_) { /* unrelated link */ }
    }
    options.sort((a,b) => Number(b.explicit) - Number(a.explicit) || a.rank - b.rank);
    return options[0]?.url || null;
  }
  function hash(value) {
    const d = value.replace(/^urn:btih:/i, "").toUpperCase();
    if (/^[A-F0-9]{40}$/.test(d)) return /^0+$/.test(d) ? "" : d.toLowerCase();
    if (!/^[A-Z2-7]{32}$/.test(d)) return "";
    let acc=0,bits=0,result="";
    for (const c of d) { acc=(acc<<5)|"ABCDEFGHIJKLMNOPQRSTUVWXYZ234567".indexOf(c); bits+=5;
      if(bits>=8){bits-=8;result+=((acc>>bits)&255).toString(16).padStart(2,"0");acc&=(1<<bits)-1;} }
    return /^0+$/.test(result) ? "" : result;
  }
  function read(root=document, url=location.href) {
    if (!approved(url)) return {state:"wrong-site",rows:[],count:0};
    const best=new Map(); let scanned=0,valid=0,limited=false;
    for (const tr of root.querySelectorAll("table tr")) {
      if(scanned>=2000){limited=true;break;} scanned++;
      const a=tr.querySelector("a.uk-link"),name=clean(a?.getAttribute("title")||a?.textContent);
      if(!name)continue;
      let digest="";
      for(const link of tr.querySelectorAll('a[href^="magnet:"]')) {
        try {for(const xt of new URL(link.getAttribute("href")).searchParams.getAll("xt")){if(/^urn:btih:/i.test(xt))digest=hash(xt);if(digest)break;}}catch(_){}
        if(digest)break;
      }
      if(!digest)continue;valid++;
      const peers=clean(tr.querySelector(".c-seed")?.textContent).replace(/,/g,"");
      const n=/^\d+$/.test(peers)?Number(peers):null,known=n!==null&&Number.isSafeInteger(n);
      const row={site:"uindex",name,torrent_hash:digest,seeders:known?n:null,seeders_known:known,size_text:clean(tr.querySelector(".c-size")?.textContent)};
      if(!best.has(digest)||(row.seeders??-1)>(best.get(digest).seeders??-1))best.set(digest,row);
    }
    const rows=Array.from(best.values()),text=(root.body?.innerText||root.innerText||root.textContent||"").slice(0,200000).toLowerCase(),title=root.title||root.querySelector("title")?.textContent||"";
    let state="unrecognized";
    if(rows.length)state="readable";
    else if(/just a moment|verify you are human|performing security verification|checking your browser/.test(text+" "+title.toLowerCase()))state="verification-needed";
    else if(/no results|no torrents found|nothing found/.test(text))state="empty";
    else if(root.querySelector("a.fm-card"))state="catalogue";
    return {version:2,state,source_origin:"https://uindex.org",source_path:new URL(url).pathname,checked_at:new Date().toISOString(),count:rows.length,rows,
      table_rows_scanned:scanned,valid_rows:valid,duplicates_removed:valid-rows.length,row_limit_reached:limited,next_url:nextLink(root,url)};
  }
  globalThis.UIndexPageReader={read,approved,signature,position};
  return read();
})();

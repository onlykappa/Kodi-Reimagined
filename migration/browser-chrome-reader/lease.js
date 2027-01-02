(() => {
  if (globalThis.UIndexReaderLeaseInstalled) return;
  globalThis.UIndexReaderLeaseInstalled = true;
  chrome.runtime.onMessage.addListener((message, sender, respond) => {
    if (sender.id !== chrome.runtime.id) return;
    const job = globalThis.UIndexReaderJob;
    if (!job || message.jobId !== job.id) return;
    if (message.type === "UINDEX_PING") job.ping = Date.now();
    else if (message.type === "UINDEX_STOP") { job.stopped = true; job.controller.abort(); }
    else return;
    respond({ok:true,progress:job.progress||null});
  });
})();

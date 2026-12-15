// Use the same authenticated read endpoint as the router's General Log page.
// Its nvram_dump wrapper contains unquoted raw text, not JSON. These delimiters
// match the native General Log page's response.slice(26, -4) decoding contract.
const MAX_BYTES = 8 * 1024 * 1024;
const PREFIX = '{\n"nvram_dump-syslog.log":';
const SUFFIX = '\n\n}\n';
const status = document.getElementById('status');
const download = document.getElementById('download');
const retry = document.getElementById('retry');
let objectURL;
let busy = false;

async function readPage(response) {
  const reader = response.body.getReader();
  const chunks = [];
  let size = 0;
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > MAX_BYTES) throw new Error('The router log page is too large to download safely.');
      chunks.push(value);
    }
  } finally {
    await reader.cancel().catch(() => {});
    reader.releaseLock();
  }
  return new Blob(chunks).text();
}

async function prepareDownload() {
  if (busy) return;
  busy = true;
  retry.hidden = true;
  download.hidden = true;
  status.textContent = 'Preparing your log download…';
  try {
    const response = await fetch('/appGet.cgi?hook=nvram_dump(%22syslog.log%22,%22syslog.sh%22)', {
      credentials: 'same-origin',
      cache: 'no-store',
      redirect: 'error',
      headers: { 'X-Requested-With': 'XMLHttpRequest' },
      referrer: new URL('/Main_LogStatus_Content.asp', window.location.href).href,
      signal: AbortSignal.timeout(15000),
    });
    if (!response.ok) throw new Error(`The router returned HTTP ${response.status}.`);
    const text = await readPage(response);
    if (!text.startsWith(PREFIX) || !text.endsWith(SUFFIX)) {
      throw new Error('Open General Log and sign in to the router, then retry.');
    }
    const blob = new Blob([text.slice(PREFIX.length, -SUFFIX.length)], {
      type: 'text/plain;charset=utf-8',
    });
    if (objectURL) URL.revokeObjectURL(objectURL);
    objectURL = URL.createObjectURL(blob);
    download.href = objectURL;
    download.hidden = false;
    status.textContent = `Your syslog.txt download is ready (${blob.size.toLocaleString()} bytes).`;
    download.click();
  } catch (error) {
    status.textContent = error.name === 'TimeoutError'
      ? 'The router took too long to respond. Retry or open General Log.'
      : error instanceof TypeError
        ? 'The router could not be reached. Open General Log, sign in if needed, then retry.'
        : error.message;
    retry.hidden = false;
  } finally {
    busy = false;
  }
}

retry.addEventListener('click', prepareDownload);
window.addEventListener('pagehide', () => {
  if (objectURL) URL.revokeObjectURL(objectURL);
});
prepareDownload();

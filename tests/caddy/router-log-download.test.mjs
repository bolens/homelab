import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { once } from 'node:events';
import { after, before, test } from 'node:test';
import { chromium } from '@playwright/test';

const root = new URL('../../stacks/caddy/router-log-download/', import.meta.url);
const log = 'Nov 4 router: café & <script>globalThis.executed = true</script>\nsecond line\n';
const fixture = `{\n"nvram_dump-syslog.log":${log}\n\n}\n`;
let browser;
let server;
let origin;
const attempts = new Map();

before(async () => {
  server = createServer(async (req, res) => {
    res.setHeader('Cache-Control', 'private, no-store');
    res.setHeader('Content-Security-Policy', "default-src 'none'; script-src 'self'; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'");
    if (req.url === '/native-log') {
      res.setHeader('Content-Type', 'text/html');
      return res.end('<form method="post" action="/syslog.txt"><button>Save</button></form>');
    }
    if (req.url === '/Main_LogStatus_Content.asp') {
      res.setHeader('Content-Type', 'text/html');
      return res.end('<textarea id="textarea"></textarea>');
    }
    if (req.url === '/appGet.cgi?hook=nvram_dump(%22syslog.log%22,%22syslog.sh%22)') {
      assert.equal(req.headers['x-requested-with'], 'XMLHttpRequest');
      assert.equal(req.headers.referer, `${origin}/Main_LogStatus_Content.asp`);
      const scenario = req.headers.cookie || '';
      attempts.set(scenario, (attempts.get(scenario) || 0) + 1);
      res.setHeader('Content-Type', 'text/html;charset=utf-8');
      if (scenario.includes('login')) return res.end('<form>Sign in to router</form>');
      if (scenario.includes('large')) return res.end('x'.repeat(8 * 1024 * 1024 + 1));
      if (scenario.includes('retry') && attempts.get(scenario) === 1) {
        res.statusCode = 503;
        return res.end('Unavailable');
      }
      return res.end(fixture);
    }
    const asset = req.url === '/syslog.txt' ? 'index.html'
      : req.url === '/__router_log_download.mjs' ? 'download.mjs' : null;
    if (!asset) {
      res.statusCode = 404;
      return res.end();
    }
    res.setHeader('Content-Type', asset.endsWith('.mjs') ? 'text/javascript' : 'text/html');
    res.end(await readFile(new URL(asset, root)));
  });
  server.listen(0, '127.0.0.1');
  await once(server, 'listening');
  origin = `http://127.0.0.1:${server.address().port}`;
  browser = await chromium.launch({ headless: true });
});

after(async () => {
  await browser?.close();
  if (server) await new Promise(resolve => server.close(resolve));
});

async function contextFor(t, scenario) {
  const context = await browser.newContext({ acceptDownloads: true });
  t.after(() => context.close());
  await context.addCookies([{ name: 'scenario', value: scenario, url: origin }]);
  const page = await context.newPage();
  const errors = [];
  page.on('pageerror', error => errors.push(error.message));
  t.after(() => assert.deepEqual(errors, []));
  return page;
}

test('downloads raw log text without interpreting markup or an empty page placeholder', async t => {
  const page = await contextFor(t, 'valid');
  const pending = page.waitForEvent('download');
  await page.goto(`${origin}/syslog.txt`);
  const download = await pending;
  assert.equal(download.suggestedFilename(), 'syslog.txt');
  assert.equal(await readFile(await download.path(), 'utf8'), log);
  assert.equal(await page.evaluate(() => globalThis.executed), undefined);
  assert.match(await page.getByRole('status').innerText(), /download is ready/);
});

test('native Save POST completes an authenticated log download', async t => {
  const page = await contextFor(t, 'post');
  const requests = [];
  page.on('request', req => requests.push([new URL(req.url()).pathname, req.method()]));
  await page.goto(`${origin}/native-log`);
  const pending = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Save', exact: true }).click();
  assert.equal(await readFile(await (await pending).path(), 'utf8'), log);
  assert.ok(requests.some(([path, method]) => path === '/syslog.txt' && method === 'POST'));
  assert.equal(attempts.get('scenario=post'), 1);
});

test('expired router login shows a recovery action without downloading a login page', async t => {
  const page = await contextFor(t, 'login');
  let downloads = 0;
  page.on('download', () => downloads++);
  await page.goto(`${origin}/syslog.txt`);
  await page.getByRole('button', { name: 'Retry', exact: true }).waitFor();
  assert.match(await page.getByRole('status').innerText(), /sign in to the router/);
  assert.equal(downloads, 0);
  assert.equal(await page.locator('#download').isVisible(), false);
});

test('failed reads can be retried once through the visible control', async t => {
  const page = await contextFor(t, 'retry');
  await page.goto(`${origin}/syslog.txt`);
  await page.getByRole('button', { name: 'Retry', exact: true }).waitFor();
  assert.match(await page.getByRole('status').innerText(), /HTTP 503/);
  const pending = page.waitForEvent('download');
  await page.getByRole('button', { name: 'Retry', exact: true }).click();
  assert.equal(await readFile(await (await pending).path(), 'utf8'), log);
  assert.equal(attempts.get('scenario=retry'), 2);
});

test('oversized responses are refused without downloading partial data', async t => {
  const page = await contextFor(t, 'large');
  let downloads = 0;
  page.on('download', () => downloads++);
  await page.goto(`${origin}/syslog.txt`);
  await page.getByRole('button', { name: 'Retry', exact: true }).waitFor();
  assert.match(await page.getByRole('status').innerText(), /too large/);
  assert.equal(downloads, 0);
});

import assert from 'node:assert/strict';
import { spawnSync } from 'node:child_process';
import { chmodSync, existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, statSync, symlinkSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { dirname, join, relative } from 'node:path';
import test from 'node:test';

const script = new URL('../../stacks/caddy/sync-snippets.sh', import.meta.url).pathname;
const files = folder => readdirSync(folder, { recursive: true, withFileTypes: true }).filter(entry => !entry.isDirectory()).map(entry => relative(folder, join(entry.parentPath, entry.name))).sort();

function setup(t) {
  const stacks = mkdtempSync(join(tmpdir(), 'caddy-snippets-'));
  t.after(() => rmSync(stacks, { recursive: true, force: true }));
  const put = (name, text = name) => { mkdirSync(dirname(join(stacks, name)), { recursive: true }); writeFileSync(join(stacks, name), text); };
  for (const name of ['one/caddy_snippet.conf', 'two/caddy_snippet.conf', 'caddy/router-log-download.caddy', 'caddy/router-log-download/index.html', 'caddy/router-log-download/download.mjs',
    'one/stack.env', 'one/.env', 'one/config.yml', 'one/deep/caddy_snippet.conf', 'caddy/stack.env', 'caddy/Caddyfile', 'caddy/.panels/live', 'caddy/router-log-download/notes.txt', 'loose.env']) put(name);
  const runWith = (env, ...args) => spawnSync(script, args, { encoding: 'utf8', env: { PATH: process.env.PATH, CADDY_STACKS_DIR: stacks, CADDY_EXTRA_FOLDERS: '.panels .site', ...env } });
  const run = (...args) => runWith({}, ...args);
  return { stacks, copy: join(stacks, 'caddy/.snippets'), put, run, runWith };
}
const allowed = ['caddy/router-log-download.caddy', 'caddy/router-log-download/download.mjs', 'caddy/router-log-download/index.html', 'one/caddy_snippet.conf', 'two/caddy_snippet.conf'];

test('copies only the imports, never a secret, and stays the same on a second run', t => {
  const { stacks, copy, run } = setup(t);
  chmodSync(join(stacks, 'one/caddy_snippet.conf'), 0o600);
  for (let turn = 0; turn < 2; turn++) {
    const result = run();
    assert.equal(result.status, 0, result.stderr);
    assert.deepEqual(files(copy), allowed);
  }
  assert.equal(statSync(join(copy, 'one/caddy_snippet.conf')).mode & 0o777, 0o600);
  assert.equal(statSync(copy).mode & 0o777, 0o700);
  assert.equal(run('--check').status, 0);
});

test('follows edits and removals, and says when the copy is old', t => {
  const { stacks, copy, put, run } = setup(t);
  assert.equal(run('--check').status, 1);
  run();
  put('one/caddy_snippet.conf', 'a longer, newer text'); rmSync(join(stacks, 'two'), { recursive: true });
  assert.equal(run('--check').status, 1);
  assert.equal(run().status, 0);
  assert.equal(readFileSync(join(copy, 'one/caddy_snippet.conf'), 'utf8'), 'a longer, newer text');
  assert.deepEqual(files(copy), allowed.filter(name => !name.startsWith('two/')));
});

test('keeps the folders that Compose mounts over it', t => {
  const { copy, run } = setup(t);
  run();
  writeFileSync(join(copy, 'caddy/.panels/mounted'), 'as if mounted');
  assert.equal(run().status, 0);
  assert.ok(existsSync(join(copy, 'caddy/.panels/mounted')) && existsSync(join(copy, 'caddy/.site')));
});

test('keeps the sites written straight into the copy, until their stack has a snippet', t => {
  const { copy, put, runWith } = setup(t);
  const run = (...args) => runWith({ CADDY_DIRECT_SITES: 'direct other-site' }, ...args);
  for (const name of ['direct', 'other-site', 'stale']) put(`caddy/.snippets/${name}/caddy_snippet.conf`, 'written here');
  assert.equal(run().status, 0);
  assert.deepEqual(files(copy), [...allowed, 'direct/caddy_snippet.conf', 'other-site/caddy_snippet.conf'].sort());
  assert.equal(readFileSync(join(copy, 'direct/caddy_snippet.conf'), 'utf8'), 'written here');
  assert.equal(run('--check').status, 0);
  put('direct/caddy_snippet.conf', 'from the stack, and longer');
  assert.equal(run('--check').status, 1);
  assert.equal(run().status, 0);
  assert.equal(readFileSync(join(copy, 'direct/caddy_snippet.conf'), 'utf8'), 'from the stack, and longer');
});

test('refuses a direct site name that is not a plain folder name', t => {
  const { copy, runWith } = setup(t);
  for (const name of ['../one', '/one', '.panels', 'one/*']) assert.equal(runWith({ CADDY_DIRECT_SITES: name }).status, 1, name);
  assert.ok(!existsSync(copy));
});

test('leaves out a link, and changes nothing when there is no snippet', t => {
  const { stacks, copy, run } = setup(t);
  mkdirSync(join(stacks, 'three')); symlinkSync('../one/stack.env', join(stacks, 'three/caddy_snippet.conf'));
  run();
  assert.deepEqual(files(copy), allowed);
  for (const name of ['one', 'two', 'three']) rmSync(join(stacks, name), { recursive: true });
  assert.equal(run().status, 1);
  assert.deepEqual(files(copy), allowed);
});

test('the example never mounts the stacks folder', () => {
  const compose = readFileSync(new URL('../../stacks/caddy/docker-compose.yml', import.meta.url), 'utf8');
  const mounts = [...compose.matchAll(/^ {6}- (\S+):\/etc\/caddy\S*$/gm)].map(match => match[1]);
  assert.deepEqual(mounts, ['./Caddyfile', './.snippets']);
});

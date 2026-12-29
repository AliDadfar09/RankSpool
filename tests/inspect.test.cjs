const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const { test } = require('node:test');
const vm = require('node:vm');
const source = readFileSync(join(__dirname, '..', 'rankspool/ui/inspect.js'), 'utf8');
const name = 'org/adapter-kit';
const commit = 'e'.repeat(40);
const sha = '0'.repeat(40);
const head = [
  { sha: commit, commit: { tree: { sha, url: 'https://ignored/' }, author: { email: 'private' } } },
];
const blob = (path, mode = '100644') => ({ path, mode, type: 'blob', url: 'https://ignored/' });
const data = { sha, truncated: false, tree: [blob('adapter_config.json'), blob('adapters.safetensors')] };
const plain = (value) => JSON.parse(JSON.stringify(value));

function mount(overrides = {}) {
  const calls = [];
  const queue = [];
  const storage = new Map();
  const window = {};
  vm.runInNewContext(source, {
    window,
    AbortController,
    TextDecoder,
    setTimeout,
    clearTimeout,
    localStorage: {
      getItem: (key) => storage.get(key),
      setItem: (key, value) => storage.set(key, value),
    },
    fetch: async (url, options) => {
      calls.push({ url, options });
      assert.ok(queue.length, 'Unexpected network request');
      const value = queue.shift();
      return value instanceof Response ? value : Response.json(value);
    },
    ...overrides,
  });
  return {
    storage,
    calls,
    queue,
    scan: (tree = data) => {
      queue.push(head, tree);
      return window.inspectRepo(name);
    },
    inspect: window.inspectRepo,
    offline: () => window.inspectRepo(name, true),
  };
}

test('pins public tree with anonymous metadata-only requests, then replays offline', async () => {
  const { scan, offline, calls, storage, inspect } = mount();
  const result = plain(await scan());
  assert.deepEqual(
    calls.map((c) => c.url),
    [
      'https://api.github.com/repos/' + name + '/commits?per_page=1',
      'https://api.github.com/repos/' + name + '/git/trees/' + sha + '?recursive=1',
    ],
  );
  for (const { options } of calls) {
    assert.equal(options.credentials, 'omit');
    assert.equal(options.redirect, 'error');
    assert.equal(options.referrerPolicy, 'no-referrer');
    assert.equal(options.cache, 'no-store');
    assert.deepEqual(plain(options.headers), { Accept: 'application/vnd.github+json' });
  }
  assert.equal(new Date(result.as_of).toISOString(), result.as_of);
  assert.deepEqual(result, {
    name,
    commit,
    as_of: result.as_of,
    cached: false,
    files: 2,
    config_only: 0,
    partial: false,
    candidates: [{ path: '.', format: 'MLX', evidence: ['adapter_config.json', 'adapters.safetensors'] }],
  });
  assert.deepEqual(
    [...storage.values()].map((s) => JSON.parse(s)),
    [result],
  );
  assert.deepEqual(plain(await offline()), { ...result, cached: true });
  await assert.rejects(inspect('org/another', true), /No saved scan/);
  assert.equal(calls.length, 2);
});

test('compares markers within regular-file directories only and handles split UTF-8', async () => {
  const { scan } = mount();
  const tree = [
    ...data.tree,
    blob('skill.json'),
    blob('demo/adapter_model.bin'),
    blob('demo/adapter_config.json', '100755'),
    blob('🐦/adapter_config.json'),
    blob('🐦/adapter_model.safetensors'),
    blob('a/adapters.safetensors'),
    blob('a/adapter_config.json', '120000'),
    blob('b/adapter_config.json'),
    blob('b/adapter_config.json'),
    blob('amb/adapters.safetensors'),
    blob('amb/adapter_model.bin'),
    blob('amb/adapter_config.json'),
    { type: 'tree' },
    { type: 'commit' },
    blob('other/skill.json'),
  ];
  const bytes = new TextEncoder().encode(JSON.stringify({ ...data, tree }));
  const split = bytes.indexOf(0xf0) + 1;
  const response = new Response(
    new ReadableStream({
      start(controller) {
        controller.enqueue(bytes.slice(0, split));
        controller.enqueue(bytes.slice(split));
        controller.close();
      },
    }),
  );
  const report = plain(await scan(response));
  assert.equal(report.files, 13);
  assert.equal(report.config_only, 1);
  assert.equal(report.partial, false);
  assert.deepEqual(
    report.candidates.map((row) => [row.path, row.format]),
    [
      ['.', 'RankSpool'],
      ['demo', 'PEFT'],
      ['🐦', 'PEFT'],
      ['a', 'Unclassified'],
      ['amb', 'Unclassified'],
    ],
  );
});

test('config-only directories do not clip candidates or block caching', async () => {
  const { scan, offline } = mount();
  const tree = [
    ...Array.from({ length: 150 }, (_, i) => blob('fixtures/' + i + '/adapter_config.json')),
    blob('fixtures/0/skill.json'),
    blob('fixtures/0/adapter_config.json'),
    blob('unrelated/skill.json'),
    blob('lone/adapter_model.bin'),
    ...data.tree,
  ];
  const report = plain(await scan({ ...data, tree }));
  assert.equal(report.partial, false);
  assert.equal(report.config_only, 150);
  assert.deepEqual(
    report.candidates.map((row) => row.format),
    ['MLX', 'Unclassified'],
  );
  assert.deepEqual(plain(await offline()), { ...report, cached: true });
});

test('partial or unsafe results never replace the previous complete scan', async () => {
  const { scan, offline } = mount();
  const saved = plain(await scan());
  const unsafe = ['../', './', '/root/', 'dup//', 'back\\', 'control\n/', 'rtl\u202e/', 'a'.repeat(2048)];
  const partial = await scan({ ...data, tree: unsafe.map((p) => blob(p + 'adapter_config.json')) });
  assert.equal(partial.files, 0);
  assert.equal(partial.partial, true);
  assert.equal((await scan({ ...data, truncated: true })).partial, true);
  const many = await scan({
    ...data,
    tree: [...Array.from({ length: 101 }, (_, i) => blob(i + '/adapter_model.bin')), ...data.tree],
  });
  assert.equal(many.partial, true);
  assert.equal(many.candidates.length, 100);
  assert.equal(many.candidates[0].format, 'MLX');
  assert.deepEqual(plain(await offline()), { ...saved, cached: true });
  await scan({ ...data, tree: [] });
  assert.equal((await offline()).files, 0);
});

test('invalid names, commit identifiers and tree responses fail closed', async () => {
  const { inspect, queue, calls, scan, storage } = mount();
  for (const bad of ['', null, 'a/.', 'a/..', 'a/b/c', 'x?a/b', 'a/b\n', 'a/b#ref', ['a/b']]) {
    await assert.rejects(inspect(bad), /owner\/name/);
  }
  assert.equal(calls.length, 0);
  for (const bad of [
    [],
    {},
    null,
    [{ sha: commit, commit: { tree: { sha: '../contents/' } } }],
    [{ sha: 'x' }],
  ]) {
    queue.push(bad);
    await assert.rejects(inspect(name), /identifier/);
  }
  for (const bad of [
    null,
    {},
    { ...data, sha: commit },
    { ...data, truncated: 0 },
    { ...data, tree: [null] },
    { ...data, tree: ['skill.json'] },
    { ...data, tree: [blob('bad', '100000')] },
  ]) {
    await assert.rejects(scan(bad), /tree/);
  }
  assert.equal(storage.size, 0);
});

test('validates cached provenance, paths and evidence and tolerates storage failures', async () => {
  const { scan, storage, offline } = mount();
  const saved = await scan();
  const key = [...storage.keys()][0];
  const row = saved.candidates[0];
  for (const change of [
    { name: 'other/repo' },
    { commit: 'bad' },
    { files: 1 },
    { config_only: undefined },
    { config_only: true },
    { config_only: -1 },
    { config_only: 1 },
    { candidates: [{ path: '.', format: 'Unclassified', evidence: ['adapter_config.json'] }] },
    { partial: true },
    { cached: true },
    { as_of: '2026-12-29' },
    { candidates: [null] },
    { candidates: [{ ...row, format: 'RankSpool' }] },
    { candidates: [{ ...row, path: '../etc' }] },
    { candidates: [{ ...row, evidence: ['unrelated'] }] },
  ]) {
    storage.set(key, JSON.stringify({ ...saved, ...change }));
    await assert.rejects(offline(), /No saved scan/);
  }
  storage.set(key, '{');
  await assert.rejects(offline(), /No saved scan/);
  const blocked = mount({ localStorage: null });
  assert.equal((await blocked.scan()).files, 2);
  await assert.rejects(blocked.offline(), /No saved scan/);
});

test('rejects HTTP, JSON and streaming size errors while preserving the cache', async () => {
  const { scan, inspect, offline, queue } = mount();
  const saved = plain(await scan());
  for (const status of [301, 403, 404, 409, 429, 500]) {
    await assert.rejects(scan(new Response('', { status })), /GitHub|public repository/);
  }
  await assert.rejects(scan(new Response('{')), /Unexpected/);
  const mb = 1024 * 1024;
  queue.push(new Response(new Uint8Array(4 * mb + 1)));
  await assert.rejects(inspect(name), /too large/);
  const stream = new ReadableStream({
    start(controller) {
      controller.enqueue(new Uint8Array(8 * mb));
      controller.enqueue(new Uint8Array(1));
      controller.close();
    },
  });
  await assert.rejects(scan(new Response(stream)), /too large/);
  assert.deepEqual(plain(await offline()), { ...saved, cached: true });
});

test('aborts a stalled request on timeout', async () => {
  const { inspect } = mount({
    setTimeout: (fn, ms) => {
      assert.equal(ms, 12000);
      return setTimeout(fn, 1);
    },
    fetch: async (_, { signal }) =>
      new Promise((_, reject) => {
        signal.addEventListener('abort', () => reject(signal.reason));
      }),
  });
  await assert.rejects(inspect(name), /timed out/);
});

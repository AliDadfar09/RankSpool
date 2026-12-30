// Dependency-free logic tests. A small DOM substitute exercises rendering and dispatch.
// These tests cannot verify WebKit layout, the native picker or OS permissions.
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const { test } = require('node:test');
const vm = require('node:vm');
const project = join(__dirname, '..');
const source = (name) => readFileSync(join(project, 'rankspool/ui', name), 'utf8');
const report = (name) => JSON.parse(readFileSync(join(project, 'results', name), 'utf8'));

function mount(postMessage) {
  const nodes = new Map();
  const node = (key) => {
    if (!nodes.has(key))
      nodes.set(key, {
        innerHTML: '',
        textContent: '',
        value: '',
        querySelector: (selector) => node(selector.slice(1)),
        options: [{ value: 'auto' }, { value: 'active' }],
        getContext: () => new Proxy({}, { get: () => () => {} }),
        focus() {
          this.focused = true;
        },
        showModal() {
          this.open = true;
        },
        close() {
          this.open = false;
        },
      });
    return nodes.get(key);
  };
  const local = new Map();
  const context = vm.createContext({
    document: { getElementById: node, querySelector: node, addEventListener() {} },
    window: {
      webkit: postMessage ? { messageHandlers: { studio: { postMessage } } } : null,
      addEventListener() {},
      scrollTo() {},
    },
    localStorage: { getItem: (key) => local.get(key), setItem: (k, v) => local.set(k, v) },
    clearTimeout() {},
    setTimeout() {},
    URLSearchParams,
  });
  const evaluate = (code) => vm.runInContext(code, context);
  for (const file of [
    'snapshot.js',
    'recordings.js',
    'inspect.js',
    'finder.js',
    'evaluation.js',
    'studio.js',
  ])
    evaluate(source(file));
  const click = (act, value = '') => evaluate(`act({dataset:${JSON.stringify({ act, value })}})`);
  return { node, click, evaluate, local };
}

test('discovery, topic counts, sorting, bookmarking, detail and offline preview', async () => {
  const { node, click, evaluate } = mount();
  assert.equal(node('count').textContent, '15 repositories');
  const topic = node('topics').innerHTML.match(/data-value="([^"]+)"/)[1];
  await click('topic', topic);
  assert.equal(
    parseInt(node('count').textContent),
    evaluate('rows().filter(r=>r.topics.includes(topic)).length'),
  );
  await click('topic', topic);
  node('sort').onchange({ target: { value: 'name' } });
  assert.match(node('grid').innerHTML, /data-value="aiming-lab\/MetaClaw"/);
  node('filter').oninput({ target: { value: 'huggingface/peft' } });
  assert.equal(node('count').textContent, '1 repository');
  await click('layout', 'list');
  assert.equal(node('grid').className, 'grid list');
  await click('detail', 'huggingface/peft');
  assert.equal(node('dialog').open, true);
  await click('save', 'huggingface/peft');
  assert.equal(node('dialog').open, false);
  await click('nav', 'saved');
  assert.equal(node('count').textContent, '1 repository');
  await click('save', 'huggingface/peft');
  assert.equal(node('count').textContent, '0 repositories');
  await click('nav', 'box');
  assert.match(node('page').innerHTML, /math-core@0.3.0/);
  await click('nav', 'lab');
  for (let i = 0; i < 4; i++) {
    await click('prompt', String(i));
    assert.ok(node('answers').innerHTML.includes(evaluate(`window.recordings[${i}].name`)));
  }
  await click('nav', 'road');
  assert.equal(node('page').innerHTML.match(/<details>/g).length, 10);
});

for (const collection of ['radar', 'saved']) {
  test(`${collection} clears both filters locally and hands the restored first five to Finder`, async () => {
    const requests = [];
    const { node, click, evaluate, local } = mount(async ({ action }) => {
      requests.push(action);
      return { result: {} };
    });
    await new Promise(setImmediate); // Let the initial cache and workspace checks finish.
    requests.length = 0;
    for (const name of evaluate('rows().slice(0, 7).map(r => r.name)')) await click('save', name);
    await click('nav', collection);
    await click('layout', 'list');
    node('sort').value = 'name';
    node('sort').onchange({ target: node('sort') });
    const original = node('grid').innerHTML;
    const saved = new Map(local);
    const names = Array.from(evaluate('rows().map(r => r.name)')).sort((a, b) => a.localeCompare(b));
    const topic = node('topics').innerHTML.match(/data-value="([^"]+)"/)[1];
    const input = node('filter');
    if (collection === 'radar') node('query').value = 'unsent GitHub query';

    assert.match(node('page').innerHTML, /data-act="clear-filters"/);
    assert.equal(node('clear-filters').hidden, true);
    await click('topic', topic);
    assert.equal(node('clear-filters').hidden, false);
    input.value = 'no-such-repository';
    input.oninput({ target: input });
    assert.equal(node('count').textContent, '0 repositories');
    assert.equal(node('to-finder').innerHTML, '');
    assert.equal(node('clear-filters').hidden, false);
    await click('clear-filters');
    assert.equal(input.value, '');
    assert.equal(input.focused, true);
    assert.doesNotMatch(node('topics').innerHTML, /aria-pressed="true"/);
    assert.equal(node('clear-filters').hidden, true);
    if (collection === 'radar') assert.equal(node('query').value, 'unsent GitHub query');
    assert.deepEqual(local, saved);
    assert.equal(node('sort').value, 'name');
    assert.equal(node('grid').className, 'grid list');
    assert.equal(node('grid').innerHTML, original);
    assert.match(node('to-finder').innerHTML, /Check first 5/);
    await click('find-filtered');
    const handoff = node('page').innerHTML.match(/<textarea[^>]*>([^<]*)<\/textarea>/)[1];
    assert.deepEqual(handoff.split('\n'), names.slice(0, 5));
    assert.deepEqual(requests, []);
  });
}

test('clear filters follows either filter independently and disappears after reset', async () => {
  const { node, click } = mount();
  const topic = node('topics').innerHTML.match(/data-value="([^"]+)"/)[1];
  await click('topic', topic);
  assert.equal(node('clear-filters').hidden, false);
  await click('clear-filters');
  assert.equal(node('clear-filters').hidden, true);
  node('filter').oninput({ target: { value: 'peft' } });
  assert.equal(node('clear-filters').hidden, false);
  node('filter').oninput({ target: { value: '  ' } });
  assert.equal(node('clear-filters').hidden, true);
});

test('external descriptions and topic labels render as text', () => {
  const { evaluate, node } = mount();
  evaluate(
    'data.items[0].description="<img src=bad onerror=bad>";data.items[0].topics=["<script>"];results()',
  );
  assert.doesNotMatch(node('grid').innerHTML, /<img|<script>/);
  assert.match(node('grid').innerHTML, /&lt;img/);
});

test('active selection overrides automatic mode and rollback clears old output', async () => {
  const calls = [];
  let active = true;
  const { node, click } = mount(async (request) => {
    calls.push(request);
    if (request.action === 'compare')
      return { result: { name: 'python@0.2.0', task: 'python', base: ['foo'], skill: ['bar'] } };
    if (request.action === 'rollback') active = false;
    return {
      result: {
        cpu: true,
        ready: true,
        entries: [{ key: 'python@0.2.0', installed: true }],
        history: active ? ['python@0.2.0'] : [],
      },
    };
  });
  await new Promise(setImmediate);
  await click('nav', 'box');
  assert.match(node('page').innerHTML, /Try prompt/);
  await click('try');
  await click('compare');
  assert.equal(calls.at(-1).mode, 'active');
  assert.match(node('answers').innerHTML, /python@0.2.0/);
  await click('nav', 'box');
  await click('rollback');
  await click('nav', 'lab');
  assert.doesNotMatch(node('answers').innerHTML, /python@0.2.0/);
});

test('chart rows reproduce all checked-in experiments', async () => {
  const { node, click, evaluate } = mount();
  const tasks = report('three-skills/test.json').tasks;
  const quant = report('quantized.json').tasks;
  const transfer = report('transfer.json').tasks.calendar;
  const expected = ['languages.json', 'automatic/final/summary.json'].map((name) => {
    const r = report(name).skills;
    return ['base', 'previous', 'upgraded', 'auto', 'checked'].map((key) => [r.correct[key], r.cases]);
  });
  expected.push(
    ['0,0,0', '1,1,1', 'proposal', 'resolved'].map((k) => [
      ['math', 'python', 'json'].reduce((n, t) => n + tasks[t][k].correct, 0),
      192,
    ]),
  );
  expected.push(
    ['base', 'calendar', 'support', 'both', 'rollback'].map((k) => [
      quant.calendar.scores[k].correct + quant.support.scores[k].correct,
      96,
    ]),
  );
  expected.push(
    ['base', 'direct', 'distilled', 'joint', 'rollback'].map((k) => [
      transfer[k].correct,
      transfer.cases,
    ]),
  );
  const fresh = report('transfer_v2.json').tasks.fresh;
  expected.push(
    ['base', 'direct', 'distilled', 'expanded', 'hybrid', 'rollback'].map((key) => [
      fresh[key].correct,
      fresh.cases,
    ]),
  );
  const json = report('calendar_json_cpu.json').results;
  expected.push(
    ['base', 'three_shot', 'adapter', 'rollback'].map((key) => [json[key].exact, json[key].cases]),
  );
  const mlx = report('native_calendar.json').results;
  expected.push(
    ['base', 'three_shot', 'adapter', 'rollback'].map((key) => [mlx[key].exact, mlx[key].cases]),
  );
  await click('nav', 'bars');
  assert.equal(evaluate('experiments.length'), expected.length);
  for (const [i, counts] of expected.entries()) {
    await click('bench', String(i));
    const values = Array.from(node('page').innerHTML.matchAll(/<code>(\d+)\/(\d+)<\/code>/g), (m) => [
      +m[1],
      +m[2],
    ]);
    assert.deepEqual(values, counts);
  }
});

test('repository inspection pins links and separates configuration files from weight pairs', async () => {
  const commit = 'b'.repeat(40);
  const name = 'huggingface/peft';
  const { node, click } = mount(async (req) => {
    if (req.action === 'state') return { result: {} };
    if (req.action === 'inspect-repo')
      return {
        result: {
          name,
          commit,
          files: 300,
          config_only: 140,
          cached: req.offline,
          as_of: '2026-12-29',
          partial: false,
          candidates: [
            {
              path: 'sample/unsafe <b>#?',
              format: 'PEFT',
              evidence: ['adapter_model.safetensors', 'adapter_config.json'],
            },
          ],
        },
      };
    throw Error('Unexpected request');
  });
  await click('detail', name);
  await click('inspect-repo', name);
  const html = node('inspection').innerHTML;
  assert.ok(html.includes(commit + '/sample/unsafe%20%3Cb%3E%23%3F'));
  assert.match(html, /140 folders with configuration only/);
  assert.doesNotMatch(html, /<b>/);
  assert.match(html, /1 possible adapter folder/);
  await click('inspect-cache', name);
  assert.match(node('inspection').innerHTML, /Cached/);
});

test('MLX calendar results are clearly separated from CPU and stale requests are discarded', async () => {
  let resolveCalendar;
  const { click, node } = mount(async (req) => {
    if (req.action === 'calendar')
      return new Promise((resolve) => {
        resolveCalendar = resolve;
      });
    if (req.action === 'state') return { result: { checkout: true, entries: [], ready: true } };
    throw Error('Unexpected request');
  });
  await new Promise(setImmediate);
  await click('nav', 'lab');
  await click('lab-tab', 'calendar');
  const action = click('calendar');
  node('calendar-input').oninput({ target: { value: 'Cancel the Monday meeting.' } });
  resolveCalendar({ result: { base: 'outdated', three_shot: 'wrong', adapter: null } });
  await action;
  assert.doesNotMatch(node('calendar-output').innerHTML, /outdated/);
  const updated = click('calendar');
  resolveCalendar({ result: { base: 'raw', three_shot: '<script>', adapter: 'adapted' } });
  await updated;
  assert.match(node('calendar-output').innerHTML, /Three examples/);
  assert.match(node('calendar-output').innerHTML, /adapted/);
  assert.doesNotMatch(node('calendar-output').innerHTML, /<script>/);
  await click('lab-tab', 'skills');
  assert.match(node('page').innerHTML, /Inspect route/);
});

test('local registry check and Apple silicon job controls use distinct actions', async () => {
  const { click, node } = mount(async (req) => {
    if (req.action === 'state') return { result: { checkout: true, entries: [], ready: true } };
    if (req.action === 'registry-check')
      return { result: { ok: true, checks: ['Signed upload', 'Withdrawal'] } };
    if (req.action === 'bench-status') return { result: { jobs: {}, available: ['calendar'] } };
    if (req.action === 'bench-start' && req.task === 'calendar')
      return {
        result: {
          jobs: {
            calendar: { running: true, can_stop: true, message: 'Training', folder: 'runs/example' },
          },
          available: ['calendar'],
        },
      };
    throw Error('Unexpected request');
  });
  await new Promise(setImmediate);
  await click('nav', 'box');
  await click('registry-check');
  assert.match(node('check-result').innerHTML, /Signed upload/);
  await click('nav', 'bars');
  await new Promise(setImmediate);
  assert.match(node('local-tests').innerHTML, /Train and test/);
  await click('bench-start', 'calendar');
  assert.match(node('local-tests').innerHTML, /Training/);
  assert.match(node('local-tests').innerHTML, /bench-stop/);
});

test('the calculation precedes both actual answers and flags output differences', async () => {
  const { click, node } = mount();
  await click('nav', 'lab');
  await click('prompt', '0');
  const html = node('answers').innerHTML;
  assert.ok(html.indexOf('Independent calculation') < html.indexOf('Original model'));
  assert.match(html, /Different output/);
  assert.match(html, /Token limit reached/);
});
test('roadmap separates measured stages from the ten phase estimates', async () => {
  const { click, node, evaluate } = mount();
  const run = report('native_calendar.json');
  const expected = [
    run.trial,
    run.training,
    ...['base', 'three_shot', 'attachment', 'adapter', 'rollback'].map((k) => run.results[k]),
  ].map((r) => r.seconds);
  await click('nav', 'road');
  assert.deepEqual(Array.from(evaluate('stages.map(([,seconds])=>seconds)')), expected);
  assert.match(node('page').innerHTML, /3m 33s/);
  await click('see-run');
  assert.match(node('page').innerHTML, /48 calendar requests on Metal/);
});

test('finder shows the two captured public trees without network access', async () => {
  const { node, click, evaluate } = mount();
  await click('nav', 'finder');
  assert.deepEqual(
    JSON.parse(evaluate('JSON.stringify(window.finderExamples)')),
    report('github-inspections.json'),
  );
  assert.match(node('finder-output').innerHTML, /1,128/);
  assert.match(node('finder-output').innerHTML, /127 configuration only/);
  assert.match(node('finder-output').innerHTML, /checkpoint-6000/);
  assert.match(node('finder-output').innerHTML, /Recorded example/);
  await click('nav', 'evaluate');
  assert.match(node('page').innerHTML, /Recorded example/);
});

test('finder checks only visible rows in order, uses cached mode and validates before any request', async () => {
  const seen = [];
  const { node, click, evaluate } = mount(async (req) => {
    if (req.action === 'inspect-repo') {
      seen.push(req);
      return { result: { ...report('github-inspections.json')[0], name: req.name, cached: req.offline } };
    }
    return { result: {} };
  });
  node('filter').oninput({ target: { value: 'huggingface/peft' } });
  await click('find-filtered');
  assert.equal(node('finder-output').innerHTML, '');
  assert.match(node('finder-status').textContent, /Load cached/);
  await click('finder-cache');
  assert.equal(seen.length, 1);
  assert.equal(seen[0].name, 'huggingface/peft');
  assert.equal(seen[0].offline, true);
  const setInput = (value) => node('finder-input').oninput({ target: { value } });
  for (const value of [
    '',
    'a/a\nb/b\nc/c\nd/d\ne/e\nf/f',
    'a/a\nwrong/path/tree',
    'https://github.com/example/..',
    'http://localhost/test',
    'https://github.com/evil/test?upload=1',
  ]) {
    setInput(value);
    await assert.rejects(() => click('finder-live'));
  }
  assert.equal(seen.length, 1);
  assert.equal(node('finder-output').innerHTML, '');
  await click('finder-examples');
  assert.match(node('finder-output').innerHTML, /Recorded example/);
  setInput('https://github.com/example/Repo.git\nexample/repo\nname/b');
  await click('finder-live');
  assert.deepEqual(
    seen.slice(1).map((r) => r.name),
    ['example/Repo', 'name/b'],
  );
  assert.ok(seen.slice(1).every((r) => !r.offline));
  assert.match(node('finder-output').innerHTML, /GitHub scans/);
  assert.equal(evaluate('current'), 'finder');
});

test('rate limiting stops subsequent projects and preserves completed findings', async () => {
  const checked = [];
  const { node, click } = mount(async (req) => {
    if (req.action !== 'inspect-repo') return { result: {} };
    checked.push(req.name);
    if (checked.length === 2) return { error: 'GitHub limited requests. Try again later.' };
    return { result: { ...report('github-inspections.json')[0], name: req.name } };
  });
  await click('nav', 'finder');
  node('finder-input').oninput({ target: { value: 'a/a\nb/b\nc/c' } });
  await click('finder-live');
  assert.deepEqual(checked, ['a/a', 'b/b']);
  assert.match(node('finder-output').innerHTML, /Skipped · c\/c/);
  assert.match(node('finder-output').innerHTML, /Incomplete/);
  assert.match(node('finder-output').innerHTML, /checkpoint-6000/);
});

test('cancelling a live finder queue waits for the active project', async () => {
  let finish;
  const { node, click } = mount(async (req) => {
    if (req.action !== 'inspect-repo') return { result: {} };
    return new Promise((resolve) => {
      finish = resolve;
    });
  });
  await click('nav', 'finder');
  const run = click('finder-live');
  await click('finder-stop');
  finish({ result: report('github-inspections.json')[0] });
  await run;
  assert.match(node('finder-output').innerHTML, /Skipped · huggingface\/peft/);
  assert.match(node('finder-output').innerHTML, /checkpoint-6000/);
});

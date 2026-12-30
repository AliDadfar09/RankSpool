const assert = require('node:assert/strict');
const { execFileSync } = require('node:child_process');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const { test } = require('node:test');
const vm = require('node:vm');
const root = join(__dirname, '..');
const read = (name) => readFileSync(join(root, name), 'utf8');
const source = read('rankspool/ui/evaluation.js');

function mount(call) {
  const window = {};
  vm.runInNewContext(source, { window });
  const nodes = new Map();
  function element() {
    return {
      value: '',
      html: '',
      focus() {},
      setAttribute(name, value) {
        this[name] = value;
      },
      set innerHTML(value) {
        this.html = value;
        if (this === page) nodes.clear();
        for (const [, id] of value.matchAll(/id="(eval-[a-z]+)"/g))
          nodes.set('#' + id, element());
      },
      get innerHTML() {
        return this.html;
      },
      querySelector(selector) {
        return nodes.get(selector);
      },
    };
  }
  const page = element();
  const render = () => window.renderEvaluation(page, call);
  const node = (id) => page.querySelector('#eval-' + id);
  const click = (id) => node(id).onclick();
  const paste = (text) => {
    node('cases').value = text;
    node('cases').oninput();
  };
  render();
  const decisions = () => node('decisions').innerHTML;
  const lines = () => Array.from(decisions().matchAll(/>L(\d+) · /g), (m) => Number(m[1]));
  return { page, render, node, click, paste, decisions, lines, output: () => node('results').innerHTML };
}

// Exercise the same Python worker as the signed desktop bridge, without weights.
function localRoutes(text) {
  const messages = text
    .trim()
    .split('\n')
    .map((row) =>
      JSON.stringify({
        action: 'route',
        prompt: JSON.parse(row).prompt,
      }),
    )
    .join('\n');
  const output = execFileSync('python3', ['-m', 'rankspool.desktop', join(root, 'runs')], {
    cwd: root,
    input: messages + '\n',
    encoding: 'utf8',
  });
  return output
    .trim()
    .split('\n')
    .map((line) => JSON.parse(line).result);
}

test('browser replay matches six current native routing decisions', async () => {
  const preview = mount(null);
  assert.match(preview.page.html, /Recorded example/);
  assert.doesNotMatch(preview.page.html, /<input|<textarea|data-act/);
  const actual = [];
  const app = mount(async () => actual.shift());
  app.click('sample');
  actual.push(...localRoutes(app.node('cases').value));
  assert.equal(actual.length, 6);
  await app.click('run');
  assert.match(app.output(), /5\/6 · 83.3%/);
  assert.match(app.output(), /False activations · 1\/2/);
  assert.match(app.output(), /Missed routes on lines 5/);
  assert.match(app.output(), /1 matched, 0 differed, 1 unchecked/);
  assert.equal(preview.output(), app.output());
  assert.equal(preview.decisions(), app.decisions());
});

test('Misses only filters the completed batch without rerouting or changing scores', async () => {
  let calls = 0;
  const routes = [];
  const app = mount(async () => routes[calls++]);
  app.click('sample');
  routes.push(...localRoutes(app.node('cases').value));
  await app.click('run');
  const summary = app.output();
  assert.match(summary, /5\/6 · 83.3%/);
  assert.match(summary, /False activations · 1\/2/);
  assert.match(summary, /Exact math · 1 matched, 0 differed, 1 unchecked/);
  for (const view of [app, mount(null)]) {
    assert.deepEqual(view.lines(), [1, 2, 3, 4, 5, 6]);
    view.click('misses');
    assert.deepEqual(view.lines(), [5]);
    assert.match(view.decisions(), /Is the JSON format useful/);
    assert.equal(view.node('misses')['aria-pressed'], 'true');
    assert.equal(view.node('count').textContent, 'Showing 1 of 6');
    assert.equal(view.output(), summary);
    view.click('misses');
    assert.equal(view.node('misses')['aria-pressed'], 'false');
    assert.deepEqual(view.lines(), [1, 2, 3, 4, 5, 6]);
    view.click('misses');
    view.render();
    assert.deepEqual(view.lines(), [1, 2, 3, 4, 5, 6]);
  }
  assert.equal(calls, 6);
});

test('a wrong math answer is not a routing miss and the empty filter is reversible', async () => {
  let calls = 0;
  const app = mount(async () => {
    calls++;
    return { task: 'math', reason: 'Arithmetic', exact: '3' };
  });
  app.paste('\n{"task":"math","prompt":"1+1","target":"2"}');
  await app.click('run');
  app.click('misses');
  assert.deepEqual(app.lines(), []);
  assert.match(app.decisions(), /No missed routes/);
  assert.match(app.output(), /1\/1 · 100.0%/);
  assert.match(app.output(), /1 differed, 0 unchecked. Mismatches on lines 2/);
  app.click('misses');
  assert.deepEqual(app.lines(), [2]);
  assert.equal(calls, 1);
});

test('the checked-in multilingual challenge reproduces its route scores', async () => {
  const text = read('examples/language_cases.jsonl');
  const { routes, languages } = JSON.parse(read('results/languages.json'));
  const actual = localRoutes(text);
  const app = mount(async () => actual.shift());
  app.paste(text);
  await app.click('run');
  const result = app.output();
  assert.equal(actual.length, 0);
  assert.ok(result.includes(routes.correct + '/' + routes.cases));
  assert.ok(result.includes('Missed routes on lines ' + routes.missed_rows.join(', ')));
  assert.ok(result.includes(routes.checked + ' matched, 0 differed, 9 unchecked'));
  assert.match(result, /False activations · 2\/40/);
  for (const [lang, scores] of Object.entries(languages))
    assert.ok(result.includes(lang + ' · ' + scores.correct + '/' + scores.cases));
  app.click('misses');
  assert.deepEqual(app.lines(), routes.missed_rows);
  assert.equal(app.output(), result);
});

test('validates every entry before routing, including duplicates and size limits', async () => {
  let count = 0;
  const app = mount(() => {
    count++;
  });
  const row = { task: 'math', prompt: 'Solve this' };
  for (const bad of [
    null,
    [],
    {},
    { task: 'json' },
    { prompt: 'test' },
    { ...row, language: 'en-us' },
    { ...row, target: 12 },
    { ...row, target: '0.4' },
    { ...row, task: 'unknown', target: 'x' },
    { ...row, task: 'toString' },
    { ...row, extra: 3 },
    { ...row, prompt: ' SOlVE   this ' },
    { ...row, prompt: ' '.repeat(10) },
    { ...row, prompt: 'a'.repeat(401) },
    { ...row, prompt: 'x\0' },
  ]) {
    app.paste(JSON.stringify(row) + '\n\n' + JSON.stringify(bad));
    await app.click('run');
    assert.match(app.node('status').textContent, /Line 3/);
  }
  app.paste('{bad}');
  await app.click('run');
  assert.match(app.node('status').textContent, /Line 1/);
  app.paste(
    Array.from({ length: 101 }, (_, i) => JSON.stringify({ ...row, prompt: String(i) })).join('\n'),
  );
  await app.click('run');
  assert.match(app.node('status').textContent, /Line 101/);
  assert.equal(count, 0);
  assert.equal(app.output(), '');
});

test('manual additions stay in memory, and clearing a draft drops its score', async () => {
  const app = mount(async () => ({ task: 'unknown', reason: 'Generic request', exact: null }));
  app.node('prompt').value = 'Is there a meeting?';
  app.node('prompt').oninput();
  app.click('add');
  assert.match(app.node('status').textContent, /choose/);
  app.node('task').value = 'unknown';
  app.node('task').onchange();
  app.click('add');
  const text = app.node('cases').value;
  assert.deepEqual(JSON.parse(text), { task: 'unknown', prompt: 'Is there a meeting?' });
  app.click('sample');
  assert.equal(app.node('cases').value, text);
  await app.click('run');
  app.render();
  assert.equal(app.node('cases').value, text);
  assert.match(app.output(), /1\/1 · 100.0%/);
  app.paste(text + '\n');
  assert.equal(app.output(), '');
  app.click('clear');
  app.render();
  assert.equal(app.node('cases').value, '');
  assert.equal(app.output(), '');
});

test('passes only the prompt sequentially and reports math errors independently', async () => {
  const rows = [
    { task: 'math', prompt: '9007199254740992 + 1', target: '9007199254740992' },
    { task: 'python', prompt: '<img onerror=bad>', target: 'throw Error("never run")' },
    { task: 'math', prompt: '6-6', target: '0' },
  ];
  const received = [];
  let busy = false;
  const app = mount(async (action, body) => {
    assert.equal(busy, false);
    busy = true;
    await new Promise(setImmediate);
    received.push([action, JSON.parse(JSON.stringify(body))]);
    busy = false;
    return {
      task: rows[received.length - 1].task,
      reason: '<script>',
      exact: ['9007199254740993', null, '0'][received.length - 1],
    };
  });
  app.paste(rows.map((row) => JSON.stringify(row)).join('\n'));
  await app.click('run');
  assert.deepEqual(
    received,
    rows.map(({ prompt }) => ['route', { prompt }]),
  );
  assert.match(app.output(), /3\/3 · 100.0%/);
  assert.match(app.output(), /1 matched, 1 differed, 0 unchecked. Mismatches on lines 1/);
  assert.doesNotMatch(app.decisions(), /<script>|<img|never run/);
  assert.match(app.decisions(), /&lt;img/);
  assert.match(app.output(), /No base model controls/);
});

test('abort and bridge errors never display incomplete scores', async () => {
  let calls = 0;
  const app = mount(async () => {
    calls++;
    if (calls > 1) throw Error('private text');
    return { task: 'math', reason: 'Arithmetic', exact: '18' };
  });
  app.click('sample');
  const pending = app.click('run');
  app.click('clear');
  await pending;
  assert.equal(calls, 1);
  assert.equal(app.output(), '');
  app.click('sample');
  await app.click('run');
  assert.match(app.node('status').textContent, /failed on line 1/);
  assert.doesNotMatch(app.node('status').textContent, /private text/);
  assert.equal(app.output(), '');
  assert.equal(app.node('run').disabled, false);
});

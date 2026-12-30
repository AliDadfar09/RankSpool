'use strict';

(() => {
  const labels = { math: 'Math', python: 'Python', json: 'JSON', unknown: 'Base model' };
  const isTask = (task) => typeof task === 'string' && Object.hasOwn(labels, task);
  const integer = (s) => typeof s === 'string' && /^[+-]?[0-9]{1,400}$/.test(s);
  const escape = (s) => s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  const keys = new Set(['prompt', 'task', 'language', 'target']);
  const sample = [
    { language: 'ar', task: 'math', prompt: 'كم يساوي ٨ + ١٠؟', target: '18' },
    { language: 'es', task: 'python', prompt: 'Escribe en Python solve(x) que devuelva 8*x + 5.' },
    { language: 'fr', task: 'json', prompt: 'Mets en JSON: 9 chaises' },
    { language: 'en', task: 'unknown', prompt: 'Explain how Python works.' },
    { language: 'en', task: 'unknown', prompt: 'Is the JSON format useful for 3 tables?' },
    { language: 'en', task: 'math', prompt: 'Subtract 3 from the product of 15 and 4.', target: '57' },
  ]
    .map((row) => JSON.stringify(row))
    .join('\n');
  // Recorded using Desktop.handle(). The browser preview can only replay this fixed set.
  const recorded = [
    { task: 'math', reason: 'Recognized arithmetic or a linear equation', exact: '18' },
    { task: 'python', reason: 'Explicit solve(x) request with an affine formula', exact: null },
    { task: 'json', reason: 'Explicit JSON request for one item and quantity', exact: null },
    { task: 'unknown', reason: 'The requested output is outside the three skills', exact: null },
    { task: 'json', reason: 'Item and quantity extraction', exact: null },
    { task: 'math', reason: 'Numeric calculation', exact: null },
  ];

  function parse(text) {
    if (text.length > 410000) throw Error('This batch is too large. Use up to 100 short requests.');
    const rows = [];
    const seen = new Map();
    for (const [i, line] of text.split(/\r\n?|\n/).entries()) {
      if (!line.trim()) continue;
      const fail = (message) => {
        throw Error('Line ' + (i + 1) + ' · ' + message);
      };
      if (rows.length >= 100) fail('Run up to 100 requests at a time.');
      if (line.length > 4096) fail('Use at most 4,096 characters per JSON line.');
      let row;
      try {
        row = JSON.parse(line);
      } catch {
        fail('Expected one valid JSON object.');
      }
      if (
        !row ||
        typeof row !== 'object' ||
        Array.isArray(row) ||
        Object.keys(row).some((key) => !keys.has(key))
      )
        fail('Use prompt and task, with optional language and target fields.');
      const { language, prompt, task, target } = row;
      if (!isTask(task)) fail('Choose math, python, json or unknown for task.');
      if (
        typeof prompt !== 'string' ||
        !prompt.trim() ||
        [...prompt].length > 400 ||
        /[\0\ud800-\udfff]/u.test(prompt)
      )
        fail('Provide a prompt with 1–400 characters.');
      if (language !== undefined && (typeof language !== 'string' || !/^[a-z]{2,3}$/.test(language)))
        fail('Use a two- or three-letter lowercase language code.');
      if (target !== undefined) {
        if (task === 'unknown' && target !== null)
          fail('Use null or omit the target for the base model.');
        if (task === 'math' && !integer(target))
          fail('Write the expected integer as a string, such as "18".');
        if (['json', 'python'].includes(task) && (typeof target !== 'string' || !target.trim()))
          fail('Write the reference as a string or omit it.');
      }
      const normalized = prompt.normalize('NFKC').trim().toLowerCase().replace(/\s+/g, ' ');
      if (seen.has(normalized)) fail('Duplicate of line ' + seen.get(normalized) + '.');
      seen.set(normalized, i + 1);
      rows.push({ ...row, line: i + 1 });
    }
    if (!rows.length) throw Error('Add a prompt or paste a set of labelled requests first.');
    return rows;
  }

  function results(output, rows) {
    const missed = rows.filter((r) => r.task !== r.route.task);
    const controls = rows.filter((r) => r.task === 'unknown');
    const falseActivations = controls.filter((r) => r.route.task !== 'unknown');
    const math = rows.filter((r) => r.task === 'math' && r.target !== undefined);
    const checked = math.filter((r) => r.route.exact !== null);
    const wrongMath = checked.filter((r) => BigInt(r.target) !== BigInt(r.route.exact));
    const correct = rows.length - missed.length;
    const lines = (group) => group.map((r) => r.line).join(', ');
    const languages = [...new Set(rows.map((r) => r.language).filter(Boolean))].sort();
    const byLanguage = languages
      .map((language) => {
        const group = rows.filter((r) => r.language === language);
        return `<span class="tag">${language} · ${group.filter((r) => r.task === r.route.task).length}/${group.length}</span>`;
      })
      .join('');
    const detail = (group) => group
      .map(({ line, task, prompt, route, target }) => {
        const ok = task === route.task;
        let check = '';
        if (task === 'math' && target !== undefined) {
          check =
            route.exact === null
              ? ' · No exact result'
              : BigInt(target) === BigInt(route.exact)
                ? ' · Exact match'
                : ' · Expected ' + target;
        }
        return `<div class="row">
        <code class="${ok ? 'good' : 'warn'}">L${line} · ${ok ? 'Match' : 'Miss'}</code>
        <div class="eval-prompt"><bdi>${escape(prompt)}</bdi>
          <small>${escape(route.reason)}${route.exact !== null ? ' · Exact ' + route.exact : ''}${check}</small></div>
        <small>Expected ${labels[task]}</small><span class="tag">${labels[route.task]}</span>
      </div>`;
      })
      .join('');
    output.innerHTML = `<section class="panel">
      <div class="between"><h2>Route accuracy</h2><strong class="eval-score">${correct}/${rows.length} · ${((100 * correct) / rows.length).toFixed(1)}%</strong></div>
      <div class="actions">${byLanguage}
        <span class="tag ${falseActivations.length ? 'warn' : ''}">${controls.length ? 'False activations · ' + falseActivations.length + '/' + controls.length : 'No base model controls'}</span>
      </div>
      ${missed.length ? '<p class="desc warn">Missed routes on lines ' + lines(missed) + '</p>' : ''}
      ${math.length ? `<p class="desc">Exact math · ${checked.length - wrongMath.length} matched, ${wrongMath.length} differed, ${math.length - checked.length} unchecked.${wrongMath.length ? ' Mismatches on lines ' + lines(wrongMath) + '.' : ''}</p>` : ''}
      <div class="line"></div>
      <div class="toolbar">
        <div class="actions"><h3>Decisions</h3><small id="eval-count" role="status"></small></div>
        <button type="button" id="eval-misses" aria-pressed="false" aria-controls="eval-decisions">Misses only</button>
      </div>
      <p class="desc">A false activation switches on a skill when the base model was expected. Exact math checks use a separate calculator.</p>
      <div id="eval-decisions"></div>
    </section>`;

    const toggle = output.querySelector('#eval-misses');
    const count = output.querySelector('#eval-count');
    const decisions = output.querySelector('#eval-decisions');
    function show(group) {
      count.textContent = `Showing ${group.length} of ${rows.length}`;
      decisions.innerHTML = detail(group) || '<p class="desc">No missed routes in this batch.</p>';
    }
    let missesOnly = false;
    show(rows);
    toggle.onclick = () => {
      missesOnly = !missesOnly;
      toggle.setAttribute('aria-pressed', String(missesOnly));
      toggle.className = missesOnly ? 'primary' : '';
      show(missesOnly ? missed : rows);
    };
  }

  // Preserve drafts within this window. Never put evaluation data in browser storage.
  let draft = '',
    manual = '',
    expected = '',
    completed = [];
  let generation = 0;
  window.renderEvaluation = (container, call) => {
    generation++;
    const heading = `<div class="lead"><h1>Routing evaluation</h1>
      <p class="desc">Check which skill RankSpool selects for each prompt. The test runs without a model and scores routing only.</p></div>`;
    if (!call) {
      const rows = parse(sample).map((row, i) => ({ ...row, route: recorded[i] }));
      container.innerHTML =
        heading +
        '<section class="panel"><h2>Recorded example</h2><p class="desc">Six sample requests from the local router. Open Studio.command on your Mac to test your own prompts.</p></section>' +
        '<div id="eval-results"></div>';
      results(container.querySelector('#eval-results'), rows);
      return;
    }

    container.innerHTML =
      heading +
      `
      <section class="panel">
        <div class="between"><h2>Labelled requests</h2><span class="tag">Local · Memory only</span></div>
        <div class="actions eval-add">
          <input id="eval-prompt" aria-label="Prompt" placeholder="Enter a prompt" autocomplete="off" spellcheck="false" dir="auto">
          <select id="eval-task" aria-label="Expected route">
            <option value="">Expected route</option>
            ${Object.entries(labels)
              .map(([key, label]) => `<option value="${key}">${label}</option>`)
              .join('')}
          </select>
          <button id="eval-add">Add prompt</button>
        </div>
        <label for="eval-cases">Or paste JSON Lines · up to 100 requests</label>
        <textarea id="eval-cases" rows="5" autocapitalize="off" autocorrect="off" autocomplete="off" spellcheck="false"
          placeholder='{"task":"math","prompt":"What is 9 + 5?","target":"14"}'></textarea>
        <p class="desc">Choose math, python or json. Use unknown to keep the base model. Language and target are optional. Only integer math targets are checked.</p>
        <div class="actions">
          <button id="eval-run" class="primary">Run evaluation</button>
          <button id="eval-sample">Load sample</button>
          <button id="eval-clear" class="ghost">Clear</button>
        </div>
        <small id="eval-status" role="status"></small>
      </section>
      <div id="eval-results"></div>`;
    const node = (key) => container.querySelector('#eval-' + key);
    const query = node('prompt'),
      task = node('task'),
      cases = node('cases'),
      output = node('results'),
      status = node('status'),
      add = node('add'),
      load = node('sample'),
      run = node('run');
    query.value = manual;
    task.value = expected;
    cases.value = draft;
    if (completed.length) results(output, completed);
    function message(text, error = false) {
      status.className = error ? 'warn' : '';
      status.textContent = text;
    }
    function busy(active) {
      for (const field of [query, task, cases, add, run]) field.disabled = active;
      load.hidden = !!(draft.trim() || manual.trim());
      load.disabled = active;
    }
    function edit() {
      draft = cases.value;
      manual = query.value;
      expected = task.value;
      completed = [];
      output.innerHTML = '';
      message('');
      busy(false);
    }
    busy(false);
    query.oninput = task.onchange = cases.oninput = edit;
    load.onclick = () => {
      if (draft.trim() || manual.trim()) return;
      cases.value = sample;
      edit();
    };
    node('clear').onclick = () => {
      generation++;
      query.value = task.value = cases.value = '';
      edit();
      query.focus();
    };
    add.onclick = () => {
      if (!query.value.trim() || !task.value) {
        message('Enter a prompt and choose its expected route.', true);
        return;
      }
      const prefix = cases.value.trim() ? cases.value.trimEnd() + '\n' : '';
      const text = prefix + JSON.stringify({ task: task.value, prompt: query.value.trim() });
      try {
        const rows = parse(text);
        cases.value = text;
        query.value = task.value = '';
        edit();
        message('Added line ' + rows.at(-1).line + '.');
        query.focus();
      } catch (err) {
        message(err.message, true);
      }
    };
    run.onclick = async () => {
      if (run.disabled) return;
      if (query.value.trim()) {
        message('Add the pending prompt before running.', true);
        return;
      }
      let rows;
      try {
        rows = parse(cases.value);
      } catch (err) {
        message(err.message, true);
        return;
      }
      const id = ++generation;
      const active = () => id === generation && container.querySelector('#eval-cases') === cases;
      completed = [];
      output.innerHTML = '';
      busy(true);
      let line;
      try {
        for (const [i, row] of rows.entries()) {
          line = row.line;
          message(`Checking request ${i + 1} of ${rows.length}…`);
          const route = await call('route', { prompt: row.prompt });
          if (!active()) return;
          if (
            !isTask(route?.task) ||
            typeof route.reason !== 'string' ||
            (route.exact !== null && (route.task !== 'math' || !integer(route.exact)))
          )
            throw Error('Invalid route.');
          row.route = route;
        }
        completed = rows;
        results(output, rows);
        message('Finished ' + rows.length + (rows.length === 1 ? ' request.' : ' requests.'));
      } catch {
        if (active())
          message('The local router failed on line ' + line + '. Reopen Studio and retry.', true);
      } finally {
        if (active()) busy(false);
      }
    };
  };
})();

'use strict';
const $ = (id) => document.getElementById(id);
const page = $('page'),
  nav = document.querySelector('nav'),
  dialog = document.querySelector('dialog');
const native = window.webkit?.messageHandlers?.studio;
const esc = (value) =>
  String(value ?? '').replace(
    /[&<>"']/g,
    (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c],
  );
const paths = {
  radar:
    'M12 12l8-8M21.5 9a10 10 0 1 1-6.5-6.5M17.9 11A6 6 0 1 1 13 6.1M13 12a1 1 0 1 1-2 0 1 1 0 1 1 2 0',
  star: 'M12 2l3 6.6 7 .9-5.1 5 1.3 7L12 18l-6.2 3.5 1.3-7-5.1-5 7-.9Z',
  fork: 'M8 5a2 2 0 1 1-4 0 2 2 0 1 1 4 0M20 5a2 2 0 1 1-4 0 2 2 0 1 1 4 0M14 19a2 2 0 1 1-4 0 2 2 0 1 1 4 0M6 7v3q0 2 2 2h8q2 0 2-2V7M12 12v5',
  saved: 'M5 5q0-2 2-2h10q2 0 2 2v16l-7-5-7 5Z',
  lab: 'M9 3h6m-5 0v7L4 19q-1 2 2 2h12q3 0 2-2l-6-9V3M7 15h10',
  box: 'M12 2l9 5v10l-9 5-9-5V7ZM3 7l9 5 9-5M12 12v10M7 4.5l9.5 5.1',
  bars: 'M4 3v17h17M9 15V9m5 6V4m5 11v-4',
  finder: 'M3 3h8v8H3zM15 3h6v6h-6zM3 15h6v6H3zM19 16a3 3 0 1 1-6 0 3 3 0 1 1 6 0M18 18l4 4',
  evaluate: 'M9 3h6v4H9zM9 5H5v16h14V5h-4M8 14l3 3 5-6',
  road: 'M3 5h9v3H3zM8 11h10v3H8zM13 17h8v3h-8z',
  search: 'M17 10A7 7 0 1 1 3 10a7 7 0 1 1 14 0M15 15l6 6',
  next: 'M9 6l6 6-6 6',
  arrow: 'M4 12h16m-6-6 6 6-6 6',
  open: 'M10 5H5v14h14v-5M13 3h8v8M21 3 9 15',
  close: 'M6 6l12 12M6 18 18 6',
  grid: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  list: 'M4 5h16M4 12h16M4 19h16',
  refresh: 'M21 12a9 9 0 1 1-3-6.7L21 8m0-6v6h-6',
  folder: 'M3 5h7l2 3h9v12H3z',
  back: 'M3 10h12a5 5 0 1 1 0 10h-5M9 4l-6 6 6 6',
};
const icon = (key, fill = false) =>
  `<svg class="icon" aria-hidden="true" viewBox="0 0 24 24" stroke="currentColor" stroke-linejoin="round" stroke-linecap="round" stroke-width="1.7" fill="${fill ? 'currentColor' : 'none'}"><path d="${paths[key]}"/></svg>`;
const btn = (action, text, cls = '', value = '') =>
  `<button class="${cls}" data-act="${action}" data-value="${esc(value)}">${text}</button>`;
const head = (title, desc) => `<div class="lead"><h1>${title}</h1><p class="desc">${desc}</p></div>`;
const empty = (msg) => `<div class="empty panel">${esc(msg)}</div>`;
const pages = {
  radar: 'GitHub Radar',
  saved: 'Saved',
  finder: 'Adapter Finder',
  evaluate: 'Routing evaluation',
  lab: 'Playground',
  box: 'Packages',
  bars: 'Benchmarks',
  road: 'Roadmap',
};
const read = (key, fallback) => {
  try {
    return JSON.parse(localStorage.getItem('rankspool.' + key)) ?? fallback;
  } catch {
    return fallback;
  }
};
const persist = (key, value) => {
  try {
    localStorage.setItem('rankspool.' + key, JSON.stringify(value));
  } catch {
    notice('Storage unavailable. Changes will last until you close this window.');
  }
};
let current = 'radar',
  data = window.snapshot,
  favorites = read('saved', {}),
  layout = read('layout', 'grid');
let sort = 'stars',
  filter = '',
  topic = '',
  benchmark = 0,
  state = {},
  timer,
  poll,
  feed = [],
  offlineFeed = false;
let question = 'Solve 3x + 7 = 31',
  mode = 'auto',
  output = null;
function notice(msg) {
  clearTimeout(timer);
  $('notice').textContent = msg;
  $('notice').hidden = false;
  timer = setTimeout(() => {
    $('notice').hidden = true;
  }, 6500);
}
async function call(action, body = {}) {
  if (!native) throw Error('Open Studio.command on your Mac for the local engine.');
  const response = await native.postMessage({ action, ...body });
  if (response.error) throw Error(response.error);
  return response.result;
}
function sidebar() {
  const group = (name, keys) =>
    `<h2>${name}</h2>` +
    keys
      .map(
        (k) =>
          `<button data-act="nav" data-value="${k}" ${current === k ? 'aria-current="page"' : ''}>${icon(k)}${pages[k]}${k === 'saved' ? `<span class="count">${Object.keys(favorites).length}</span>` : ''}</button>`,
      )
      .join('');
  nav.innerHTML =
    group('Discover', ['radar', 'finder', 'saved']) +
    group('Workspace', ['lab', 'box', 'bars', 'evaluate']) +
    group('Project', ['road']);
  const groupName = ['radar', 'finder', 'saved'].includes(current)
    ? 'Discover'
    : current === 'road'
      ? 'Project'
      : 'Workspace';
  $('crumb').innerHTML = groupName + icon('next') + '<strong>' + pages[current] + '</strong>';
  $('meta').textContent = native ? 'Local workspace' : 'Browser preview';
  if (native) {
    $('status').textContent = state.ready
      ? 'Skills ready'
      : state.id
        ? 'Model connected'
        : 'Local engine';
    $('model').textContent = state.id ? state.model.split('/').pop() : 'Python · on device';
  }
}
function render() {
  sidebar();
  if (current === 'radar' || current === 'saved') discover();
  if (current === 'finder') finder.render();
  if (current === 'evaluate') window.renderEvaluation(page, native ? call : null);
  if (current === 'lab') playground();
  if (current === 'box') packages();
  if (current === 'bars') benchmarks();
  if (current === 'road') roadmap();
}
function go(key) {
  current = key;
  filter = '';
  topic = '';
  render();
  window.scrollTo(0, 0);
}

// An original wireframe spool, drawn once at display resolution.
function spool() {
  const canvas = $('spool');
  if (!canvas) return;
  const ctx = canvas.getContext('2d'),
    scale = Math.min(window.devicePixelRatio || 1, 2);
  const w = canvas.clientWidth,
    h = canvas.clientHeight;
  canvas.width = w * scale;
  canvas.height = h * scale;
  ctx.scale(scale, scale);
  const orange = (a) => 'rgba(255,136,71,' + a + ')';
  for (let x = 8; x < w; x += 19)
    for (let y = 9; y < h; y += 19) {
      ctx.fillStyle = orange((0.19 * x) / w);
      ctx.fillRect(x, y, 1.3, 1.3);
    }
  ctx.translate(w * 0.66, h * 0.47);
  ctx.rotate(-0.49);
  for (let i = 0; i < 68; i++) {
    let p = i / 67,
      x = (p - 0.5) * w * 0.75,
      r = (0.45 + 0.55 * Math.cos(Math.PI * p) ** 2) * h * 0.62;
    let y = 24 * Math.sin(p * Math.PI * 2);
    ctx.beginPath();
    ctx.ellipse(x, y, r * 0.46, r, 0.25 + 0.9 * p, 0, 2 * Math.PI);
    ctx.strokeStyle = orange(0.13 + 0.58 * p);
    ctx.lineWidth = i % 9 === 0 ? 1.45 : 0.8;
    ctx.stroke();
    if (i % 7 === 0) {
      ctx.fillStyle = '#ffc28a';
      ctx.beginPath();
      ctx.arc(
        x + r * 0.46 * Math.cos(0.25 + 0.9 * p),
        y + r * 0.46 * Math.sin(0.25 + 0.9 * p),
        1.8,
        0,
        Math.PI * 2,
      );
      ctx.fill();
    }
  }
}
const number = (n) => (n >= 1000 ? (n / 1000).toFixed(1).replace(/\.0$/, '') + 'k' : n.toLocaleString());
const date = (t) =>
  new Date(t.length === 10 ? t + 'T12:00:00' : t).toLocaleDateString('en-GB', {
    day: 'numeric',
    month: 'short',
    year: 'numeric',
  });
const stamp = (t) =>
  date(t) +
  (t.length === 10
    ? ''
    : ' · ' + new Date(t).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' }));
const rows = () => (current === 'saved' ? Object.values(favorites) : data.items);
const palette = ['#ff9966', '#94a5ff', '#78d6b5', '#db9bf3', '#67bdf8', '#edbd6b'];
function avatar(name) {
  let n = 0;
  for (const c of name) n = (n * 31 + c.charCodeAt(0)) % 997;
  return `<span class="avatar" style="--color:${palette[n % palette.length]}">${esc(name[0].toUpperCase())}</span>`;
}
function metrics(r) {
  const growth = Number.isInteger(r.delta)
    ? `<span class="${r.delta > 0 ? 'good' : ''}" title="Change since the preceding scan">${r.delta > 0 ? '+' : ''}${r.delta}</span>`
    : '';
  return `<div class="metrics"><span>${icon('star')}${number(r.stars)}</span>${growth}<span>${icon('fork')}${number(r.forks)}</span><span><i class="language"></i>${esc(r.language || 'Unknown')}</span></div>`;
}
function saveButton(r) {
  const on = !!favorites[r.name];
  return `<button class="ghost ${on ? 'selected' : ''}" aria-label="${on ? 'Unsave' : 'Save'} ${esc(r.name)}" aria-pressed="${on}" data-act="save" data-value="${esc(r.name)}">${icon('saved', on)}</button>`;
}
function card(r) {
  const [owner, name] = r.name.split('/');
  return `<article class="card">
    <div class="between"><div class="flex truncate">${avatar(owner)}
    <div class="truncate"><small class="truncate">${esc(owner)}</small>
      <h3>${btn('detail', esc(name), 'name truncate', r.name)}</h3></div>
    </div>${saveButton(r)}</div>
    <p class="desc">${esc(r.description || 'No description provided.')}</p>
    <div class="tags">${[r.license, ...r.topics.filter((t) => t !== 'python')]
      .filter(Boolean)
      .slice(0, 3)
      .map((t) => `<span class="tag">${esc(t)}</span>`)
      .join('')}</div>
    ${metrics(r)}</article>`;
}
function topics() {
  const counts = new Map();
  for (const r of rows()) {
    for (const tag of new Set(r.topics)) {
      if (tag.length <= 28) counts.set(tag, (counts.get(tag) || 0) + 1);
    }
  }
  const prominent = [...counts]
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
    .filter((t) => t[1] > 1 && t[1] < rows().length)
    .slice(0, 6);
  if (!prominent.some(([tag]) => tag === topic)) topic = '';
  $('topics').innerHTML = prominent.length
    ? '<span class="eyebrow">Top topics</span>' +
      prominent
        .map(
          ([tag, n]) =>
            `<button data-act="topic" aria-pressed="${tag === topic}" data-value="${esc(tag)}">${esc(tag)} <small>${n}</small></button>`,
        )
        .join('')
    : '';
}
function filteredRows() {
  const list = rows()
    .filter((r) => !topic || r.topics.includes(topic))
    .filter((r) =>
      [r.name, r.description, r.license, r.language, ...r.topics]
        .join(' ')
        .toLowerCase()
        .includes(filter.trim().toLowerCase()),
    );
  list.sort((a, b) =>
    sort === 'name' ? a.name.localeCompare(b.name) : (b[sort] ?? -Infinity) - (a[sort] ?? -Infinity),
  );
  return list;
}
function results() {
  const list = filteredRows();
  const filtering = Boolean(topic || filter.trim());
  $('clear-filters').hidden = !filtering;
  $('to-finder').innerHTML = list.length
    ? btn(
        'find-filtered',
        icon('finder') +
          (list.length === 1 ? ' Check adapter files' : ' Check first ' + Math.min(list.length, 5)),
        'ghost',
      )
    : '';
  $('count').textContent = list.length + ' ' + (list.length === 1 ? 'repository' : 'repositories');
  $('grid').className = 'grid ' + layout;
  $('grid').innerHTML =
    list.map(card).join('') ||
    empty(
      filtering
        ? 'No matches. Clear filters to see all repositories in this view.'
        : current === 'saved'
          ? 'Bookmark a project in GitHub Radar to keep it here.'
          : 'No repositories matched this search.',
    );
}
function discover() {
  const live = current === 'radar';
  let provenance = data.snapshot
    ? 'Featured snapshot · rounded counts'
    : data.partial
      ? 'Partial results'
      : data.cached
        ? 'Cached search'
        : 'GitHub search';
  page.innerHTML =
    (live
      ? `<section class="hero"><canvas aria-hidden="true" id="spool"></canvas>
    <h1>GitHub Radar</h1><p class="desc">Find public projects. Open a repository to check for adapters.</p>
    <form id="scan"><label class="search">${icon('search')}<input type="search" id="query" autocomplete="off" aria-label="GitHub repository query" required maxlength="200" value="${esc(data.query)}"></label>
    <button class="primary" type="submit" id="runscan">${icon('radar')} Scan GitHub</button></form>
    </section>`
      : head(
          'Saved repositories',
          'Your private shortlist. Bookmarking a project here leaves your GitHub account unchanged.',
        )) +
    `<div class="toolbar"><div><h2 id="count"></h2><small>${live ? provenance + ' · ' + stamp(data.as_of) : 'Stored on this device'}</small>
    ${live && data.previous ? `<small>Star changes since ${stamp(data.previous)}</small>` : ''}</div>
    <div class="actions"><label class="search">${icon('search')}<input type="search" id="filter" placeholder="Filter results" aria-label="Filter results" value="${esc(filter)}"></label>
    <select id="sort" aria-label="Sort by"><option value="stars">Most stars</option><option value="forks">Most forks</option><option value="name">Name</option>${rows().some((r) => r.delta != null) ? '<option value="delta">Star change</option>' : ''}</select>
    <div class="tabs">${['grid', 'list'].map((k) => `<button data-act="layout" data-value="${k}" aria-label="${k} view" aria-pressed="${layout === k}">${icon(k)}</button>`).join('')}</div></div></div>
    <div class="finder-row"><div id="topics" class="actions"></div>
    <button id="clear-filters" data-act="clear-filters" class="ghost" hidden>Clear filters</button>
    <div id="to-finder" class="actions"></div></div><div id="grid"></div>${
      live
        ? `<div class="between toolbar foot"><span>Scans request public metadata only. No repository code is downloaded.</span>
    ${btn('cache', 'Load cached search', 'ghost')}</div>`
        : ''
    }`;
  $('sort').value = sort;
  if (!$('sort').value) $('sort').value = sort = 'stars';
  $('sort').onchange = (e) => {
    sort = e.target.value;
    results();
  };
  $('filter').oninput = (e) => {
    filter = e.target.value;
    results();
  };
  if (live) {
    spool();
    $('scan').onsubmit = (e) => {
      e.preventDefault();
      scan(false);
    };
  }
  topics();
  results();
}
async function browserScan(query, offline) {
  const prev = read('search', null);
  if (offline) {
    if (prev?.query === query) return { ...prev, cached: true };
    if (query === window.snapshot.query) return window.snapshot;
    throw Error('This query is unavailable offline.');
  }
  const params = new URLSearchParams({
    q: query + ' is:public archived:false fork:false',
    sort: 'stars',
    per_page: 50,
  });
  const res = await fetch('https://api.github.com/search/repositories?' + params, {
    credentials: 'omit',
    signal: AbortSignal.timeout(12000),
  });
  if (!res.ok) throw Error('GitHub returned ' + res.status + '. Check the query or try again later.');
  const json = await res.json();
  const items = json.items
    .filter(
      (r) =>
        r.private === false &&
        (!r.visibility || r.visibility === 'public') &&
        !r.fork &&
        !r.archived &&
        /^[\w-]+\/[\w.-]+$/.test(r.full_name),
    )
    .map((r) => {
      let before = prev?.query === query ? prev.items.find((x) => x.name === r.full_name) : null;
      return {
        name: r.full_name,
        description: r.description,
        language: r.language,
        topics: r.topics || [],
        stars: r.stargazers_count,
        forks: r.forks_count,
        license: r.license?.spdx_id === 'NOASSERTION' ? null : r.license?.spdx_id,
        pushed: r.pushed_at,
        delta: before ? r.stargazers_count - before.stars : undefined,
      };
    });
  const report = {
    query,
    items,
    as_of: new Date().toISOString(),
    partial: json.incomplete_results,
    previous: prev?.query === query ? prev.as_of : null,
  };
  if (!report.partial) persist('search', report);
  return report;
}
let searchSequence = 0;
async function loadSearch(query, offline) {
  const result = native ? await call('discover', { query, offline }) : await browserScan(query, offline);
  if (!Array.isArray(result?.items) || result.query !== query)
    throw Error('Invalid repository search result.');
  return result;
}
async function restoreSearch() {
  const query = read('query', window.snapshot.query);
  if (typeof query !== 'string' || !query.trim() || query.length > 200) return;
  try {
    const saved = await loadSearch(query, true);
    if (
      searchSequence ||
      saved.snapshot ||
      current !== 'radar' ||
      filter ||
      topic ||
      dialog.open ||
      $('query').value !== window.snapshot.query ||
      document.activeElement === $('query')
    )
      return;
    data = saved;
    discover();
  } catch {
    // The featured snapshot remains usable after clearing local storage.
  }
}
async function scan(offline) {
  const query = $('query').value.trim().replace(/\s+/g, ' '),
    button = $('runscan');
  if (!query || button.disabled) return;
  const id = ++searchSequence;
  button.disabled = true;
  button.textContent = offline ? 'Loading…' : 'Scanning…';
  try {
    const result = await loadSearch(query, offline);
    if (id !== searchSequence) return;
    data = result;
    if (!data.partial && !data.snapshot) {
      persist('query', query);
      if (!offline && data.items.some((r) => favorites[r.name])) {
        for (const row of data.items) if (favorites[row.name]) favorites[row.name] = row;
        persist('saved', favorites);
      }
    }
    if (current !== 'radar') return;
    filter = '';
    topic = '';
    sort = 'stars';
    discover();
  } catch (err) {
    notice((err.message || 'Search failed').replace(/\.$/, '') + '. Displayed results are unchanged.');
  } finally {
    button.disabled = false;
    button.innerHTML = icon('radar') + ' Scan GitHub';
  }
}
function detail(r) {
  if (!r || !/^[\w-]+\/[\w.-]+$/.test(r.name)) return;
  dialog.innerHTML = `<div class="between"><div class="flex">${avatar(r.name)}<small>${esc(r.name.split('/')[0])}</small></div>
    <button class="ghost" data-act="close" aria-label="Close">${icon('close')}</button></div>
    <h2 id="title">${esc(r.name.split('/')[1])}</h2><p class="desc">${esc(r.description)}</p>${metrics(r)}
    <div class="between"><span class="muted">Repository license</span><code>${esc(r.license || 'Check repository')}</code></div>
    ${r.pushed ? `<div class="between"><span class="muted">Last push</span><span>${date(r.pushed)}</span></div>` : ''}
    <div class="tags">${r.topics.map((t) => `<span class="tag">${esc(t)}</span>`).join('')}</div>
    <section class="tree">
    <div class="between"><h3>Adapter files</h3><div class="actions">${btn('inspect-cache', 'Cached', 'ghost', r.name)}${btn('inspect-repo', icon('search') + ' Inspect files', '', r.name)}</div></div>
    <div id="inspection" aria-live="polite"><small>Check the default branch for RankSpool, MLX and PEFT files. Only names and metadata are read.</small></div>
    </section>
    <div class="line"></div><div class="actions">${btn('save', favorites[r.name] ? 'Remove from saved' : 'Save project', '', r.name)}
    <a class="primary button" href="https://github.com/${esc(r.name)}">Open on GitHub ${icon('open')}</a></div>`;
  dialog.showModal();
}
async function inspectFiles(name, offline) {
  const area = $('inspection');
  if (!area || area.busy) return;
  area.busy = true;
  area.innerHTML =
    '<small>' +
    (offline ? 'Looking for a saved inspection…' : 'Checking the latest commit and file list…') +
    '</small>';
  try {
    const report = native
      ? await call('inspect-repo', { name, offline })
      : await window.inspectRepo(name, offline);
    if (report.name !== name || !/^[a-f0-9]{40}$/.test(report.commit))
      throw Error('Unexpected repository or commit.');
    const url = 'https://github.com/' + name + '/tree/' + report.commit;
    const count = report.candidates.length;
    const items = report.candidates.map((c) => {
      const sub = c.path === '.' ? '' : '/' + c.path.split('/').map(encodeURIComponent).join('/');
      return `<div class="match"><span class="badge">${esc(c.format)}</span> <a href="${esc(url + sub)}">${c.path === '.' ? 'Repository root' : esc(c.path)} ${icon('open')}</a>
      <small>${c.evidence.map(esc).join(' · ')}</small></div>`;
    });
    area.innerHTML = `<small>${report.cached ? 'Cached · ' : ''}${date(report.as_of)} · ${report.files.toLocaleString()} files at <a href="${esc(url)}">${report.commit.slice(0, 8)}</a></small>
    ${report.partial ? '<strong class="warn">Partial scan · Some files may be missing. This result will not replace a saved scan.</strong>' : ''}
    ${report.config_only ? `<small>${report.config_only} folder${report.config_only === 1 ? '' : 's'} with configuration only, excluded below.</small>` : ''}
    ${
      count
        ? `<h3>${count} possible adapter folder${count === 1 ? '' : 's'}</h3><div class="matches">${items.join('')}</div>
      <small>Filenames alone cannot verify weights, license or compatibility. Nothing was downloaded or installed from these folders.</small>`
        : '<p>No recognized adapter weights found in these paths.</p>'
    }`;
  } catch (err) {
    area.innerHTML = `<small class="warn">${esc(err.message || 'Inspection failed.')}</small>`;
  } finally {
    area.busy = false;
  }
}

const preview = () => `<section class="panel"><h2>Recorded packages</h2>
    ${[...new Set(window.recordings.map((r) => r.name))].map((name) => `<div class="row">${icon('box')}<code>${esc(name)}</code><span class="tag">Qwen3 0.6B</span></div>`).join('')}
    <p class="foot">Open Studio.command to manage installations on this Mac.</p>
    ${btn('nav', 'Replay comparisons ' + icon('arrow'), '', 'lab')}</section>`;
let labTab = 'skills',
  calendarText = 'Move the Friday workout to 6 pm. Leave Tuesday alone.',
  calendarOutput,
  calendarBusy = false;
function labTabs() {
  if (!state.checkout) return '';
  return `<div class="toolbar"><div class="tabs">
    <button data-act="lab-tab" data-value="skills" aria-pressed="${labTab === 'skills'}">Local skills · CPU</button>
    <button data-act="lab-tab" data-value="calendar" aria-pressed="${labTab === 'calendar'}">Calendar JSON · 4B MLX</button>
  </div></div>`;
}
function calendarResults() {
  const output = $('calendar-output');
  if (!output || current !== 'lab' || labTab !== 'calendar') return;
  if (!calendarOutput) {
    output.innerHTML = calendarBusy ? '<small>Generating locally on the 4B model…</small>' : '';
    return;
  }
  const labels = {
    base: 'Original model',
    three_shot: 'Three examples',
    adapter: 'Calendar JSON adapter',
  };
  const panels = Object.entries(labels)
    .map(([key, label]) => {
      const raw = calendarOutput[key];
      if (raw == null) return '';
      return `<section class="panel"><h3>${label}</h3><pre dir="auto">${esc(raw) || '(empty response)'}</pre>
        ${key === 'three_shot' ? '<small class="good">Best in the recorded MLX test · 46/48</small>' : ''}</section>`;
    })
    .join('');
  output.innerHTML =
    `<div class="calendar-results">${panels}</div>` +
    (calendarOutput.adapter == null
      ? btn('nav', 'Train a JSON adapter in Benchmarks ' + icon('next'), '', 'bars')
      : '');
}
function playground() {
  if (!native) {
    output = output || window.recordings[0];
    page.innerHTML =
      head(
        'Playground',
        'Replay four recorded Qwen3 comparisons. Open Studio.command to test a new prompt.',
      ) +
      `<section class="panel"><div class="between"><h2>Recorded prompt</h2><span class="tag">CPU · Qwen3 0.6B</span></div>
       <div class="actions">${['Math', 'Python', 'JSON', 'Arabic'].map((t, i) => btn('prompt', t, output === window.recordings[i] ? 'primary' : '', i)).join('')}</div>
       <pre dir="auto">${esc(output.prompt)}</pre></section><div id="answers" aria-live="polite"></div>`;
    answers();
    return;
  }
  if (labTab === 'calendar' && state.checkout) {
    page.innerHTML =
      head('Playground', 'Compare the same calendar request with and without examples or training.') +
      labTabs() +
      `<section class="panel">
        <div class="between"><h2>Calendar request</h2><span class="badge">Qwen3 4B · 4-bit</span></div>
        <textarea dir="auto" id="calendar-input" aria-label="Calendar request" maxlength="400">${esc(calendarText)}</textarea>
        <div class="toolbar"><small>No calendar is connected. Requests stay on this Mac.</small>
        <button data-act="calendar" id="generate-calendar" class="primary" ${calendarBusy ? 'disabled' : ''}>${calendarBusy ? 'Generating…' : 'Compare calendar JSON ' + icon('arrow')}</button></div>
        <small>Uses the local 4B snapshot and the most recent completed JSON training run when available. Review the raw outputs before use.</small>
      </section><div id="calendar-output" aria-live="polite"></div>`;
    $('calendar-input').oninput = (e) => {
      calendarText = e.target.value;
      calendarOutput = null;
      calendarResults();
    };
    calendarResults();
    return;
  }
  const options = (state.entries || []).filter((r) => r.installed);
  page.innerHTML =
    head('Playground', 'Inspect a route or compare two answers to the same prompt.') +
    labTabs() +
    `<section class="panel">
      <div class="between"><h2>Test a prompt</h2><select id="mode" aria-label="Adapter selection">
        <option value="auto">Automatic skills</option>${state.history?.length ? '<option value="active">Active package</option>' : ''}
        ${options.map((r) => `<option>${esc(r.key)}</option>`).join('')}</select></div>
      <textarea dir="auto" aria-label="Prompt" id="prompt" maxlength="400">${esc(question)}</textarea>
      <div class="toolbar"><div class="actions">${['Math', 'Python', 'JSON', 'Arabic'].map((t, i) => btn('prompt', t, '', i)).join('')}</div>
      <div class="actions">${native ? btn('route', 'Inspect route') + btn('compare', 'Compare answers ' + icon('arrow'), 'primary') : ''}</div></div>
      <small>CPU generation uses unquantized Qwen3 and final-layer adapters. Checking the route alone needs no model.</small></section>
      <div aria-live="polite" id="answers"></div>`;
  if (![...$('mode').options].some((o) => o.value === mode)) {
    mode = 'auto';
    output = null;
  }
  $('mode').value = mode;
  $('mode').onchange = (e) => {
    mode = e.target.value;
    output = null;
    answers();
  };
  $('prompt').oninput = (e) => {
    question = e.target.value;
    output = null;
    answers();
  };
  answers();
}
function answers() {
  if (current !== 'lab' || labTab !== 'skills') return;
  if (!output) {
    $('answers').innerHTML =
      native && mode === 'auto' && !state.ready
        ? btn('nav', 'Prepare skills in Packages ' + icon('next'), '', 'box')
        : '';
    return;
  }
  const r = output;
  const result = (title, pair) => {
    const value = String(pair[0]).trim();
    const matches = value === String(r.exact);
    const grade =
      r.exact == null || pair[1]
        ? ''
        : matches
          ? '<small class="good">Matches calculation</small>'
          : /^[-+]?\d+(?:\.\d+)?$/.test(value)
            ? '<small class="warn">Different output · Check the calculation above</small>'
            : '';
    return `<section class="panel"><h3>${esc(title)}</h3><pre dir="auto">${esc(pair[0]) || '(empty response)'}</pre>${pair[1] ? '<small>Token limit reached</small>' : grade}</section>`;
  };
  $('answers').innerHTML =
    `<section class="panel"><div class="flex"><span class="badge">${esc(r.task === 'unknown' ? 'Base' : r.task)}</span>${esc(r.reason)}</div></section>` +
    (r.exact != null
      ? `<section class="panel"><div class="between"><h3>Independent calculation</h3><code class="good exact">${esc(r.exact)}</code></div><small>The arithmetic parser calculated this answer. Model outputs are shown separately.</small></section>`
      : '') +
    (r.base
      ? `<div class="cols">${result('Original model', r.base) + result(r.name, r.skill)}</div>`
      : '');
}
let registryCheck = '';
function packages() {
  const active = state.history?.at(-1);
  const line = (e) => `<div class="row">${icon('box')}<code>${esc(e.key)}</code>
     ${active === e.key ? '<span class="tag good">Active</span>' : ''}<div class="actions">
     ${e.installed ? (active === e.key ? (state.cpu ? btn('try', 'Try prompt') : '<small>Selected for MLX</small>') : btn('activate', 'Activate', '', e.key) + btn('remove', 'Unregister', 'ghost', e.key)) : btn('install', 'Install', '', e.path)}</div></div>`;
  page.innerHTML =
    head('Packages', 'Verify each adapter against the selected model before activation.') +
    (!native
      ? preview()
      : `${(state.warnings || []).map(empty).join('')}<section class="panel"><div class="between"><h2>Base model</h2>${btn('pick-model', icon('folder') + ' Choose folder')}</div>
      <p><code>${esc(state.model)}</code></p>
      <small>${state.id ? 'SHA-256 · ' + esc(state.id.slice(0, 24)) + '…' : 'Select an existing model directory.'}</small>
      <div class="line"></div>
      <div class="toolbar"><div><h3>Automatic skills</h3>
      <small id="progress">${state.ready ? 'Prepared locally · Separate from manual selection' : !state.checkout ? 'Requires a project checkout.' : !state.cpu ? 'Choose unquantized Qwen3 for CPU comparison.' : state.can_prepare ? 'Train and validate on Qwen3 0.6B. Allow several minutes.' : 'Choose the model used to train this run, or set a fresh RANKSPOOL_TRIO.'}</small></div>
      ${state.ready ? btn('nav', 'Open playground ' + icon('arrow'), 'primary', 'lab') : state.id && state.can_prepare && !state.training?.running ? btn('prepare', 'Prepare skills', 'primary') : ''}</div></section>
      <section class="panel"><div class="between"><h2>Local adapters</h2><div class="actions">
      ${active ? btn('rollback', icon('back') + ' Restore ' + esc(state.history.at(-2) || 'base')) : ''}
      ${state.id ? btn('pick-install', icon('folder') + ' Install from folder') : ''}</div></div>
      ${state.entries?.map(line).join('') || '<small>No matching packages. Choose a folder containing skill.json and the two adapter files.</small>'}
      <p class="foot">Rollback changes the selection for this model only. Unregistering retains the cached files.</p></section>
      <section class="panel"><div class="between"><h2>Signed registry</h2>
      ${state.registry ? `<div class="actions">${btn('registry', 'Refresh')}${btn('offline', 'Cached')}</div>` : ''}</div>
      ${
        state.registry
          ? feed
              .map(
                (e) =>
                  `<div class="row"><code>${esc(e.key)}</code><span class="tag">${esc(e.license)}</span><div class="actions">${e.model_id === state.id ? btn('fetch', 'Verify & install', '', e.key) : 'Different model'}</div></div>`,
              )
              .join('') ||
            '<small>Use Refresh to check the publisher signature and list available versions.</small>'
          : '<small>Set RANKSPOOL_FEED and RANKSPOOL_KEY before opening Studio to connect a trusted publisher. See docs/registry.md.</small>'
      }
      <div class="line"></div><div class="between"><div><h3>Test the local registry</h3>
      <small>Use a temporary key and sample package on this Mac. Your feed stays unchanged.</small></div>
      ${btn('registry-check', 'Run check')}</div><div id="check-result" role="status">${registryCheck}</div>
      </section>`);
  if (state.training) showProgress(state.training);
}
function showProgress(job) {
  if ($('progress')) $('progress').textContent = (job.failed ? 'Training stopped · ' : '') + job.message;
  clearTimeout(poll);
  if (job.running)
    poll = setTimeout(async () => {
      try {
        const next = await call('progress');
        if (next?.running) showProgress(next);
        else {
          state = await call('state');
          sidebar();
          if (current === 'box') packages();
          notice(state.ready ? 'Automatic skills are ready.' : 'Preparation stopped. Check Packages.');
        }
      } catch (err) {
        notice(err.message);
      }
    }, 4000);
}

// Recorded reports are distinct experiments. Keep every denominator on the chart.
const experiments = [
  {
    title: 'Four languages',
    model: 'Qwen3 0.6B · 56 skill prompts',
    n: 56,
    rows: [
      ['Base, labelled', 19],
      ['Prior, labelled', 28],
      ['New, labelled', 34],
      ['Automatic', 26],
      ['With math checks', 37],
    ],
    note: 'The updated router picked the right task on 81 of 96 prompts across Arabic, English, French and Spanish. The 40 unrelated prompts measured fallback only. The checker corrected 11 answers.',
  },
  {
    title: 'Automatic routing',
    model: 'Qwen3 0.6B · 96 skill prompts',
    n: 96,
    rows: [
      ['Base, labelled', 18],
      ['Prior, labelled', 42],
      ['New, labelled', 55],
      ['Automatic', 50],
      ['With math checks', 66],
    ],
    note: '120 of 128 routes were correct, including 32 control and fallback requests. The checker fixed 16 answers. Only the last bar includes its corrections.',
  },
  {
    title: 'Three skills',
    model: 'Qwen3 0.6B · 192 skill prompts',
    n: 192,
    rows: [
      ['Base', 54],
      ['All three', 151],
      ['First blend', 146],
      ['Checked plan', 161],
    ],
    note: 'The caller supplied task labels. On 24 additional controls the checked plan reproduced every base response.',
  },
  {
    title: '4B comparison',
    model: 'Qwen3 4B · 96 three-choice prompts',
    n: 96,
    rows: [
      ['Base', 43],
      ['Calendar', 59],
      ['Support', 51],
      ['Combined', 68],
      ['Restored', 43],
    ],
    note: 'The combination fixed 34 answers and broke nine. CPU scoring used calendar and support choices. The restored scores matched the base.',
  },
  {
    title: 'Transfer',
    model: 'Granite Docling text decoder · 48 three-choice prompts',
    n: 48,
    rows: [
      ['Base', 24],
      ['Direct training', 26],
      ['Qwen labels', 20],
      ['With support', 18],
      ['Restored', 24],
    ],
    note: 'Transferring calendar labels from Qwen underperformed both the original and direct training. Keep this candidate experimental.',
  },
  {
    title: 'Transfer · New set',
    model: 'Granite text decoder · 72 new calendar requests',
    n: 72,
    rows: [
      ['Original', 28],
      ['Direct training', 42],
      ['Teacher labels', 35],
      ['Expanded training', 49],
      ['Mixed training', 51],
      ['Restored', 28],
    ],
    note: 'The best run combined known labels with scores from Qwen. It gained two answers over expanded training and lost one on 24 unrelated support requests. These results are experimental.',
  },
  {
    title: '4B JSON · CPU',
    model: 'Qwen3 4B · 48 calendar requests',
    n: 48,
    rows: [
      ['Base', 40],
      ['Three examples', 46],
      ['Intent adapter', 23],
      ['Restored', 40],
    ],
    note: 'All 192 replies were valid JSON. The classification adapter turned all 16 moves into additions. Three examples corrected six mistakes. Rollback reproduced every original response.',
  },
  {
    title: '4B JSON · MLX',
    model: 'Qwen3 4B · 48 calendar requests on Metal',
    n: 48,
    rows: [
      ['Base', 38],
      ['Three examples', 46],
      ['JSON adapter', 38],
      ['Restored', 38],
    ],
    note: 'Three examples fixed eight cancellations with no new errors. The dedicated JSON adapter fixed one case and broke one. All 48 original responses returned byte for byte after rollback.',
  },
];
function benchmarks() {
  const b = experiments[benchmark];
  page.innerHTML =
    head('Benchmarks', 'Recorded local experiments. Compare configurations within each test set.') +
    `<div class="toolbar"><div class="tabs">${experiments.map((x, i) => `<button data-act="bench" data-value="${i}" aria-pressed="${benchmark === i}">${x.title}</button>`).join('')}</div></div>
    <section class="panel"><div class="between"><h2>${b.model}</h2><span class="eyebrow">Correct answers</span></div>
    ${b.rows.map(([name, value], i) => `<div class="chartrow"><span>${name}</span><div class="bar ${i === 0 ? 'base' : ''}"><b style="width:${(100 * value) / b.n}%"></b></div><code>${value}/${b.n}</code></div>`).join('')}
    <div class="line"></div><p class="desc">${b.note}</p></section>
    <small>These comparisons use fictional prompts. The results do not measure general model ability.</small>
    ${native && state.checkout ? '<section class="panel" id="local-tests"><h2>Apple silicon tests</h2><small>Checking for local packages…</small></section>' : ''}`;
  if (native && state.checkout) updateJobs();
}

let jobPoll,
  jobAction = false;
const jobs = {
  attach: [
    'Qwen3 0.6B · Calendar',
    'Load the CPU package in MLX, compare both tensors and restore the base.',
    'Check attachment',
  ],
  composed: [
    'Qwen3 4B · Combined skills',
    'Verify that MLX loads the combined calendar and support package.',
    'Check composition',
  ],
  calendar: [
    'Qwen3 4B · Calendar JSON',
    'Run a memory trial, train for 150 steps and generate 192 responses. Allow several minutes.',
    'Train and test',
  ],
};
async function updateJobs(action = 'bench-status', task) {
  clearTimeout(jobPoll);
  if (jobAction) return;
  jobAction = true;
  try {
    const status = await call(action, { task });
    const busy = Object.values(status.jobs).some((j) => j.running);
    if (current !== 'bars' || !$('local-tests')) return;
    $('local-tests').innerHTML =
      `<div class="between"><h2>Apple silicon tests</h2><span class="badge">MLX · Local</span></div>
    <p class="desc">Each run uses a separate store and leaves the selected model unchanged. Results stay under <code>runs/</code> if you close the window.</p>` +
      Object.entries(jobs)
        .map(([key, [title, description, label]]) => {
          const job = status.jobs[key];
          const results = job?.scores
            ? ['Base', 'Three examples', 'Adapter', 'Restored']
                .map((name, i) => `<span class="tag">${name} · ${job.scores[i]}/48</span>`)
                .join('')
            : '';
          const control = job?.can_stop
            ? btn('bench-stop', 'Stop')
            : !status.available.includes(key)
              ? '<small>CPU package needed</small>'
              : busy
                ? ''
                : btn('bench-start', label, '', key);
          return `<div class="row"><div class="test-name"><h3>${title}</h3><small>${description}</small></div><div class="actions">${control}</div>
      ${
        job
          ? `<div class="job"><span class="${job.running || job.failed ? 'warn' : 'good'}">${job.running ? 'Running' : job.failed ? 'Stopped' : 'Complete'}</span> · ${esc(job.message)}
      <div class="tags">${results}</div><small>${esc(job.folder)}</small></div>`
          : ''
      }</div>`;
        })
        .join('');
    if (busy) jobPoll = setTimeout(() => updateJobs(), 3000);
  } catch (err) {
    if ($('local-tests'))
      $('local-tests').innerHTML =
        `<small class="warn">${esc(err.message)}</small>${btn('bench-status', 'Refresh')}`;
  } finally {
    jobAction = false;
  }
}
const phases = [
  ['Project foundation', '1–2 days', 2, 'Done', 'CLI, model fingerprints and a disposable offline package demo.'],
  ['Package manager', '2–3 days', 3, 'Done', 'Versioned installation, integrity checks and rollback.'],
  [
    'Training & inference',
    '3–5 days',
    5,
    'Done',
    'Verified Qwen3 0.6B attachment on Metal. Trained a separate 4B calendar JSON adapter for 150 steps and verified all 24 tensors.',
  ],
  [
    'Benchmarking',
    '4–7 days',
    7,
    'Done',
    'CPU and MLX each generated 192 calendar responses. Three examples produced 46/48 correct answers on both. Each rollback restored every original response.',
  ],
  [
    'Composition',
    '1–2 weeks',
    14,
    'Done',
    'Combined updates were tested on both Qwen sizes. MLX loaded both tensors in the 4B combined package with zero change. The forward pass and rollback passed.',
  ],
  [
    'Automatic routing',
    '2–4 weeks',
    28,
    'Partial',
    'Four languages tested on synthetic prompts. Use Routing evaluation for independent requests you have permission to test. Real-world evaluation remains open.',
  ],
  [
    'Public release',
    '4–7 days',
    7,
    'Done',
    'Public beta 0.1.0rc1 shipped on 29 December. Linux and macOS checks passed. The source ZIP, Python wheel and offline Studio preview were downloaded and verified. The live demo is on GitHub Pages.',
  ],
  [
    'Package registry',
    '2–4 weeks',
    28,
    'Local',
    'Signed publication, caching and withdrawal work locally. A public registry has not been deployed.',
  ],
  [
    'Desktop interface',
    '2–3 weeks',
    21,
    'Local',
    'The Mac app runs from source. Adapter Finder checked 6,810 filenames in five projects and replayed the results offline. Next steps are a self-contained Mac installer and a Windows build. The browser demo works without an installer.',
  ],
  [
    'Cross-model transfer',
    '3–12+ months',
    90,
    'Research',
    'On 72 new requests, mixing Qwen scores with known labels scored 51/72 versus 49/72 with expanded direct training. One support answer was lost. The experiment stays separate from automatic routing.',
  ],
];
// Seconds in results/native_calendar.json. These are measured stages, not wall time.
const stages = [
  ['Trial', 1.703],
  ['Training', 68.487],
  ['Original', 34.511],
  ['Examples', 43.429],
  ['Load check', 0.717],
  ['Adapter', 33.4],
  ['Rollback', 30.734],
];
function runTimeline() {
  const total = stages.reduce((sum, [, s]) => sum + s, 0);
  const colors = ['#b5a9ed', '#ff935d', '#8f9caf', '#6cdcb1', '#d6c0de', '#72b0fc', '#eac173'];
  return `<section class="panel">
    <div class="between"><h2>4B calendar run</h2><code>${Math.floor(total / 60)}m ${Math.round(total % 60)}s</code></div>
    <div class="duration" aria-hidden="true">${stages.map(([label, sec], i) => `<span style="background:${colors[i]};width:${(100 * sec) / total}%" title="${label} · ${sec}s"></span>`).join('')}</div>
    <div class="legend">${stages.map(([label, sec], i) => `<small><i style="background:${colors[i]}"></i>${label} <strong>${sec.toFixed(1)}s</strong></small>`).join('')}</div>
    <div class="between"><small>Measured stages on an M2 Max · 2.65 GiB peak MLX allocation · Setup excluded</small>${btn('see-run', 'See scores ' + icon('next'), 'ghost')}</div>
  </section>`;
}
function roadmap() {
  page.innerHTML =
    head(
      'Roadmap',
      'Original work estimates for all ten phases. Expand a phase to see its evidence and remaining work.',
    ) +
    runTimeline() +
    `<section class="panel"><div class="between"><h2>Development timeline</h2><small>29 Dec 2026</small></div>
    ${phases
      .map(
        ([name, estimate, days, status, note], i) => `<details><summary class="phase">
    <small>${String(i + 1).padStart(2, '0')}</small><div><h3>${name}</h3><small class="${status === 'Done' ? 'good' : ''}">${status}</small></div>
    <div class="bar ${status === 'Done' ? 'done' : ''}"><b style="width:${Math.min(days / 28, 1) * 100}%"></b></div>
    <code>${estimate}</code></summary><p>${note}</p></details>`,
      )
      .join('')}</section>
    <small>Bars indicate the high end of each initial estimate, capped at four weeks. Work can overlap. These are not completion percentages.</small>`;
}
async function act(button) {
  const { act: key, value } = button.dataset;
  if (key === 'nav') {
    go(value);
    return;
  }
  if (key === 'find-filtered') {
    if (finder.replace(filteredRows())) go('finder');
    return;
  }
  if (key.startsWith('finder-')) return finder.action(key);
  if (key === 'see-run') {
    benchmark = experiments.length - 1;
    go('bars');
    return;
  }
  if (key === 'layout') {
    persist('layout', (layout = value));
    discover();
    return;
  }
  if (key === 'topic' || key === 'clear-filters') {
    if (key === 'clear-filters') {
      topic = '';
      filter = '';
      $('filter').value = '';
      $('filter').focus();
    } else {
      topic = topic === value ? '' : value;
    }
    topics();
    results();
    return;
  }
  if (key === 'try') {
    labTab = 'skills';
    mode = 'active';
    output = null;
    go('lab');
    return;
  }
  if (key === 'cache') {
    await scan(true);
    return;
  }
  if (key === 'close') {
    dialog.close();
    return;
  }
  if (key === 'detail') {
    detail(rows().find((r) => r.name === value));
    return;
  }
  if (key === 'inspect-repo' || key === 'inspect-cache')
    return inspectFiles(value, key === 'inspect-cache');
  if (key === 'bench-start' || key === 'bench-stop' || key === 'bench-status')
    return updateJobs(key, value);
  if (key === 'save') {
    const r = rows().find((r) => r.name === value);
    if (favorites[value]) delete favorites[value];
    else favorites[value] = r;
    persist('saved', favorites);
    dialog.close();
    sidebar();
    topics();
    results();
    return;
  }
  if (key === 'bench') {
    benchmark = Number(value);
    benchmarks();
    return;
  }
  if (key === 'lab-tab') {
    labTab = value;
    playground();
    return;
  }
  if (key === 'calendar') {
    if (calendarBusy) return;
    const prompt = calendarText;
    if (!prompt.trim()) return notice('Enter a calendar request first.');
    calendarBusy = true;
    calendarOutput = null;
    playground();
    try {
      const values = await call('calendar', { prompt });
      if (prompt === calendarText) calendarOutput = values;
    } finally {
      calendarBusy = false;
      if (current === 'lab' && labTab === 'calendar') playground();
    }
    return;
  }
  if (key === 'prompt') {
    if (!native) {
      output = window.recordings[value];
      playground();
      return;
    }
    question = [
      'Solve 3x + 7 = 31',
      'Write Python solve(x) for x times 3 plus 5.',
      'Change my order from 8 mugs to 4. Return item and qty as JSON.',
      'احسب ٧ + ٥',
    ][value];
    $('prompt').value = question;
    output = null;
    answers();
    return;
  }
  button.disabled = true;
  const old = button.innerHTML;
  button.textContent = key === 'compare' ? 'Generating…' : 'Working…';
  try {
    if (key === 'registry-check') {
      registryCheck = '';
      $('check-result').innerHTML = '';
      const checked = await call(key);
      if (checked.ok)
        registryCheck = `<div class="tags">${checked.checks.map((name) => `<span class="tag good">✓ ${esc(name)}</span>`).join('')}</div>`;
      if (current === 'box') $('check-result').innerHTML = registryCheck;
      return;
    }
    if (key === 'route' || key === 'compare') {
      const prompt = question,
        selection = mode;
      const answer = await call(key, { prompt, mode });
      if (prompt === question && mode === selection) {
        output = answer;
        answers();
      }
      return;
    }
    if (key === 'pick-model' || key === 'pick-install') {
      const path = await call('pick');
      if (!path) return;
      state = await call(key === 'pick-model' ? 'model' : 'install', { path });
    } else if (key === 'prepare') {
      state.training = await call('prepare');
    } else if (key === 'registry' || key === 'offline') {
      const offline = key === 'offline';
      feed = await call('registry', { offline });
      offlineFeed = offline;
      notice(feed.length + ' verified releases');
    } else {
      state = await call(key, { key: value, path: value, offline: offlineFeed });
    }
    if (!['registry', 'offline', 'prepare'].includes(key)) output = null;
    if (!state.history?.length && mode === 'active') mode = 'auto';
    if (current === 'box') packages();
    sidebar();
  } finally {
    button.disabled = false;
    button.innerHTML = old;
  }
}
document.addEventListener('click', (e) => {
  const button = e.target.closest('button[data-act]');
  if (button) act(button).catch((err) => notice(err.message));
});
const finder = window.createFinder({
  page,
  $,
  esc,
  head,
  btn,
  icon,
  stamp,
  notice,
  active: () => current === 'finder',
  fromRadar: () => data.items,
  fromSaved: () => Object.values(favorites),
  inspect: (name, offline) =>
    native ? call('inspect-repo', { name, offline }) : window.inspectRepo(name, offline),
});
window.addEventListener('resize', spool);
render();
restoreSearch();
if (native) {
  call('state')
    .then((value) => {
      state = value;
      sidebar();
      if (current === 'box' || current === 'lab' || current === 'bars') render();
    })
    .catch((err) => notice(err.message));
}

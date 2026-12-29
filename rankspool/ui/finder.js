'use strict';

// Captured public metadata only. Kept here so the preview works from file://.
window.finderExamples = [
  {
    files: 50,
    config_only: 0,
    candidates: [
      {
        path: 'qwen2.5-coder-0.5b-qlora/checkpoint-6000',
        format: 'PEFT',
        evidence: ['adapter_config.json', 'adapter_model.safetensors'],
      },
    ],
    partial: false,
    name: 'mamounyosef/commit-message-llm',
    commit: '3aaa58d3c4fe2544212ad8a7fd53e875ff34ad5c',
    as_of: '2026-12-29T04:53:56+00:00',
  },
  {
    files: 1078,
    config_only: 127,
    candidates: [],
    partial: false,
    name: 'huggingface/peft',
    commit: 'ffbece50fa9bb146853a28e92e5cc4cb9f4a31af',
    as_of: '2026-12-29T04:50:53+00:00',
  },
];

window.createFinder = ({
  page,
  $,
  esc,
  head,
  btn,
  icon,
  stamp,
  notice,
  active,
  fromRadar,
  fromSaved,
  inspect,
}) => {
  const starter = window.finderExamples;
  const lines = (repos) =>
    repos
      .slice(0, 5)
      .map((r) => r.name)
      .join('\n');
  let input = lines(starter);
  let last = { repositories: starter, errors: [], skipped: [], label: 'Recorded example' };
  let pending = false,
    running = false,
    stop = false,
    status = '',
    showJSON = false;
  const repo = /^[A-Za-z0-9-]{1,39}\/(?!\.{1,2}$)[A-Za-z0-9_.-]{1,100}$/;
  function parse(value) {
    const unique = new Map();
    for (const row of value.split(/\r?\n/)) {
      if (!row.trim()) continue;
      const name = row
        .trim()
        .replace(/^https:\/\/github\.com\//i, '')
        .replace(/\/$/, '')
        .replace(/\.git$/i, '');
      if (!repo.test(name))
        throw Error('Enter one public owner/repository or GitHub repository URL per line.');
      if (!unique.has(name.toLowerCase())) unique.set(name.toLowerCase(), name);
    }
    if (unique.size === 0 || unique.size > 5) throw Error('Enter one to five different repositories.');
    return [...unique.values()];
  }
  function replace(repos) {
    if (running) {
      notice('A scan is in progress. Stop it or wait for completion.');
      return false;
    }
    if (!repos.length) {
      notice('No projects to load. Save a project in GitHub Radar first.');
      return false;
    }
    input = lines(repos);
    pending = true;
    status = '';
    showJSON = false;
    return true;
  }
  function summarize() {
    const sets = last.repositories;
    const candidates = sets.flatMap((report) => report.candidates);
    const unmatched = candidates.filter((c) => c.format === 'Unclassified').length;
    const totals = {
      files: sets.reduce((sum, r) => sum + r.files, 0),
      layouts: candidates.length - unmatched,
      unclassified: unmatched,
      config_only: sets.reduce((sum, r) => sum + r.config_only, 0),
    };
    return {
      ...last,
      partial: running || !!last.errors.length || !!last.skipped.length || sets.some((r) => r.partial),
      totals,
    };
  }
  function item(report) {
    const base = 'https://github.com/' + report.name + '/tree/' + report.commit;
    const matches = report.candidates
      .map((c) => {
        const sub = c.path === '.' ? '' : '/' + c.path.split('/').map(encodeURIComponent).join('/');
        return `<div class="match"><span class="badge">${esc(c.format)}</span> <a href="${esc(base + sub)}">${esc(c.path === '.' ? 'Repository root' : c.path)} ${icon('open')}</a>
          <small>${c.evidence.map(esc).join(' · ')}</small></div>`;
      })
      .join('');
    return `<article class="panel repo-result">
      <div class="between"><h3>${esc(report.name)}</h3>
      <a class="revision" href="${esc(base)}">${report.commit.slice(0, 8)} ${icon('open')}</a></div>
      <small>${report.cached ? 'Cached · ' : ''}${stamp(report.as_of)} · ${report.files.toLocaleString()} files${report.config_only ? ' · ' + report.config_only + ' configuration only' : ''}</small>
      ${report.partial ? '<small class="warn">Partial inspection. Some files may be missing.</small>' : ''}
      ${matches ? `<div class="matches">${matches}</div>` : '<div class="empty-weights">No recognized adapter weights in the inspected paths.</div>'}
      </article>`;
  }
  function display() {
    if (!active()) return;
    if (pending) {
      $('finder-status').textContent =
        'Choose Scan projects for GitHub or Load cached for an offline check.';
      $('finder-output').innerHTML = '';
      return;
    }
    const summary = summarize(),
      t = summary.totals;
    const counter = (name, n) =>
      `<div><strong>${n.toLocaleString()}</strong><small>${name}</small></div>`;
    $('finder-status').textContent = status;
    $('finder-output').innerHTML = `
     <div class="between"><h2>${summary.label}${summary.partial && !running ? ' · Incomplete' : ''}</h2>
      ${running ? '' : btn('finder-json', showJSON ? 'Hide JSON' : 'View JSON', 'ghost')}</div>
     ${showJSON ? `<textarea aria-label="Inspection report JSON" readonly id="finder-json">${esc(JSON.stringify(summary, null, 2))}</textarea>` : ''}
     <div class="finder-counts">${counter('Projects inspected', summary.repositories.length)}${counter('Files checked', t.files)}${counter(t.layouts === 1 ? 'Matching layout' : 'Matching layouts', t.layouts)}${counter('Configuration only', t.config_only)}</div>
     ${t.unclassified ? `<p>${t.unclassified} folders have ambiguous or incomplete file sets.</p>` : ''}
     ${summary.errors.map((row) => `<div class="row"><strong>${esc(row.name)}</strong><small class="warn">${esc(row.error)}</small></div>`).join('')}
     ${summary.skipped.length ? `<small>Skipped · ${summary.skipped.map(esc).join(', ')}</small>` : ''}
     ${summary.repositories.map(item).join('')}
     <small>Each link opens the inspected commit. Filenames alone cannot verify the contents, license or model compatibility.</small>`;
  }
  function render() {
    if (!active()) return;
    page.innerHTML =
      head(
        'Adapter Finder',
        'Check up to five public GitHub projects for RankSpool, MLX and PEFT files.',
      ) +
      `<section class="panel">
      <div class="between"><h2>Repositories</h2><div class="actions">${running ? '' : btn('finder-examples', 'Examples', 'ghost') + btn('finder-radar', 'From Radar') + btn('finder-saved', icon('saved') + ' Saved')}</div></div>
      <textarea id="finder-input" aria-label="GitHub repositories" maxlength="1024" placeholder="owner/repository" spellcheck="false" ${running ? 'readonly' : ''}>${esc(input)}</textarea>
      <div class="between"><small>One name or URL per line. Scans read public metadata only.</small><div class="actions">
        ${running ? btn('finder-stop', 'Stop after current project') : btn('finder-cache', 'Load cached') + btn('finder-live', icon('finder') + ' Scan projects', 'primary')}</div></div>
      <div id="finder-status" role="status"></div>
      </section>
      <div id="finder-output"></div>`;
    $('finder-input').oninput = (event) => {
      input = event.target.value;
      if (!pending) {
        pending = true;
        display();
      }
    };
    display();
  }
  async function scan(offline) {
    const names = parse(input);
    pending = false;
    running = true;
    stop = false;
    showJSON = false;
    last = {
      repositories: [],
      errors: [],
      skipped: [],
      label: offline ? 'Cached scans' : 'GitHub scans',
    };
    render();
    try {
      for (const [index, name] of names.entries()) {
        if (stop) {
          last.skipped = names.slice(index);
          break;
        }
        status = `Checking ${index + 1} of ${names.length} · ${name}`;
        display();
        try {
          const r = await inspect(name, offline);
          if (r.name !== name || !/^[a-f0-9]{40}$/.test(r.commit) || !Array.isArray(r.candidates))
            throw Error('Invalid inspection result.');
          last.repositories.push(r);
        } catch (err) {
          const message = String(err.message || 'Inspection failed.');
          last.errors.push({ name, error: message });
          if (!offline && /^GitHub (limited|is unreachable|timed out)/.test(message)) stop = true;
        }
      }
    } finally {
      status = last.skipped.length
        ? 'Scan stopped. Remaining projects were skipped.'
        : last.errors.length
          ? 'Some projects could not be inspected. See details below.'
          : last.repositories.some((r) => r.partial)
            ? 'Finished with partial file lists.'
            : 'Scan complete.';
      running = false;
      render();
    }
  }
  async function action(key) {
    if (running) {
      if (key === 'finder-stop') {
        stop = true;
        status = 'Stopping after this project…';
        display();
      }
      return;
    }
    if (key === 'finder-examples') {
      replace(starter);
      pending = false;
      last = { repositories: starter, errors: [], skipped: [], label: 'Recorded example' };
    } else if (key === 'finder-radar') replace(fromRadar());
    else if (key === 'finder-saved') replace(fromSaved());
    else if (key === 'finder-json') {
      showJSON = !showJSON;
      display();
      if (showJSON) $('finder-json').select();
      return;
    } else if (key === 'finder-live' || key === 'finder-cache') return scan(key === 'finder-cache');
    render();
  }
  return { render, replace, action };
};

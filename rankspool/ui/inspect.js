'use strict';

// Browser counterpart of rankspool.inspection. Only anonymous commit and tree metadata.
(() => {
  const sha = (value) => typeof value === 'string' && /^[0-9a-f]{40}$/.test(value);
  const markers = new Set([
    'adapters.safetensors',
    'adapter_config.json',
    'adapter_model.bin',
    'adapter_model.safetensors',
    'skill.json',
  ]);
  const limit = 100;
  const maxEntries = 100000;
  const megabyte = 1024 * 1024;
  function safePath(path) {
    return (
      typeof path === 'string' &&
      path.length <= 4096 &&
      [...path].length <= 2048 &&
      !/[\\\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069\ud800-\udfff]/u.test(path) &&
      path.split('/').every((part) => part && part !== '.' && part !== '..')
    );
  }

  function candidate(path, names) {
    const mlx = names.has('adapters.safetensors');
    const peft = names.has('adapter_model.safetensors') || names.has('adapter_model.bin');
    if (!mlx && !peft) return null;
    let format = 'Unclassified';
    if (names.has('adapter_config.json') && mlx !== peft) {
      format = peft ? 'PEFT' : names.has('skill.json') ? 'RankSpool' : 'MLX';
    }
    return { path, format, evidence: [...names].sort() };
  }

  function analyze(data, treeId) {
    if (
      data?.sha !== treeId ||
      typeof data.truncated !== 'boolean' ||
      !Array.isArray(data.tree) ||
      data.tree.length > maxEntries
    ) {
      throw Error('Unexpected GitHub tree response.');
    }
    const groups = new Map();
    const files = new Set();
    let partial = data.truncated;
    for (const row of data.tree) {
      if (row?.type === 'tree' || row?.type === 'commit') continue;
      if (row?.type !== 'blob' || !['100644', '100755', '120000'].includes(row.mode)) {
        throw Error('Invalid GitHub tree entry.');
      }
      if (row.mode === '120000') continue;
      if (!safePath(row.path)) {
        partial = true;
        continue;
      }
      files.add(row.path);
      const i = row.path.lastIndexOf('/');
      const name = row.path.slice(i + 1);
      if (!markers.has(name)) continue;
      const parent = i === -1 ? '.' : row.path.slice(0, i);
      if (!groups.has(parent)) groups.set(parent, new Set());
      groups.get(parent).add(name);
    }
    const candidates = [];
    let configOnly = 0;
    for (const [path, names] of groups) {
      const item = candidate(path, names);
      if (item) candidates.push(item);
      else if (names.has('adapter_config.json')) configOnly++;
    }
    candidates.sort(
      (a, b) =>
        (a.format === 'Unclassified') - (b.format === 'Unclassified') || (a.path < b.path ? -1 : 1),
    );
    return {
      files: files.size,
      config_only: configOnly,
      partial: partial || candidates.length > limit,
      candidates: candidates.slice(0, limit),
    };
  }

  function cached(key, name) {
    try {
      const raw = localStorage.getItem(key);
      if (!raw || raw.length > 4 * megabyte) return null;
      const item = JSON.parse(raw);
      if (
        item?.name !== name ||
        Object.keys(item).length !== 8 ||
        !sha(item.commit) ||
        item.partial !== false ||
        item.cached !== false ||
        typeof item.as_of !== 'string' ||
        new Date(item.as_of).toISOString() !== item.as_of ||
        !Number.isInteger(item.files) ||
        item.files < 0 ||
        item.files > maxEntries ||
        !Number.isInteger(item.config_only) ||
        item.config_only < 0 ||
        item.config_only > item.files ||
        !Array.isArray(item.candidates) ||
        item.candidates.length > limit
      )
        return null;
      const seen = new Set();
      let count = item.config_only;
      for (const row of item.candidates) {
        const { path, format, evidence } = row;
        if (
          Object.keys(row).length !== 3 ||
          (path !== '.' && !safePath(path)) ||
          seen.has(path) ||
          !Array.isArray(evidence) ||
          !evidence.length ||
          evidence.length > markers.size ||
          !evidence.every((file) => markers.has(file))
        )
          return null;
        const expected = candidate(path, new Set(evidence));
        if (
          !expected ||
          expected.format !== format ||
          !evidence.every((file, i) => file === expected.evidence[i])
        )
          return null;
        seen.add(path);
        count += evidence.length;
      }
      return count <= item.files ? { ...item, cached: true } : null;
    } catch {
      return null;
    }
  }

  async function get(endpoint, maxBytes) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 12000);
    try {
      const response = await fetch('https://api.github.com/repos/' + endpoint, {
        headers: { Accept: 'application/vnd.github+json' },
        credentials: 'omit',
        redirect: 'error',
        referrerPolicy: 'no-referrer',
        cache: 'no-store',
        signal: controller.signal,
      });
      if (!response.ok) {
        if ([403, 429].includes(response.status))
          throw Error('GitHub limited requests. Try again later or use a saved scan.');
        if ([404, 409].includes(response.status))
          throw Error('No public repository tree found. Check the name and default branch.');
        throw Error('GitHub returned HTTP ' + response.status + '.');
      }
      // Bound decoded bytes even when Content-Length is missing or refers to compressed data.
      const reader = response.body.getReader();
      const decoder = new TextDecoder('utf-8', { fatal: true });
      let bytes = 0;
      let text = '';
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        bytes += value.byteLength;
        if (bytes > maxBytes) throw Error('GitHub response too large.');
        text += decoder.decode(value, { stream: true });
      }
      return JSON.parse(text + decoder.decode());
    } catch (error) {
      if (controller.signal.aborted) throw Error('GitHub timed out. Try again or use a saved scan.');
      if (error.name === 'SyntaxError') throw Error('Unexpected GitHub response.');
      if (error.name === 'TypeError')
        throw Error('GitHub is unreachable. Check your connection or use a saved scan.');
      throw error;
    } finally {
      clearTimeout(timeout);
      controller.abort();
    }
  }

  window.inspectRepo = async (name, offline = false) => {
    if (
      typeof name !== 'string' ||
      !/^[A-Za-z0-9-]{1,39}\/(?!\.{1,2}$)[A-Za-z0-9_.-]{1,100}$/.test(name)
    ) {
      throw Error('Enter a GitHub repository as owner/name.');
    }
    const key = 'rankspool.inspection.' + name;
    if (offline) {
      const saved = cached(key, name);
      if (!saved) throw Error('No saved scan for this repository. Run a live inspection first.');
      return saved;
    }
    // The commit list avoids fetching source patches along with the default branch tip.
    const head = await get(name + '/commits?per_page=1', 4 * megabyte);
    const commit = head?.[0]?.sha;
    const tree = head?.[0]?.commit?.tree?.sha;
    if (!Array.isArray(head) || !sha(commit) || !sha(tree))
      throw Error('Invalid GitHub commit or tree identifier.');
    const data = await get(name + '/git/trees/' + tree + '?recursive=1', 8 * megabyte);
    const report = {
      name,
      commit,
      as_of: new Date().toISOString(),
      cached: false,
      ...analyze(data, tree),
    };
    if (!report.partial) {
      try {
        localStorage.setItem(key, JSON.stringify(report));
      } catch {
        // Private browsing or a full storage quota should not prevent reading a live scan.
      }
    }
    return report;
  };
})();

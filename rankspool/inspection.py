"""Find possible adapter layouts from a public GitHub tree, without fetching blobs."""

import hashlib
import json
import re
from datetime import datetime, timezone
from http.client import HTTPException
from urllib.error import HTTPError
from urllib.request import HTTPRedirectHandler, Request, build_opener

from .discovery import LIMIT, NAME, _save

_SHA = re.compile(r"[0-9a-f]{40}")
_UNSAFE = re.compile(r"[\\\x00-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069\ud800-\udfff]")
_PEFT = {"adapter_model.safetensors", "adapter_model.bin"}
_MARKERS = _PEFT | {"skill.json", "adapter_config.json", "adapters.safetensors"}
_MAX_CANDIDATES = 100
_MAX_ENTRIES = 100_000
_TREE_LIMIT = 8 * 1024 * 1024


def _path(value):
    return (isinstance(value, str) and 0 < len(value) <= 2048 and not _UNSAFE.search(value)
            and all(part not in ("", ".", "..") for part in value.split("/")))


def _candidate(directory, names):
    # These are file-name hints only. Even matching files could be empty or LFS pointers.
    kind = "Unclassified"
    mlx = "adapters.safetensors" in names
    peft = bool(_PEFT & names)
    if not mlx and not peft:
        return None
    if "adapter_config.json" in names and mlx != peft:
        if mlx:
            kind = "RankSpool" if "skill.json" in names else "MLX"
        else:
            kind = "PEFT"
    return {"path": directory, "format": kind, "evidence": sorted(names)}


def analyze(tree):
    """Analyze a list of GitHub tree entries or trusted regular file names."""
    if not isinstance(tree, list) or len(tree) > _MAX_ENTRIES:
        raise ValueError("Invalid GitHub tree.")
    groups = {}
    files = set()
    partial = False
    for entry in tree:
        if isinstance(entry, str):
            path = entry
        elif isinstance(entry, dict):
            if entry.get("type") in ("tree", "commit"):
                continue  # Directories and submodules
            if entry.get("type") != "blob" or entry.get("mode") not in ("100644", "100755", "120000"):
                raise ValueError("Invalid GitHub tree entry.")
            if entry["mode"] == "120000":
                continue  # Symlinks
            path = entry.get("path")
        else:
            raise ValueError("Invalid GitHub tree entry.")
        if not _path(path):
            partial = True
            continue
        files.add(path)
        parent, _, name = path.rpartition("/")
        if name in _MARKERS:
            groups.setdefault(parent or ".", set()).add(name)
    candidates = []
    config_only = 0
    for parent, names in groups.items():
        item = _candidate(parent, names)
        if item:
            candidates.append(item)
        elif "adapter_config.json" in names:
            config_only += 1
    candidates.sort(key=lambda item: (item["format"] == "Unclassified", item["path"]))
    return {"files": len(files), "config_only": config_only, "candidates": candidates[:_MAX_CANDIDATES],
            "partial": partial or len(candidates) > _MAX_CANDIDATES}


class _NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def _get(endpoint, limit):
    request = Request("https://api.github.com/repos/" + endpoint,
                      headers={"User-Agent": "RankSpool", "Accept": "application/vnd.github+json"})
    try:
        with build_opener(_NoRedirect()).open(request, timeout=12) as response:
            raw = response.read(limit + 1)
    except HTTPError as exc:
        if exc.code in (403, 429):
            raise ValueError("GitHub limited requests. Try again later or use a saved scan.") from exc
        if exc.code in (404, 409):
            raise ValueError("No public repository tree found. Check the name and default branch.") from exc
        raise ValueError(f"GitHub returned HTTP {exc.code}.") from exc
    except (OSError, HTTPException) as exc:
        raise ValueError("GitHub is unreachable. Check your connection or use a saved scan.") from exc
    if len(raw) > limit:
        raise ValueError("GitHub response too large.")
    try:
        return json.loads(raw)
    except (ValueError, RecursionError) as exc:
        raise ValueError("Unexpected GitHub response.") from exc


def _cached(path, name):
    if path.is_symlink() or not path.is_file():
        return None
    try:
        with path.open("rb") as stream:
            raw = stream.read(LIMIT + 1)
        if len(raw) > LIMIT:
            return None
        report = json.loads(raw)
        if (not isinstance(report, dict) or set(report) !=
                {"name", "commit", "as_of", "files", "config_only", "partial", "candidates", "cached"}
                or report["name"] != name or report["partial"] is not False or report["cached"] is not False
                or not _SHA.fullmatch(report["commit"]) or not datetime.fromisoformat(report["as_of"]).tzinfo
                or type(report["files"]) is not int or not 0 <= report["files"] <= _MAX_ENTRIES
                or type(report["config_only"]) is not int or not 0 <= report["config_only"] <= report["files"]
                or not isinstance(report["candidates"], list) or len(report["candidates"]) > _MAX_CANDIDATES):
            return None
        seen = set()
        count = report["config_only"]
        for item in report["candidates"]:
            directory, evidence = item["path"], item["evidence"]
            if (directory != "." and not _path(directory) or directory in seen
                    or not isinstance(evidence, list) or not 1 <= len(evidence) <= len(_MARKERS)
                    or not set(evidence) <= _MARKERS
                    or item != _candidate(directory, set(evidence))):
                return None
            seen.add(directory)
            count += len(evidence)
        if count <= report["files"]:
            return {**report, "cached": True}
    except (OSError, KeyError, TypeError, ValueError, RecursionError):
        return None
    return None


def inspect_repo(home, name, *, offline=False):
    """Pin the public default branch tip, then read only its recursive tree metadata."""
    if not isinstance(name, str) or not NAME.fullmatch(name):
        raise ValueError("Enter a GitHub repository as owner/name.")
    path = home.expanduser() / "inspections" / (hashlib.sha256(name.encode()).hexdigest() + ".json")
    if offline:
        saved = _cached(path, name)
        if not saved:
            raise ValueError("No saved scan for this repository. Run a live inspection first.")
        return saved

    # The single-commit endpoint can include source patches. The list endpoint omits them.
    head = _get(f"{name}/commits?per_page=1", LIMIT)
    try:
        commit, tree_id = head[0]["sha"], head[0]["commit"]["tree"]["sha"]
        if not _SHA.fullmatch(commit) or not _SHA.fullmatch(tree_id):
            raise ValueError("Invalid GitHub commit or tree identifier.")
    except (KeyError, TypeError, IndexError) as exc:
        raise ValueError("No default branch commit found.") from exc
    data = _get(f"{name}/git/trees/{tree_id}?recursive=1", _TREE_LIMIT)
    if (not isinstance(data, dict) or data.get("sha") != tree_id
            or type(data.get("truncated")) is not bool or not isinstance(data.get("tree"), list)
            or not all(isinstance(item, dict) for item in data["tree"])):
        raise ValueError("Unexpected GitHub tree response.")
    report = analyze(data["tree"])
    report.update(name=name, commit=commit, cached=False, partial=report["partial"] or data["truncated"],
                  as_of=datetime.now(timezone.utc).isoformat(timespec="seconds"))
    if not report["partial"]:
        _save(path, report)
    return report


def mine(home, names=(), *, query=None, offline=False):
    """Inspect a short list or up to five starred search results, one at a time."""
    from .discovery import DEFAULT, search

    names = list(names)
    if names and query is not None:
        raise ValueError("Choose either repository names or --query.")
    if not names:
        found = search(home, DEFAULT if query is None else query, offline=offline)
        names = [entry["name"] for entry in found["items"][:5]]
        source = {key: found.get(key) for key in ("query", "as_of", "partial", "cached", "snapshot")}
    else:
        source = None
    unique = {}
    for name in names:
        if not isinstance(name, str) or not NAME.fullmatch(name):
            raise ValueError("Enter GitHub repositories as owner/name.")
        unique.setdefault(name.lower(), name)
    if len(unique) > 5:
        raise ValueError("Inspect up to five distinct repositories at a time.")
    results, errors = [], []
    skipped = []
    queue = list(unique.values())
    for i, name in enumerate(queue):
        try:
            results.append(inspect_repo(home, name, offline=offline))
        except (OSError, ValueError) as exc:
            message = str(exc) if isinstance(exc, ValueError) else "Could not access the local cache."
            errors.append({"name": name, "error": message})
            if not offline and message.startswith(("GitHub limited", "GitHub is unreachable")):
                skipped = queue[i + 1:]
                break
    candidates = [c for r in results for c in r["candidates"]]
    matched = sum(c["format"] != "Unclassified" for c in candidates)
    return {"search": source, "repositories": results, "errors": errors, "skipped": skipped,
            "partial": bool(errors or (source and source["partial"]) or any(r["partial"] for r in results)),
            "totals": {"files": sum(r["files"] for r in results), "layouts": matched,
                       "unclassified": len(candidates) - matched,
                       "config_only": sum(r["config_only"] for r in results)}}

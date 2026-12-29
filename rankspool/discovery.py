"""Read public GitHub repository metadata. Never download repository contents."""
import hashlib
import json
import os
import re
import tempfile
from datetime import datetime, timezone
from http.client import HTTPException
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

DEFAULT = "topic:lora language:Python"
NAME = re.compile(r"[A-Za-z0-9-]{1,39}/(?!\.{1,2}\Z)[A-Za-z0-9_.-]{1,100}")
LIMIT = 4 * 1024 * 1024


def sample():
    script = (Path(__file__).parent / "ui/snapshot.js").read_text(encoding="utf-8")
    return json.loads(script.split("window.snapshot = ", 1)[1].strip().removesuffix(";"))


def _row(item):
    if (not isinstance(item, dict) or item.get("private") is not False
            or item.get("visibility", "public") != "public"
            or item.get("archived") or item.get("fork")
            or not isinstance(item.get("full_name"), str) or not NAME.fullmatch(item["full_name"])):
        return None
    def field(value):
        return value[:420] if isinstance(value, str) else None

    license_ = item.get("license")
    spdx = license_.get("spdx_id") if isinstance(license_, dict) else None
    stars, forks = item.get("stargazers_count"), item.get("forks_count")
    if any(type(n) is not int or n < 0 for n in (stars, forks)):
        return None
    topics = item.get("topics")
    return {"name": item["full_name"], "description": field(item.get("description")),
            "language": field(item.get("language")), "stars": stars, "forks": forks,
            "license": field(spdx) if spdx != "NOASSERTION" else None,
            "pushed": field(item.get("pushed_at")),
            "topics": [t for t in topics[:25] if isinstance(t, str) and len(t) <= 60]
                       if isinstance(topics, list) else []}


def _save(path, report):
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        staged = Path(tmp) / "results.json"
        staged.write_text(json.dumps(report))
        os.replace(staged, path)


def _cached(path, query):
    """Treat partial, damaged or mismatched files as a cache miss, including on refresh."""
    if path.is_symlink() or not path.is_file():
        return None
    try:
        with path.open("rb") as stream:
            raw = stream.read(LIMIT + 1)
        if len(raw) > LIMIT:
            return None
        report = json.loads(raw)
        if (not isinstance(report, dict) or report.get("query") != query
                or report.get("partial") is not False or not isinstance(report.get("items"), list)
                or len(report["items"]) > 50):
            return None
        datetime.fromisoformat(report["as_of"])
        for row in report["items"]:
            if (not isinstance(row, dict) or not NAME.fullmatch(row["name"])
                    or any(type(row[k]) is not int or row[k] < 0 for k in ("stars", "forks"))
                    or type(row.get("delta", 0)) is not int
                    or any(row[k] is not None and not isinstance(row[k], str)
                           for k in ("language", "description", "license", "pushed"))
                    or not isinstance(row["topics"], list)
                    or any(not isinstance(topic, str) for topic in row["topics"])):
                return None
    except (OSError, KeyError, TypeError, ValueError, RecursionError):
        return None
    return report


def search(home, query=DEFAULT, *, offline=False):
    """Keep the most recent complete response for each exact query, with observed deltas."""
    query = " ".join(query.split())
    if not 1 <= len(query) <= 200:
        raise ValueError("Enter a GitHub search of 1–200 characters.")
    directory = home.expanduser() / "discovery"
    path = directory / (hashlib.sha256(query.encode()).hexdigest() + ".json")
    previous = _cached(path, query)
    if offline:
        if previous:
            return {**previous, "cached": True}
        if query == DEFAULT:
            return sample()
        raise ValueError("No local results for this query. Run a live search first.")
    params = urlencode({"q": f"{query} is:public archived:false fork:false",
                        "sort": "stars", "order": "desc", "per_page": 50})
    request = Request("https://api.github.com/search/repositories?" + params,
                      headers={"User-Agent": "RankSpool", "Accept": "application/vnd.github+json"})
    try:
        with urlopen(request, timeout=12) as response:
            raw = response.read(LIMIT+1)
        if len(raw) > LIMIT:
            raise ValueError("GitHub response too large.")
        try:
            data = json.loads(raw)
        except (ValueError, RecursionError) as exc:
            raise ValueError("Unexpected GitHub response.") from exc
    except HTTPError as exc:
        if exc.code in (403, 429):
            raise ValueError("GitHub limited searches. Wait a minute before retrying.") from exc
        if exc.code == 422:
            raise ValueError("GitHub rejected this search. Check your query qualifiers.") from exc
        raise ValueError(f"GitHub returned HTTP {exc.code}.") from exc
    except (OSError, HTTPException) as exc:
        raise ValueError("GitHub is unreachable. Check your connection or use saved results.") from exc
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        raise ValueError("Unexpected GitHub response.")
    prior = {item["name"]: item["stars"] for item in previous["items"]} if previous else {}
    items = {}
    for item in data["items"][:50]:
        row = _row(item)
        if row:
            if row["name"] in prior:
                row["delta"] = row["stars"] - prior[row["name"]]
            items[row["name"]] = row
    result = {"query": query, "as_of": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "previous": previous["as_of"] if previous else None,
              "partial": bool(data.get("incomplete_results")), "items": list(items.values())}
    if not result["partial"]:
        _save(path, result)
    return result

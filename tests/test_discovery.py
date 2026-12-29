"""Offline checks for GitHub discovery. The real network transport stays disabled."""

import io
import json
import tempfile
import unittest
from datetime import datetime
from http.client import IncompleteRead
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

from rankspool import discovery
from rankspool.cli import execute, parser


def repository(name="example/adapter", stars=100, **values):
    return {"full_name": name, "private": False, "archived": False, "fork": False,
            "stargazers_count": stars, "forks_count": 8, "description": "LoRA tools",
            "language": "Python", "license": {"spdx_id": "MIT"}, "topics": ["lora"],
            "pushed_at": "2026-12-01T12:00:00Z", **values}


class DiscoveryTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.home = Path(directory.name)
        self.request = self.enterContext(patch.object(discovery, "urlopen"))
        self.request.side_effect = AssertionError("Unexpected network request")

    def respond(self, *items, partial=False):
        data = {"items": items, "incomplete_results": partial}
        self.request.side_effect = None
        self.request.return_value = io.BytesIO(json.dumps(data).encode())

    def test_offline_cli_uses_bundled_sample_only_for_default_search(self):
        args = parser().parse_args(["--home", str(self.home), "discover", "--offline"])
        sample = json.loads(execute(args))
        self.assertEqual(sample["query"], discovery.DEFAULT)
        self.assertTrue(sample["snapshot"])
        self.assertTrue(sample["items"])
        self.assertEqual(len({row["name"] for row in sample["items"]}), len(sample["items"]))
        for row in sample["items"]:
            self.assertTrue(discovery.NAME.fullmatch(row["name"]))
            self.assertGreaterEqual(row["stars"], 0)
            self.assertNotIn("delta", row)
        with self.assertRaisesRegex(ValueError, "No local results"):
            discovery.search(self.home, "topic:another", offline=True)
        self.request.assert_not_called()
        self.assertFalse(list(self.home.iterdir()))

    def test_only_public_metadata_requested_and_retained(self):
        self.respond(repository(owner={"email": "omit"}, clone_url="omit", token="omit"))
        report = discovery.search(self.home, "  C++   & Python\n")
        self.request.assert_called_once()
        req = self.request.call_args.args[0]
        site = urlsplit(req.full_url)
        self.assertEqual((site.scheme, site.netloc, site.path),
                         ("https", "api.github.com", "/search/repositories"))
        self.assertEqual(parse_qs(site.query), {"q": ["C++ & Python is:public archived:false fork:false"],
                                               "sort": ["stars"], "order": ["desc"], "per_page": ["50"]})
        self.assertEqual(req.get_method(), "GET")
        self.assertIsNone(req.get_header("Authorization"))
        self.assertGreater(self.request.call_args.kwargs["timeout"], 0)
        self.assertEqual(report["query"], "C++ & Python")
        self.assertIsNotNone(datetime.fromisoformat(report["as_of"]).tzinfo)
        self.assertIsNone(report["previous"])
        self.assertEqual(report["items"], [{"name": "example/adapter", "stars": 100, "forks": 8,
                                            "description": "LoRA tools", "language": "Python",
                                            "license": "MIT", "topics": ["lora"],
                                            "pushed": "2026-12-01T12:00:00Z"}])
        cache, = (self.home / "discovery").glob("*.json")
        self.assertEqual(json.loads(cache.read_text()), report)

    def test_private_archived_forked_and_invalid_results_are_excluded(self):
        bad = [None, {}, repository("x/private", private=True),
               repository("x/internal", visibility="internal"), repository("x/."), repository("x/.."),
               repository("x/unknown", private=None), repository("x/ambiguous", private=0),
               repository("x/fork", fork=True), repository("x/old", archived=True),
               repository("x/script?query"), repository("x/y/z"), repository("x/z", stars=True),
               repository("x/y", forks_count=-1), repository("x/bad", stars=1.5)]
        self.respond(*bad, repository(), repository())
        report = discovery.search(self.home)
        self.assertEqual([r["name"] for r in report["items"]], ["example/adapter"])

    def test_optional_metadata_is_bounded(self):
        self.respond(repository(description="x" * 600, license={"spdx_id": "NOASSERTION"},
                                topics=[None, "x"*61, "lora"] + ["adapter"] * 30),
                     repository("x/other", language=42, license=[], topics="bad", pushed_at={}))
        first, second = discovery.search(self.home)["items"]
        self.assertEqual(len(first["description"]), 420)
        self.assertIsNone(first["license"])
        self.assertIn("lora", first["topics"])
        self.assertTrue(all(isinstance(t, str) and len(t) <= 60 for t in first["topics"]))
        self.assertLessEqual(len(first["topics"]), 25)
        for field in ("language", "license", "pushed"):
            self.assertIsNone(second[field])
        self.assertEqual(second["topics"], [])

    def test_deltas_use_last_complete_response_for_same_normalized_query(self):
        self.respond(repository(stars=20), repository("x/other", stars=5))
        first = discovery.search(self.home)
        self.assertNotIn("delta", first["items"][0])
        self.respond(repository(stars=30))
        different = discovery.search(self.home, "topic:adapter")
        self.assertNotIn("delta", different["items"][0])
        self.respond(repository(stars=50), partial=True)
        partial = discovery.search(self.home)
        self.assertTrue(partial["partial"])
        self.assertEqual(partial["items"][0]["delta"], 30)
        self.assertEqual(discovery.search(self.home, offline=True), first | {"cached": True})
        self.respond(repository(stars=17), repository("x/other", stars=8),
                     repository("x/new", stars=2))
        recent = discovery.search(self.home, "topic:lora    language:Python")
        self.assertEqual(recent["previous"], first["as_of"])
        self.assertEqual([r.get("delta") for r in recent["items"]], [-3, 3, None])
        self.assertEqual(discovery.search(self.home, offline=True), recent | {"cached": True})
        self.assertEqual(discovery.search(self.home, "topic:adapter", offline=True),
                         different | {"cached": True})
        self.assertEqual(self.request.call_count, 4)

    def test_empty_complete_result_stays_empty_offline(self):
        self.respond()
        self.assertEqual(discovery.search(self.home)["items"], [])
        saved = discovery.search(self.home, offline=True)
        self.assertEqual(saved["items"], [])
        self.assertTrue(saved["cached"])
        self.assertFalse(saved.get("snapshot"))

    def test_corrupt_cache_never_blocks_refresh_or_creates_deltas(self):
        self.respond(repository(stars=10))
        original = discovery.search(self.home)
        cache, = (self.home / "discovery").glob("*.json")
        damaged = ["{", "[]", json.dumps(original | {"query": "other"}),
                   json.dumps(original | {"partial": True}),
                   json.dumps(original | {"items": [{}]}),
                   json.dumps(original | {"items": [original["items"][0] | {"stars": "10"}]})]
        for value in damaged:
            with self.subTest(value=value):
                cache.write_text(value)
                self.assertTrue(discovery.search(self.home, offline=True)["snapshot"])
                self.respond(repository(stars=12))
                fresh = discovery.search(self.home)
                self.assertIsNone(fresh["previous"])
                self.assertNotIn("delta", fresh["items"][0])
                self.assertEqual(discovery.search(self.home, offline=True), fresh | {"cached": True})

    def test_bad_searches_rejected_before_transport(self):
        for query in ("", "   \n", "a" * 201):
            with self.subTest(query=query), self.assertRaises(ValueError):
                discovery.search(self.home, query)
        self.request.assert_not_called()

    def test_failures_preserve_last_complete_results(self):
        self.respond(repository())
        saved = discovery.search(self.home)
        for code, message in ((403, "limited"), (429, "limited"), (422, "rejected"), (500, "500")):
            self.request.side_effect = HTTPError("https://api.github.com/", code, "test", {}, None)
            with self.subTest(code=code), self.assertRaisesRegex(ValueError, message):
                discovery.search(self.home)
        for failure in (URLError("unreachable"), TimeoutError(), IncompleteRead(b"")):
            self.request.side_effect = failure
            with self.subTest(failure=failure), self.assertRaisesRegex(ValueError, "unreachable"):
                discovery.search(self.home)
        self.request.side_effect = None
        for data in (b'{"items":null}', b'{"error":1}', b"[]", b"invalid"):
            self.request.return_value = io.BytesIO(data)
            with self.subTest(data=data), self.assertRaises(ValueError):
                discovery.search(self.home)
        with patch.object(discovery, "LIMIT", 4):
            self.request.return_value = io.BytesIO(b"12345")
            with self.assertRaisesRegex(ValueError, "too large"):
                discovery.search(self.home)
        self.assertEqual(discovery.search(self.home, offline=True), saved | {"cached": True})

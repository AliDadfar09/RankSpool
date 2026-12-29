"""Offline fixtures for public adapter layout inspection."""

import io
import json
import tempfile
import unittest
from datetime import datetime
from http.client import IncompleteRead
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from rankspool import inspection

REPO = "example/adapters"
HEAD = [{"sha": "e" * 40, "commit": {"tree": {"sha": "0" * 40, "url": "https://ignored"},
                                     "author": {"email": "private@example.com"}}}]


def blob(path, mode="100644"):
    return {"path": path, "mode": mode, "type": "blob", "url": "https://ignored"}


TREE = {"sha": "0" * 40, "truncated": False,
        "tree": [blob("README.md"), blob("adapter_config.json"), blob("adapters.safetensors")]}


def reply(data):
    return io.BytesIO(json.dumps(data).encode())


class LayoutTests(unittest.TestCase):
    def test_classify_by_directory_only(self):
        paths = ["skill.json", "adapters.safetensors", "adapter_config.json",
                 "bin/adapter_model.bin", "bin/adapter_config.json",
                 "peft/adapter_model.safetensors", "peft/adapter_config.json",
                 "sub/dir/adapter_config.json", "sub/dir/adapters.safetensors",
                 "incomplete/adapter_config.json", "other/adapters.safetensors",
                 "ambiguous/adapter_config.json", "ambiguous/adapter_model.bin",
                 "ambiguous/adapters.safetensors", "unrelated/skill.json", "README.md"]
        report = inspection.analyze(paths + [paths[0]])
        self.assertFalse(report["partial"])
        self.assertEqual(report["files"], len(paths))
        self.assertEqual(report["config_only"], 1)
        self.assertEqual([(row["path"], row["format"]) for row in report["candidates"]],
                         [(".", "RankSpool"), ("bin", "PEFT"), ("peft", "PEFT"),
                          ("sub/dir", "MLX"), ("ambiguous", "Unclassified"),
                          ("other", "Unclassified")])
        self.assertEqual(report["candidates"][0]["evidence"], sorted(paths[:3]))
        self.assertEqual(inspection.analyze([blob(path) for path in reversed(paths)]), report)

    def test_skip_submodules_symlinks_and_unsafe_paths(self):
        files = [blob("adapter_config.json", "100755"), blob("adapters.safetensors", "120000"),
                 {"type": "commit", "mode": "160000"}, {"type": "tree", "mode": "040000"}]
        clean = inspection.analyze(files)
        self.assertEqual(clean, {"files": 1, "partial": False, "candidates": [], "config_only": 1})
        invalid = ["../", "./", "/root/", "dup//", "back\\", "control\n/", "rtl\u202e/", "a" * 2048]
        self.assertEqual(inspection.analyze(files + [blob(s + "adapters.safetensors") for s in invalid]),
                         {**clean, "partial": True})

    def test_candidate_limit_retains_classified_directories_first(self):
        report = inspection.analyze([f"{i}/adapter_model.bin" for i in range(101)]
                                    + ["z/adapter_config.json", "z/adapters.safetensors"])
        self.assertTrue(report["partial"])
        self.assertEqual(len(report["candidates"]), 100)
        self.assertEqual(report["candidates"][0]["path"], "z")


class InspectionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        opener = self.enterContext(patch.object(inspection, "build_opener"))
        self.request = opener.return_value.open
        self.request.side_effect = AssertionError("Unexpected network request")

    def scan(self, tree=TREE):
        self.request.side_effect = [reply(HEAD), reply(tree)]
        return inspection.inspect_repo(self.home, REPO)

    def offline(self):
        return inspection.inspect_repo(self.home, REPO, offline=True)

    def test_exact_pinned_requests_and_minimal_cache(self):
        result = self.scan()
        requests = self.request.call_args_list
        self.assertEqual([call.args[0].full_url for call in requests], [
            f"https://api.github.com/repos/{REPO}/commits?per_page=1",
            f"https://api.github.com/repos/{REPO}/git/trees/{'0' * 40}?recursive=1"])
        for call in requests:
            self.assertGreater(call.kwargs["timeout"], 0)
            self.assertEqual(call.args[0].get_method(), "GET")
            self.assertIsNone(call.args[0].get_header("Authorization"))
        self.assertIsNone(inspection._NoRedirect().redirect_request(None, None, 301, "", {}, ""))
        self.assertIsNotNone(datetime.fromisoformat(result["as_of"]).tzinfo)
        self.assertEqual(result, {"name": REPO, "commit": "e" * 40, "as_of": result["as_of"],
                                  "partial": False, "files": 3, "cached": False, "config_only": 0, "candidates": [
                                      {"format": "MLX", "path": ".", "evidence": [
                                          "adapter_config.json", "adapters.safetensors"]}]})
        cache, = (self.home / "inspections").glob("*.json")
        self.assertEqual(json.loads(cache.read_text()), result)
        self.assertEqual(self.offline(), {**result, "cached": True})
        with self.assertRaisesRegex(ValueError, "No saved scan"):
            inspection.inspect_repo(self.home, "other/repo", offline=True)
        self.assertEqual(self.request.call_count, 2)

    def test_reject_bad_names_before_network_or_disk_io(self):
        for name in ("", None, "bad", "a/.", "a/..", "a/b/c", "a/b?token=1",
                     "a@other.host/name", "a/b#fragment", "a/b\n"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                inspection.inspect_repo(self.home, name)
        self.request.assert_not_called()
        self.assertEqual(list(self.home.iterdir()), [])

    def test_config_only_directories_do_not_clip_candidates_or_block_cache(self):
        tree = [blob(f"fixtures/{i}/adapter_config.json") for i in range(150)]
        tree += [blob("fixtures/0/skill.json"), blob("fixtures/0/adapter_config.json"),
                 blob("unrelated/skill.json"), blob("lone/adapter_model.bin"), *TREE["tree"]]
        report = self.scan({**TREE, "tree": tree})
        self.assertFalse(report["partial"])
        self.assertEqual(report["config_only"], 150)
        self.assertEqual([row["format"] for row in report["candidates"]], ["MLX", "Unclassified"])
        self.assertEqual(self.offline(), {**report, "cached": True})

    def test_partial_scans_preserve_complete_cache(self):
        saved = self.scan()
        for tree in ({**TREE, "truncated": True}, {**TREE, "tree": [blob("../skill.json")]},
                     {**TREE, "tree": [blob(f"{i}/adapters.safetensors") for i in range(101)]}):
            self.assertTrue(self.scan(tree)["partial"])
            self.assertEqual(self.offline(), {**saved, "cached": True})
        self.assertEqual(self.scan({**TREE, "tree": []})["files"], 0)
        self.assertEqual(self.offline()["candidates"], [])

    def test_invalid_metadata_never_used_as_url(self):
        for data in ([], {}, [{"sha": "bad"}], [{"sha": "a"*40, "commit": {
                "tree": {"sha": "../contents/?ref=other"}}}]):
            self.request.side_effect = [reply(data)]
            with self.subTest(data=data), self.assertRaises(ValueError):
                inspection.inspect_repo(self.home, REPO)
        for data in (None, [], {}, {**TREE, "sha": "a"*40}, {**TREE, "truncated": 0},
                     {**TREE, "tree": ["skill.json"]}, {**TREE, "tree": [{}]}):
            with self.subTest(data=data), self.assertRaises(ValueError):
                self.scan(data)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_network_and_decoding_failures_preserve_complete_cache(self):
        saved = self.scan()
        for error in [URLError("offline"), TimeoutError(), IncompleteRead(b""), io.BytesIO(b"invalid"),
                      *(HTTPError("", code, "test", {}, None) for code in (301, 403, 404, 409, 429, 500))]:
            self.request.side_effect = [reply(HEAD), error]
            with self.subTest(error=error), self.assertRaises(ValueError):
                inspection.inspect_repo(self.home, REPO)
        with patch.object(inspection, "_TREE_LIMIT", 5), self.assertRaisesRegex(ValueError, "too large"):
            self.scan()
        self.assertEqual(self.offline(), {**saved, "cached": True})

    def test_damaged_or_mismatched_cache_is_not_replayed(self):
        saved = self.scan()
        cache, = (self.home / "inspections").glob("*.json")
        row = saved["candidates"][0]
        cache.write_text("{")
        with self.assertRaisesRegex(ValueError, "No saved scan"):
            self.offline()
        cache.write_text(json.dumps({k: v for k, v in saved.items() if k != "config_only"}))
        with self.assertRaisesRegex(ValueError, "No saved scan"):
            self.offline()
        for change in ({"name": "bad/repo"}, {"partial": True}, {"commit": "xyz"}, {"files": 1},
                       {"cached": True}, {"files": True}, {"as_of": "2026-12-29"}, {"candidates": [None]},
                       {"config_only": True}, {"config_only": -1}, {"config_only": 2},
                       {"candidates": [{"path": ".", "format": "Unclassified", "evidence": ["adapter_config.json"]}]},
                       {"candidates": [row | {"format": "RankSpool"}]},
                       {"candidates": [row | {"path": "../etc"}]},
                       {"candidates": [row | {"evidence": ["unrelated"]}]}):
            cache.write_text(json.dumps(saved | change))
            with self.subTest(change=change), self.assertRaisesRegex(ValueError, "No saved scan"):
                self.offline()
        self.assertFalse(self.scan()["cached"])


class MiningTests(unittest.TestCase):
    def test_names_validated_before_any_call_and_deduplicated(self):
        with patch.object(inspection, "inspect_repo") as inspect:
            for names in (["good/first", "../bad"], [f"good/project{i}" for i in range(6)]):
                with self.assertRaises(ValueError):
                    inspection.mine(Path("."), names)
            inspect.assert_not_called()
            inspect.return_value = {"files": 5, "config_only": 2, "partial": False,
                                    "candidates": [{"format": "MLX"}, {"format": "Unclassified"}]}
            report = inspection.mine(Path("."), ["ok/Project", "ok/project"], offline=True)
            inspect.assert_called_once_with(Path("."), "ok/Project", offline=True)
            self.assertFalse(report["partial"])
            self.assertEqual(report["totals"], {"files": 5, "layouts": 1, "unclassified": 1, "config_only": 2})

    def test_stop_at_limit_and_do_not_treat_network_error_as_zero_files(self):
        with patch.object(inspection, "inspect_repo", side_effect=ValueError("GitHub limited requests.")) as f:
            report = inspection.mine(Path("."), ["a/a", "b/b", "c/c"])
        self.assertEqual(f.call_count, 1)
        self.assertEqual(report["errors"][0]["name"], "a/a")
        self.assertEqual(report["skipped"], ["b/b", "c/c"])
        self.assertTrue(report["partial"])
        self.assertEqual(report["repositories"], [])

    def test_search_is_bounded_and_preserves_partial_provenance(self):
        with patch("rankspool.discovery.search") as search, patch.object(inspection, "inspect_repo") as f:
            search.return_value = {"items": [{"name": f"a/project{i}"} for i in range(12)],
                                   "query": "flag", "partial": True}
            f.return_value = {"files": 1, "config_only": 0, "partial": False, "candidates": []}
            report = inspection.mine(Path("."), query="flag", offline=True)
            search.assert_called_once_with(Path("."), "flag", offline=True)
            self.assertTrue(report["partial"])
            self.assertEqual(f.call_count, 5)
            self.assertTrue(all(c.kwargs["offline"] for c in f.call_args_list))

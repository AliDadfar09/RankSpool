"""Check the committed aggregate evidence on a laptop without the model."""

import json
import unittest
from pathlib import Path

from examples.compare_skills import unwrap
from rankspool.resolver import from_validation


ROOT = Path(__file__).resolve().parents[1] / "results/three-skills"


class EvidenceTests(unittest.TestCase):
    def test_json_diagnostic_only_unwraps_a_complete_fence(self):
        self.assertEqual(unwrap('```json\n{"item":"books"}\n```'), '{"item":"books"}')
        partial = '```json\n{}'
        self.assertEqual(unwrap(partial), partial)
        commentary = 'My answer\n```json\n{}\n```'
        self.assertEqual(unwrap(commentary), commentary)

    def test_saved_decisions_replay_from_validation_without_model_or_test_labels(self):
        for folder in (ROOT / "first", ROOT):
            with self.subTest(folder=folder.name):
                valid = json.loads((folder / "valid.json").read_text())
                policy = json.loads((folder / "policy.json").read_text())
                self.assertEqual(from_validation(valid), policy)
                self.assertEqual(len(valid["tasks"]["math"]), 19)
                for name, info in policy["packages"].items():
                    self.assertEqual(info["model_id"], valid["model_id"])
                    self.assertEqual(info["name"], name + "-core")

    def test_totals_routes_and_recorded_replays(self):
        for folder, html in ((ROOT / "first", ROOT / "FirstRun.html"),
                             (ROOT, ROOT.parents[1] / "Compare.html")):
            test = json.loads((folder / "test.json").read_text())
            decision = json.loads((folder / "policy.json").read_text())
            compare = json.loads((folder / "comparison.json").read_text())
            self.assertEqual(decision["model_id"], test["model_id"])
            self.assertEqual(decision["packages"], test["packages"])
            self.assertEqual(test["split"], "test")
            data = json.loads(html.read_text().split('id="results">')[1].split("</script>")[0])
            self.assertEqual(data["routes"], decision["routes"])
            for key, count in compare["totals"].items():
                self.assertEqual(count, sum(test["tasks"][task][key]["correct"]
                                            for task in test["skills"]))
            for task, rows in test["tasks"].items():
                self.assertEqual(rows["resolved"]["correct"], data["tasks"][task]["scores"][-1]["right"])
                self.assertEqual(rows["resolved"]["correct"] - rows["0,0,0"]["correct"],
                                 compare["test"][task]["fixed"] - compare["test"][task]["broken"])
                if decision["decision"] == "separate":
                    tag = ",".join(f"{w:g}" for w in decision["routes"][task])
                    self.assertEqual(rows[tag], rows["resolved"])

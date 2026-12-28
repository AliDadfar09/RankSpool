"""Exercise the static replay without loading the model or opening a browser."""

import json
import tempfile
import unittest
from pathlib import Path

from examples import skills_replay as replay


class SkillsReplayTests(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory()
        self.addCleanup(work.cleanup)
        self.folder = Path(work.name) / "eval"
        self.folder.mkdir()
        identity = dict(model_id="model", skills=["math", "python", "json"],
                        packages={k: {"version": "1"} for k in replay.TASKS[:3]})
        self.save("policy", dict(identity, decision="reweight",
                                routes={k: [0.5]*3 for k in replay.TASKS}))
        report = dict(identity, split="test", tasks={}, prefill={"math": "Result: "},
                      limits={k: 12 for k in replay.TASKS})
        self.injected = "</script><script>alert(1)</script>"
        cases = [dict(kind="sample", prompt=f"Request {n}", target=str(n)) for n in range(4)]
        ok = dict(output="right", reason="ok", correct=True, valid=True)
        wrong = dict(output=self.injected, reason="wrong_value", correct=False, valid=True)
        cut = dict(output="partial", reason="token_limit", correct=False, valid=False)
        answers = {tag: [ok, ok, wrong, cut] for tag in replay.VARIANTS}
        answers["0,0,0"] = [ok, wrong, ok, cut]
        scores = {tag: dict(cases=4, correct=2, valid=3, capped=1,
                            kinds={"sample": dict(cases=4, correct=2)}) for tag in replay.VARIANTS}
        for task in replay.TASKS:
            self.save("test-" + task, dict(cases=cases, answers=answers, scores=scores))
            report["tasks"][task] = scores
        self.save("test", report)

    def save(self, name, data):
        (self.folder / (name + ".json")).write_text(json.dumps(data), encoding="utf-8")

    def read(self, name):
        return json.loads((self.folder / (name + ".json")).read_text(encoding="utf-8"))

    def test_counts_and_order_of_recorded_changes(self):
        data = replay.replay(self.folder)
        self.assertEqual(len(data["names"]), 9)
        self.assertEqual(len(data["outputs"]), 3)
        for task in data["tasks"].values():
            base = task["scores"][0]
            self.assertEqual(base["counts"], [0, 0, 2])
            self.assertEqual(base["picks"][1:3], [None, None])
            for s in task["scores"][1:]:
                self.assertEqual((s["right"], s["valid"], s["capped"]), (2, 3, 1))
                self.assertEqual(s["counts"], [1, 1, 1])
                self.assertEqual([data["examples"][i][0] for i, _ in s["picks"]], [1, 2, 3, 4])
                self.assertEqual([data["outputs"][j][1] for _, j in s["picks"]],
                                 ["ok", "ok", "wrong_value", "token_limit"])

    def test_standalone_and_safe_to_display_model_text(self):
        self.save("../calibration", dict(model_id="model", split="valid", scale=0.1))
        page = replay.render(self.folder)
        self.assertNotIn(self.injected, page)
        self.assertNotIn("innerHTML", page)
        self.assertNotIn("https://", page)
        self.assertIn("default-src 'none'", page)
        self.assertIn("We supplied the task tags", page)
        record = json.loads(page.split('id="results">')[1].split("</script>")[0])
        self.assertEqual(record["mathScale"], 0.1)
        self.assertIn([self.injected, "wrong_value"], record["outputs"])
        self.assertLess(len(page.encode("utf-8")), 40_000)

    def test_incomplete_or_inconsistent_answers(self):
        log = self.read("test-math")
        record = log["answers"]["resolved"].pop()
        self.save("test-math", log)
        with self.assertRaisesRegex(ValueError, "incomplete"):
            replay.render(self.folder)
        log["answers"]["resolved"].append(dict(record, correct=True, valid=True, reason="ok"))
        self.save("test-math", log)
        with self.assertRaisesRegex(ValueError, "Score does not match"):
            replay.render(self.folder)

    def test_mixed_policy_or_wrong_split(self):
        report = self.read("test")
        self.save("test", dict(report, model_id="other"))
        with self.assertRaisesRegex(ValueError, "Policy"):
            replay.replay(self.folder)
        self.save("test", dict(report, split="valid"))
        with self.assertRaisesRegex(ValueError, "test report"):
            replay.replay(self.folder)

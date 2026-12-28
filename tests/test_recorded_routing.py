"""Recompute all final scores and compare the delivered replay with the fixed cases."""

import json
import unittest
from pathlib import Path

from examples.route_scores import COLUMNS, graded, summary
from examples.routing_replication import cases
from rankspool.math_phrasing import solve_request
from rankspool.math_policy import choose
from rankspool.routing import recognize


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results/automatic"


def read(name):
    return json.loads((RESULTS / name).read_text())


class RecordedRoutingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        page = (ROOT / "Routing.html").read_text()
        data = json.loads(page.split('id="data" type="application/json">')[1].split("</script>")[0])
        cls.page, cls.data = page, data

    def test_regrade_every_case(self):
        rows = []
        self.assertEqual(self.data["columns"], list(COLUMNS))
        for rec, case in zip(self.data["rows"], cases(), strict=True):
            task, kind, route, reason, prompt, target, ids, outcomes, exact = rec
            self.assertEqual(case, dict(task=task, kind=kind, prompt=prompt, target=target))
            prediction = recognize(prompt)
            self.assertEqual((route, reason), (prediction.task, prediction.reason))
            answers = {k: self.data["outputs"][i] for k, i in zip(COLUMNS, ids, strict=True)}
            row = dict(case, prediction=route, reason=reason, answers=answers, exact=exact)
            self.assertEqual(exact, solve_request(prompt) if route == "math" else None)
            self.assertEqual(answers["checked"], [str(exact), False] if exact is not None else answers["auto"])
            if target is not None:
                self.assertEqual(outcomes, [graded(row, key) for key in COLUMNS])
            if task == "control":
                self.assertEqual(answers["base"], answers["auto"])
            rows.append(row)
        report = read("final/summary.json")
        report.pop("seconds")
        self.assertEqual(summary(rows), report)

    def test_comparable_runs_and_scale_choice(self):
        validation = read("math-validation.json")
        self.assertEqual(choose(validation), "candidate")
        first, final = read("before/frozen.json"), read("final/frozen.json")
        for key in ("model_id", "tasks", "limits", "cases"):
            self.assertEqual(first[key], final[key])
        self.assertEqual(first["model_id"], validation["model_id"])
        for path in ("examples/routing_replication.py", "examples/skills_runtime.py", "examples/skills_eval.py"):
            self.assertEqual(first["files"][path], final["files"][path])
        before, after = read("before/summary.json"), read("final/summary.json")
        for task in ("math", "python", "json", "control"):
            for key in ("base", "previous", "upgraded"):
                self.assertEqual(before["tasks"][task]["correct"][key],
                                 after["tasks"][task]["correct"][key])

    def test_static_data_is_not_executed(self):
        self.assertNotIn("innerHTML", self.page)
        self.assertNotIn("https://", self.page)
        self.assertIn("default-src 'none'", self.page)
        self.assertNotIn("<", self.page.split('id="data" type="application/json">')[1].split("</script>")[0])

import unittest

from examples.checks import arithmetic, challenge, check_combination, summarize


class EvidenceTests(unittest.TestCase):
    def test_control_answers_and_challenge_are_balanced(self):
        data = arithmetic()
        self.assertEqual(len({prompt for prompt, _ in data}), 36)
        for name in "ABC":
            self.assertEqual(sum(answer == name for _, answer in data), 12)
        for name in ("move", "add", "cancel"):
            self.assertEqual(sum(answer == name for _, answer in challenge()), 4)
        for prompt, answer in data:
            a, b = prompt.split("?")[0].split()[2::2]
            self.assertIn(f"{answer}) {int(a)+int(b)} ", prompt+" ")

    def test_fixed_and_broken_do_not_cancel_out(self):
        rows = [dict(expected="add", base=x, calendar=y, support=x, both=y, rollback=x)
                for x, y in (("cancel", "add"), ("add", "move"), ("move", "cancel"))]
        self.assertEqual(summarize(rows)["both"], dict(correct=1, fixed=1, broken=1, changed=3))
        rows[-1]["rollback"] = "add"
        with self.assertRaises(ValueError):
            summarize(rows)

    def test_conflict_screen_at_gain_and_control_thresholds(self):
        def task(name):
            return dict(rows=[{}]*100, scores={"base": {"correct": 50},
                                               name: {"correct": 70}, "both": {"correct": 69}})
        tasks = {key: task(key) for key in ("calendar", "support", "arithmetic")}
        tasks["arithmetic"]["scores"]["both"]["correct"] = 48
        self.assertEqual(check_combination(tasks)["flags"], [])
        tasks["calendar"]["scores"]["both"]["correct"] = 68
        tasks["support"]["scores"]["support"]["correct"] = 49
        tasks["arithmetic"]["scores"]["both"]["correct"] = 47
        decision = check_combination(tasks)
        self.assertEqual(len(decision["flags"]), 3)
        self.assertEqual(decision["decision"], "keep separate")

    def test_teaching_snapshot_has_reproducible_totals(self):
        import json
        from pathlib import Path

        source = (Path(__file__).resolve().parents[1] / "Learn.html").read_text()
        record = source.split('<script id="record" type="application/json">')[1].split("</script>")[0]
        report = json.loads(record)
        self.assertTrue(report["exact_rollback"])
        self.assertEqual(check_combination(report["tasks"]), report["screen"])
        self.assertEqual({name: len(task["rows"]) for name, task in report["tasks"].items()},
                         {"calendar": 48, "support": 48, "arithmetic": 36, "challenge": 12})
        for task in report["tasks"].values():
            self.assertEqual(summarize(task["rows"]), task["scores"])
            for row in task["rows"]:
                for field in ("base", "calendar", "support", "both", "rollback", "expected"):
                    self.assertIn(row[field], task["choices"])

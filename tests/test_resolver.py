import json
import unittest

from rankspool.resolver import from_validation, resolve


SKILLS = ("math", "python", "json")
BASE, FULL = (0, 0, 0), (1, 1, 1)
MATH, PYTHON, JSON = (1, 0, 0), (0, 1, 0), (0, 0, 1)


def scores(m=.5, p=.5, j=.5, control=.8):
    return dict(math=m, python=p, json=j, control=control)


def table():
    return {BASE: scores(), MATH: scores(m=.7), PYTHON: scores(p=.9),
            JSON: scores(j=.6), FULL: scores(.69, .88, .595, .78)}


class ResolverTests(unittest.TestCase):
    def test_accept_at_both_thresholds_even_if_an_alternative_scores_higher(self):
        rows = table()
        rows[(.5, 1, 1)] = scores(1, 1, 1)
        policy = resolve(SKILLS, rows)
        self.assertEqual(policy["decision"], "accept")
        self.assertEqual(policy["weights"], list(FULL))
        self.assertEqual(policy["conflicts"], [])
        self.assertEqual(policy["routes"]["control"], list(FULL))
        self.assertEqual(json.loads(json.dumps(policy, allow_nan=False)), policy)

    def test_reweight_handles_conflict_and_is_order_independent(self):
        rows = table()
        rows[FULL] = scores(.68, .9, .65)
        rows[(.5, 1, .5)] = scores(.7, 1, 1)
        rows[(.5, 1, 1)] = scores(.76, .93, .65)
        rows[(1, .5, 1)] = scores(.76, .93, .65)
        rows[(1, 1, .5)] = scores(1, 1, 1, .779)
        policy = resolve(SKILLS, rows)
        self.assertEqual(policy, resolve(SKILLS, dict(reversed(list(rows.items())))))
        self.assertEqual(policy["decision"], "reweight")
        self.assertEqual(policy["weights"], [.5, 1, 1])
        self.assertIn("math", policy["conflicts"][0])
        self.assertTrue(all(v == policy["weights"] for v in policy["routes"].values()))
        self.assertEqual(len(policy["diagnostics"]), 5)

    def test_control_failure_routes_only_profitable_tasks_to_their_own_solo(self):
        rows = table()
        rows[FULL]["control"] = .77
        rows[JSON]["json"] = .5
        rows[PYTHON]["python"] = .3
        policy = resolve(SKILLS, rows)
        self.assertEqual(policy["decision"], "separate")
        self.assertIsNone(policy["weights"])
        self.assertEqual(policy["routes"], {"math": list(MATH), "python": list(BASE),
                                             "json": list(BASE), "control": list(BASE)})
        self.assertIn("control", policy["conflicts"][0])
        self.assertEqual(resolve(SKILLS, rows, max_control_loss=.03)["decision"], "accept")

    def test_no_solo_gain_still_requires_no_regression(self):
        rows = table()
        rows[MATH] = scores(m=.1)
        rows[FULL] = scores(.49, .9, .6)
        self.assertEqual(resolve(SKILLS, rows)["decision"], "separate")
        rows[(0, 1, 1)] = scores(.5, .9, .6)
        self.assertEqual(resolve(SKILLS, rows)["weights"], [0, 1, 1])

    def test_no_useful_candidate_leaves_base_active(self):
        rows = {w: scores() for w in table()}
        policy = resolve(SKILLS, rows)
        self.assertEqual(policy["decision"], "base")
        self.assertEqual(policy["weights"], list(BASE))
        self.assertTrue(all(v == list(BASE) for v in policy["routes"].values()))
        rows[FULL]["math"] = .51
        self.assertEqual(resolve(SKILLS, rows)["decision"], "accept")

    def test_two_tasks_and_custom_threshold(self):
        rows = {(0, 0): dict(a=.4, b=.1, control=.8), (1, 0): dict(a=.8, b=.1, control=.8),
                (0, 1): dict(a=.4, b=.3, control=.8), (1, 1): dict(a=.6, b=.2, control=.8)}
        self.assertEqual(resolve(("a", "b"), rows, retention=.5)["decision"], "accept")
        self.assertEqual(resolve(("a", "b"), rows)["decision"], "separate")

    def test_incomplete_or_invalid_evidence_fails_closed(self):
        for key in table():
            rows = table()
            del rows[key]
            with self.assertRaisesRegex(ValueError, "Missing"):
                resolve(SKILLS, rows)
        for bad in (True, -.01, 1.01, float("nan"), float("inf"), None, "0.9"):
            with self.subTest(value=bad), self.assertRaises(ValueError):
                resolve(SKILLS, {**table(), FULL: scores(m=bad)})
            with self.assertRaises(ValueError):
                resolve(SKILLS, table(), retention=bad)
            with self.assertRaises(ValueError):
                resolve(SKILLS, table(), max_control_loss=bad)
        for vector in ((1, 1), (True, .3, 1), (1, 1, float("nan")), (float("inf"), 1, 1)):
            with self.assertRaises(ValueError):
                resolve(SKILLS, {**table(), vector: scores()})
        for bad in ({}, dict(math=.1, python=.2, json=.3), dict(scores(), test=.9)):
            with self.assertRaises(ValueError):
                resolve(SKILLS, {**table(), FULL: bad})
        for invalid in ((), ("a",), ("a", "a"), ("control", "b"), ("a", " ")):
            with self.assertRaises(ValueError):
                resolve(invalid, table())


class ReportTests(unittest.TestCase):
    def report(self):
        tasks = {}
        for task in (*SKILLS, "control"):
            cases = 100 if task == "control" else 200
            tasks[task] = {",".join(map(str, vector)): {
                "correct": round(values[task] * cases), "cases": cases, "valid": cases, "capped": 0
            } for vector, values in table().items()}
        return {"split": "valid", "skills": list(SKILLS), "model_id": "local",
                "packages": {name: {"name": name, "model_id": "local"} for name in SKILLS},
                "tasks": tasks}

    def test_validation_replays_resolver_without_reading_test_data(self):
        report = self.report()
        expected = dict(resolve(SKILLS, table()), packages=report["packages"], model_id="local")
        self.assertEqual(from_validation(report), expected)
        report["tasks"]["control"]["1,1,1"]["correct"] -= 1
        self.assertEqual(from_validation(report)["decision"], "separate")

    def test_wrong_source_or_different_experiment_is_rejected(self):
        for field, value in (("split", "test"), ("skills", list(reversed(SKILLS))),
                             ("packages", {}), ("model_id", "different"), ("tasks", {})):
            with self.subTest(field=field), self.assertRaises(ValueError):
                from_validation({**self.report(), field: value})
        report = self.report()
        del report["tasks"]["python"]["0,0,0"]
        with self.assertRaises(ValueError):
            from_validation(report)

    def test_malformed_or_repeated_vectors_and_missing_baselines(self):
        for tag in ("0.0,0,0", "0,inf,1", "0,0,NaN", "resolved", "1,1"):
            report = self.report()
            for variants in report["tasks"].values():
                variants[tag] = variants["0,0,0"]
            with self.subTest(tag=tag), self.assertRaises(ValueError):
                from_validation(report)
        report = self.report()
        for variants in report["tasks"].values():
            del variants["0,1,0"]
        with self.assertRaises(ValueError):
            from_validation(report)

    def test_partial_or_inconsistent_counts_are_rejected(self):
        for change in ({"cases": 201}, {"cases": 0}, {"cases": True}, {"correct": 201},
                       {"correct": None}, {"correct": -1}, {"valid": 0}, {"capped": 1}):
            report = self.report()
            report["tasks"]["json"]["1,1,1"].update(change)
            with self.subTest(change=change), self.assertRaises(ValueError):
                from_validation(report)

    def checked(self):
        return dict(self.report(), cohort="primary", confirmation=dict(self.report(), cohort="check"))

    def test_confirmation_checks_the_winner_without_retuning(self):
        report = self.checked()
        self.assertEqual(from_validation(report)["decision"], "accept")
        rows = report["confirmation"]["tasks"]
        rows["python"]["1,1,1"]["correct"] -= 1
        rows["json"]["0,0,1"]["correct"] = 99  # Worse than base on second validation.
        result = from_validation(report)
        self.assertEqual(result["decision"], "separate")
        self.assertEqual(result["routes"]["python"], list(PYTHON))
        self.assertEqual(result["routes"]["json"], list(BASE))
        self.assertEqual(result["routes"]["control"], list(BASE))
        self.assertTrue(result["confirmation"]["conflicts"])

    def test_confirmation_refuses_test_reports_and_mismatched_evidence(self):
        for key, value in (("split", "test"), ("cohort", "primary"), ("model_id", "other"),
                           ("prefill", {"math": "answer"}), ("limits", {}), ("confirmation", {})):
            report = self.checked()
            report["confirmation"][key] = value
            with self.subTest(key=key), self.assertRaises(ValueError):
                from_validation(report)

    def test_confirmation_requires_measurements_for_reweighted_winner(self):
        report = self.checked()
        for task, variants in report["tasks"].items():
            variants["0.5,0.5,0.5"] = variants["1,1,1"].copy()
        report["tasks"]["math"]["1,1,1"]["correct"] = 100
        with self.assertRaisesRegex(ValueError, "never checked"):
            from_validation(report)

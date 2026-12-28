"""Model, package binding and real routing checks for the optional CPU installation."""

import json
import os
import unittest
from pathlib import Path
from unittest.mock import patch

from rankspool.routing import recognize


MODEL = os.getenv("RANKSPOOL_CHECK_MODEL")
RUN = os.getenv("RANKSPOOL_CHECK_RUN")


@unittest.skipUnless(MODEL and RUN and (Path(RUN).expanduser() / "auto/validation.json").is_file(),
                     "requires a checked run with the upgraded math package")
class AutomaticTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from examples.automatic import Runtime, load_session
        cls.rt = Runtime(MODEL)
        cls.experiment = Path(RUN).expanduser()
        cls.previous, cls.new, cls.names = load_session(cls.rt, cls.experiment)

    @classmethod
    def tearDownClass(cls):
        del cls.rt, cls.new, cls.previous

    def test_unchanged_nonmath_packages_and_no_unknown_adapter(self):
        from rankspool.math_policy import choose
        from rankspool.store import label
        report = json.loads((self.experiment / "auto/validation.json").read_text())
        plan = json.loads((self.experiment / "checked/resolved/plan.json").read_text())
        for task in ("json", "python"):
            self.assertIs(self.new[task], self.previous[task])
        self.assertIsNone(self.new["unknown"])
        prior = plan["installed"]["math"]
        expected = (label(report["candidate"]) if choose(report) == "candidate" and
                    prior == label(report["original"]) else prior)
        self.assertEqual(self.names["math"], expected)

    def test_one_question_and_batch_implement_identical_paths(self):
        from examples.automatic import check_answer, generate
        from examples.measure_routing import infer
        requests = ["Solve 3x + 7 = 31", "3 * (12 - 4)", "Return JSON for my order of 14 books."]
        tasks = [recognize(q) for q in requests]
        batched = infer(self.rt, requests, [t.task for t in tasks], self.previous, self.new)
        for text, route, result in zip(requests, tasks, batched, strict=True):
            answer = generate(self.rt, text, self.new, route)
            self.assertEqual(answer, result["upgraded"])
        self.assertEqual(check_answer("math", requests[0], ("9", False)), (("8", False), 8))
        self.assertEqual(check_answer("json", "1+1", ("{}", False)), (("{}", False), None))
        self.assertEqual(check_answer("math", "2/3", ("hmm", True)), (("hmm", True), None))

    def test_refuse_changed_evidence(self):
        from examples.automatic import load_session, read
        def alter(path):
            obj = read(path)
            if path.name == "validation.json":
                obj["split"] = "test"
            return obj
        with patch("examples.automatic.read", side_effect=alter):
            with self.assertRaisesRegex(ValueError, "Only math validation"):
                load_session(self.rt, self.experiment)

"""Optional CPU check using trained packages and a disposable, isolated store."""

import os
import tempfile
import unittest
from pathlib import Path


MODEL = os.getenv("RANKSPOOL_CHECK_MODEL")
RUN = os.getenv("RANKSPOOL_CHECK_RUN")


@unittest.skipUnless(MODEL and RUN, "set RANKSPOOL_CHECK_MODEL and RANKSPOOL_CHECK_RUN")
class SkillsRollbackTests(unittest.TestCase):
    def test_each_solo_rolls_back_to_identical_base_answers(self):
        from examples.skills_data import cases
        from examples.skills_runtime import Runtime
        from rankspool.store import Store

        model = Path(MODEL).expanduser()
        packages = Path(RUN).expanduser() / "packages"
        runtime = Runtime(model)
        skills = ("math", "python", "json")
        prompts = [runtime.answer_prompt(s, cases(s, "valid")[1]["prompt"]) for s in skills]
        limit = 24

        with tempfile.TemporaryDirectory() as home:
            store = Store(Path(home))
            keys = {s: store.install(packages / s, model) for s in skills}
            self.assertIsNone(store.current(model))
            baseline = runtime.generate(prompts, {"base": None}, limit)["base"]
            self.assertEqual(len(baseline), len(prompts))
            for skill, key in keys.items():
                with self.subTest(skill=skill):
                    self.assertEqual(store.activate(key, model), key)
                    active = store.current(model)
                    self.assertEqual(active, store.packages / key)
                    # Compare the active package with its original trained source.
                    solo = runtime.generate(prompts, {
                        "installed": runtime.load_adapter(active),
                        "source": runtime.load_adapter(packages / skill),
                    }, limit)
                    self.assertEqual(solo["installed"], solo["source"])

                    self.assertIsNone(store.rollback(model))
                    restored = Store(Path(home)).current(model)
                    self.assertIsNone(restored)
                    update = runtime.load_adapter(restored) if restored else None
                    again = runtime.generate(prompts, {"restored": update}, limit)["restored"]
                    self.assertEqual(again, baseline)  # Both decoded text and cutoff flags.

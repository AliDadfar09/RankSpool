"""Exercise isolated plans using real packages with tiny float32 matrices."""

import io
import json
import struct
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest.mock import patch

from rankspool.cli import main
from rankspool.package import model_id, pack, verify
from rankspool.plan import build, select
from rankspool.store import Store


SKILLS = ("math", "python", "json")


def scalar_package(model, output, name, value, version="0.1.0"):
    """A single adapter with update x * 1 * value in the only layer."""
    header = {"model.layers.0.mlp.down_proj.lora_" + k:
              {"dtype": "F32", "shape": [1, 1], "data_offsets": [4*i, 4*i+4]}
              for i, k in enumerate(("a", "b"))}
    raw = json.dumps(header).encode()
    raw += b" " * (-len(raw) % 8)
    config = {"fine_tune_type": "lora", "num_layers": 1, "lora_parameters": {
        "rank": 1, "scale": 1.0, "dropout": 0, "keys": ["mlp.down_proj"]}}
    with tempfile.TemporaryDirectory() as tmp:
        source = Path(tmp)
        (source / "adapter_config.json").write_text(json.dumps(config))
        (source / "adapters.safetensors").write_bytes(
            struct.pack("<Q", len(raw)) + raw + struct.pack("<ff", 1, value))
        return pack(source, model, output, name, version)


def value(path):
    return struct.unpack("<f", (path / "adapters.safetensors").read_bytes()[-4:])[0]


def scalar_compose(left, right, model, output, name, version, weights):
    """Replace only the optional tensor backend with arithmetic on 1×1 matrices."""
    verify(left, model)
    verify(right, model)
    delta = weights[0] * value(left) + weights[1] * value(right)
    return scalar_package(model, output, name, delta, version)


class PlanTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.home = root / "normal"
        self.model, self.packages, self.output = root / "model", root / "packages", root / "plan"
        self.model.mkdir()
        (self.model / "config.json").write_text('{"num_hidden_layers": 1}')
        (self.model / "tokenizer.json").write_text("{}")
        (self.model / "model.safetensors").write_bytes(b"model fixture")
        self.validation = root / "valid.json"
        manifests = {s: scalar_package(self.model, self.packages / s, s, 10**i)
                     for i, s in enumerate(SKILLS)}
        self.report = {"split": "valid", "model_id": model_id(self.model),
                       "skills": list(SKILLS), "packages": manifests,
                       "tasks": {s: {} for s in (*SKILLS, "control")}}
        self.scores("0,0,0", 50, 50, 50)
        self.scores("1,0,0", 70, 50, 50)
        self.scores("0,1,0", 50, 80, 50)
        self.scores("0,0,1", 50, 50, 50)
        self.scores("1,1,1", 70, 80, 50, control=45)

    def scores(self, tag, math, python, structured, control=50):
        for task, count in zip(self.report["tasks"].values(),
                               (math, python, structured, control), strict=True):
            task[tag] = {"cases": 100, "correct": count}

    def cli(self, fail=False):
        self.validation.write_text(json.dumps(self.report))
        out, err = io.StringIO(), io.StringIO()
        with redirect_stderr(err), redirect_stdout(out):
            rc = main(["--home", str(self.home), "resolve", str(self.validation),
                       "--model", str(self.model), "--packages", str(self.packages),
                       "--output", str(self.output)])
        self.assertEqual(rc, int(fail), err.getvalue())
        if fail:
            self.assertEqual(out.getvalue(), "")
            self.assertTrue(err.getvalue())
        else:
            return json.loads(out.getvalue())

    def test_cli_fallback_only_installs_helpful_solos_in_an_isolated_store(self):
        summary = self.cli()
        self.assertEqual(summary["decision"], "separate")
        self.assertEqual(summary["installed"], {"math": "math@0.1.0", "python": "python@0.1.0",
                                                "json": None, "control": None})
        saved = json.loads((self.output / "plan.json").read_text())
        self.assertEqual(summary, {k: saved[k] for k in ("decision", "installed", "conflicts")})
        self.assertEqual(value(select(self.output, "math", self.model)), 1)
        self.assertEqual(value(select(self.output, "python", self.model)), 10)
        for task in ("control", "json", "unknown"):
            self.assertIsNone(select(self.output, task, self.model))
        self.assertEqual(Store(self.output).installed(), [("math@0.1.0", False), ("python@0.1.0", False)])
        self.assertFalse(self.home.exists())

    def test_base_only_plan_without_positive_solo_gains(self):
        self.scores("1,0,0", 40, 50, 50)
        self.scores("0,1,0", 50, 50, 50)
        summary = self.cli()
        self.assertEqual(summary["decision"], "base")
        self.assertEqual(Store(self.output).installed(), [])
        self.assertIsNone(select(self.output, "math", self.model))

    def test_weighted_merge_applies_each_factor_once_and_reuses_one_install(self):
        self.scores("0.5,0.25,1", 70, 81, 50)
        with patch("rankspool.plan.compose", side_effect=scalar_compose) as merge:
            summary = self.cli()
        self.assertEqual(summary["decision"], "reweight")
        self.assertEqual(merge.call_count, 2)
        paths = {select(self.output, task, self.model) for task in self.report["tasks"]}
        self.assertEqual(len(paths), 1)
        self.assertEqual(value(paths.pop()), 103)
        self.assertEqual(len(Store(self.output).installed()), 1)
        self.assertIsNone(select(self.output, "unrecognized", self.model))

    def test_pair_with_zero_first_coefficient_skips_math(self):
        self.scores("0,0.5,1", 70, 80, 50)
        with patch("rankspool.plan.compose", side_effect=scalar_compose) as merge:
            self.cli()
        self.assertEqual(merge.call_count, 1)
        self.assertEqual(value(select(self.output, "json", self.model)), 105)

    def test_failure_mid_merge_leaves_no_partial_store(self):
        self.scores("1,1,1", 70, 80, 60)
        def interrupted(*args):
            if args[1].name == "json":
                raise ValueError("synthetic second merge failure")
            return scalar_compose(*args)
        before = set(self.output.parent.iterdir())
        with patch("rankspool.plan.compose", side_effect=interrupted):
            with self.assertRaisesRegex(ValueError, "second merge"):
                build(self.report, self.model, self.packages, self.output)
        self.assertEqual(before, set(self.output.parent.iterdir()))

    def test_model_mismatch_fails_before_build_and_before_any_lookup(self):
        self.cli()
        (self.model / "tokenizer.json").write_text('{"changed": true}')
        for task in ("math", "control", "unknown"):
            with self.assertRaises(ValueError):
                select(self.output, task, self.model)
        self.output = self.output.parent / "other"
        self.cli(fail=True)
        self.assertFalse(self.output.exists())

    def test_changed_source_and_installed_files_rejected(self):
        self.cli()
        path = select(self.output, "math", self.model)
        (path / "adapters.safetensors").write_bytes(b"truncated")
        with self.assertRaises(ValueError):
            select(self.output, "math", self.model)
        manifest = self.packages / "json" / "skill.json"
        manifest.write_text(json.dumps(dict(json.loads(manifest.read_text()), version="0.2.0")))
        self.output = self.output.parent / "other"
        self.cli(fail=True)
        self.assertFalse(self.output.exists())

    def test_refuse_test_data_nested_outputs_and_overwriting_a_plan(self):
        self.report["split"] = "test"
        self.cli(fail=True)
        self.assertFalse(self.output.exists())
        self.report["split"] = "valid"
        for folder in (self.model, self.packages):
            with self.assertRaises(ValueError):
                build(self.report, self.model, self.packages, folder / "nested")
            self.assertFalse((folder / "nested").exists())
        self.cli()
        original = (self.output / "plan.json").read_bytes()
        self.cli(fail=True)
        self.assertEqual((self.output / "plan.json").read_bytes(), original)

    def test_solo_keys_and_route_vectors_must_match_the_validated_task(self):
        self.cli()
        path = self.output / "plan.json"
        saved = path.read_text()
        for field, task, replacement in (
            ("installed", "math", "python@0.1.0"),
            ("installed", "control", "math@0.1.0"),
            ("installed", "python", None),
            ("routes", "math", [0, 1, 0]),
            ("routes", "json", [0, 0, 1]),
        ):
            plan = json.loads(saved)
            plan[field][task] = replacement
            path.write_text(json.dumps(plan))
            with self.subTest(field=field, task=task), self.assertRaises(ValueError):
                select(self.output, task, self.model)
        plan = json.loads(saved)
        del plan["installed"]["math"]
        path.write_text(json.dumps(plan))
        with self.assertRaises(ValueError):
            select(self.output, "math", self.model)

    def test_unknown_task_always_uses_base_even_if_manually_added(self):
        self.cli()
        path = self.output / "plan.json"
        plan = json.loads(path.read_text())
        plan["installed"]["unfamiliar"] = "math@0.1.0"
        plan["routes"]["unfamiliar"] = [1, 0, 0]
        path.write_text(json.dumps(plan))
        self.assertIsNone(select(self.output, "unfamiliar", self.model))

    def test_same_key_different_validated_manifest_is_refused(self):
        self.cli()
        path = self.output / "plan.json"
        plan = json.loads(path.read_text())
        plan["packages"]["math"]["files"] = plan["packages"]["python"]["files"]
        path.write_text(json.dumps(plan))
        with self.assertRaisesRegex(ValueError, "validated source"):
            select(self.output, "math", self.model)

    def test_combined_plan_cannot_redirect_to_an_installed_solo(self):
        self.scores("1,1,1", 70, 80, 60)
        with patch("rankspool.plan.compose", side_effect=scalar_compose):
            self.cli()
        self.assertEqual(value(select(self.output, "math", self.model)), 111)
        key = Store(self.output).install(self.packages / "math", self.model)
        path = self.output / "plan.json"
        plan = json.loads(path.read_text())
        plan["installed"]["math"] = key
        path.write_text(json.dumps(plan))
        with self.assertRaises(ValueError):
            select(self.output, "math", self.model)

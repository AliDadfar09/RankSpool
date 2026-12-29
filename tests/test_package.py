import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from rankspool.cli import run
from rankspool.package import model_id, pack, standard_model_config, verify


A = "model.layers.0.self_attn.q_proj.lora_a"
B = "model.layers.0.self_attn.q_proj.lora_b"


class PackageTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.model = self.root / "model"
        self.model.mkdir()
        for name in ("config.json", "tokenizer.json", "tokenizer_config.json",
                     "chat_template.jinja", "model.safetensors.index.json",
                     "model-00001.safetensors", "model-00002.safetensors"):
            (self.model / name).write_bytes(b"{}")
        self.source = self.root / "adapter"
        self.source.mkdir()
        self.output = self.root / "pkg"
        self.config = {"fine_tune_type": "lora", "num_layers": 1,
                       "lora_parameters": {"rank": 2, "scale": 2.0, "dropout": 0.0}}
        self.config_path = self.source / "adapter_config.json"
        self.config_path.write_text(json.dumps(self.config))
        self.weights = self.source / "adapters.safetensors"
        self.header = {
            "__metadata__": {"format": "mlx"},
            A: {"dtype": "F32", "shape": [4, 2], "data_offsets": [0, 32]},
            B: {"dtype": "F32", "shape": [2, 4], "data_offsets": [32, 64]},
        }
        self.write_weights()

    def write_weights(self):
        data = json.dumps(self.header).encode()
        data += b" " * (-len(data) % 8)
        self.weights.write_bytes(len(data).to_bytes(8, "little") + data + bytes(64))

    def build(self):
        return pack(self.source, self.model, self.output, "calendar", "0.1.0")

    def test_generation_declines_custom_modules_before_loading_mlx(self):
        self.assertEqual(standard_model_config(self.model), {})
        for filename in ("config.json", "tokenizer_config.json"):
            for extra in ({"model_file": "custom.py"}, {"auto_map": {"AutoTokenizer": "custom"}}):
                with self.subTest(filename=filename, extra=extra):
                    path = self.model / filename
                    path.write_text(json.dumps(extra))
                    with self.assertRaisesRegex(ValueError, "custom Python"):
                        run(self.model, None, "Hello", 8)
                    path.write_text("{}")

    def test_mlx_optional_metadata(self):
        for invalid in (False, [], "none", {"key": 3}, 0):
            self.header["__metadata__"] = invalid
            self.write_weights()
            with self.assertRaisesRegex(ValueError, "metadata"):
                self.build()
        self.header["__metadata__"] = None
        self.write_weights()
        built = self.build()
        self.assertEqual(verify(self.output), built)
        self.assertEqual(self.weights.read_bytes(), (self.output / self.weights.name).read_bytes())

    def test_round_trip_and_no_overwrite(self):
        (self.source / "0000100_adapters.safetensors").touch()
        result = self.build()
        self.assertEqual(verify(self.output), result)
        self.assertEqual(verify(self.output, self.model), result)
        self.assertNotIn(str(self.root), json.dumps(result))
        self.assertEqual(set(result["files"]), {self.weights.name, self.config_path.name})
        with self.assertRaises(FileExistsError):
            self.build()
        self.assertEqual(verify(self.output), result)

    def test_model_fingerprint_tracks_all_shards_and_tokenizer(self):
        original = model_id(self.model)
        clone = shutil.copytree(self.model, self.root / "copy")
        (clone / "README.md").touch()
        self.assertEqual(model_id(clone), original)
        for item in self.model.iterdir():
            with self.subTest(name=item.name):
                other = clone / item.name
                other.write_bytes(b"changed")
                self.assertNotEqual(model_id(clone), original)
                other.write_bytes(item.read_bytes())
        self.build()
        (clone / "chat_template.jinja").unlink()
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            verify(self.output, clone)

    def test_truncated_and_corrupted_payload(self):
        self.build()
        copy = self.output / self.weights.name
        raw = copy.read_bytes()
        for data in (raw[:-1], raw + b"x", raw[:-1] + b"x", bytes(8), b"\xff" * 8):
            copy.write_bytes(data)
            with self.assertRaises(ValueError):
                verify(self.output)
        copy.write_bytes(raw)
        (self.output / self.config_path.name).write_text(json.dumps(self.config) + "\n")
        with self.assertRaisesRegex(ValueError, "checksum"):
            verify(self.output)

    def test_bad_manifest(self):
        original = self.build()
        for bad in ({"schema": True}, {"model_id": "x"}, {"name": "../escape"},
                    {"version": "../../escape"}, {"files": {"../a": "x"}}, {"extra": True}):
            (self.output / "skill.json").write_text(json.dumps(original | bad))
            with self.assertRaises(ValueError):
                verify(self.output)

    def test_ambiguous_or_nonstandard_json(self):
        config = self.config_path.read_text()
        for element in ('"num_layers": 3', '"other": NaN'):
            self.config_path.write_text('{' + element + ',' + config[1:])
            with self.assertRaises(ValueError):
                self.build()

    def test_model_cache_symlinks_and_broken_shards(self):
        expected = model_id(self.model)
        shard = self.model / "model-00001.safetensors"
        blob = shard.rename(self.root / "blob")
        shard.symlink_to(blob)
        self.assertEqual(model_id(self.model), expected)
        blob.unlink()
        with self.assertRaises(ValueError):
            model_id(self.model)

    def test_reject_extra_file_or_link(self):
        self.build()
        extra = self.output / "extra.py"
        extra.touch()
        with self.assertRaises(ValueError):
            verify(self.output)
        extra.unlink()
        entry = self.output / self.weights.name
        entry.unlink()
        entry.symlink_to(self.weights)
        with self.assertRaises(ValueError):
            verify(self.output)

    def test_native_moe_shapes(self):
        for name in (A, B):
            self.header[name]["shape"].insert(0, 2)
            self.header[name]["dtype"] = "BF16"
        self.write_weights()
        self.assertEqual(self.build(), verify(self.output))

    def test_invalid_shapes_offsets_and_missing_pair(self):
        original = self.header[B]
        for bad in ({"shape": [4, 2]}, {"shape": [1, 4]}, {"dtype": "I32"},
                    {"data_offsets": [31, 63]}, {"data_offsets": [33, 65]}):
            self.header[B] = original | bad
            self.write_weights()
            with self.assertRaises(ValueError):
                self.build()
        del self.header[B]
        self.write_weights()
        with self.assertRaisesRegex(ValueError, "pair"):
            self.build()
        self.assertFalse(self.output.exists())

    def test_reject_bad_lora_parameters(self):
        params = self.config["lora_parameters"]
        for bad in ({"rank": 1}, {"rank": True}, {"scale": None}, {"dropout": 1.5}):
            self.config["lora_parameters"] = params | bad
            self.config_path.write_text(json.dumps(self.config))
            with self.assertRaises(ValueError):
                self.build()
        self.assertFalse(self.output.exists())

    def test_copy_failure_leaves_no_package(self):
        with patch("rankspool.package.shutil.copyfileobj", side_effect=OSError("No space")):
            with self.assertRaises(OSError):
                self.build()
        self.assertFalse(self.output.exists())
        self.assertTrue(self.weights.exists())

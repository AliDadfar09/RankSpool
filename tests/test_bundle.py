import hashlib
import os
import stat
import tempfile
import tomllib
import unittest
from pathlib import Path
from zipfile import ZipFile

from examples import bundle


class BundleTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in bundle.FILES:
            self.write(name, b"source\n")
        self.write("pyproject.toml", b'[project]\nversion = "0.1.0rc1"\n')

    def write(self, name, data):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        return path

    def test_exact_sources_permissions_and_reproducibility(self):
        for name in (".git/config", ".env", "runs/report.json", "results/personal.json",
                     "rankspool/private.py", "rankspool/ui/private.js", "RankSpool.app/settings.json",
                     "models/private.safetensors", ".venv/bin/python", "tests/__pycache__/x.pyc"):
            self.write(name, b"excluded")
        output, checksum = bundle.build(self.root)
        self.assertEqual(output.name, "RankSpool-0.1.0rc1.zip")
        self.assertEqual(checksum.name, output.name + ".sha256")
        first = output.read_bytes()
        self.assertEqual(checksum.read_text(), f"{hashlib.sha256(first).hexdigest()}  {output.name}\n")
        self.assertEqual(stat.S_IMODE(output.stat().st_mode), 0o600)
        with ZipFile(output) as archive:
            entries = archive.namelist()
            self.assertEqual(entries, sorted(set("RankSpool/" + name for name in bundle.FILES)))
            for name in ("LICENSE", "CHANGELOG.md", "SECURITY.md", "CONTRIBUTING.md", "docs/launch.md",
                         "docs/studio.md", "docs/third-party.md", "docs/assets/rankspool-demo.svg",
                         ".github/ISSUE_TEMPLATE/bug_report.yml", ".github/ISSUE_TEMPLATE/feature_request.yml",
                         ".github/PULL_REQUEST_TEMPLATE.md", ".github/workflows/ci.yml",
                         "Studio.command", "rankspool/desktop.py", "rankspool/ui/RankSpool.swift",
                         "rankspool/ui/index.html", "pyproject.toml", "docs/bundle.md", "examples/bundle.py"):
                self.assertIn("RankSpool/" + name, entries)
            for info in archive.infolist():
                mode = info.external_attr >> 16
                self.assertTrue(stat.S_ISREG(mode))
                self.assertEqual(stat.S_IMODE(mode), 0o755 if info.filename.endswith(".command") else 0o644)
                source = self.root / info.filename.removeprefix("RankSpool/")
                self.assertEqual(archive.read(info), source.read_bytes())
        os.utime(self.root / "Studio.command", (0, 0))
        self.assertEqual(bundle.build(self.root)[0].read_bytes(), first)

    def test_version_is_read_from_metadata_and_cannot_escape_dist(self):
        self.write("pyproject.toml", b'[project]\nversion = "1.2.3"\n')
        self.assertEqual(bundle.build(self.root)[0].name, "RankSpool-1.2.3.zip")
        self.write("pyproject.toml", b'[project]\nversion = "foo/../../test"\n')
        with self.assertRaisesRegex(ValueError, "version"):
            bundle.build(self.root)

    def test_wheel_and_source_manifest_agree_on_desktop_assets(self):
        metadata = tomllib.loads((Path(bundle.__file__).parents[1] / "pyproject.toml").read_text())
        ui = metadata["tool"]["setuptools"]["package-data"]["rankspool.ui"]
        self.assertEqual(sorted(ui), [n.split("/")[-1] for n in bundle.FILES if n.startswith("rankspool/ui/")])
        self.assertEqual(metadata["project"]["license"], "MIT")
        self.assertEqual(metadata["project"]["license-files"], ["LICENSE"])

    def test_unsafe_or_missing_sources_preserve_previous_build(self):
        output, checksum = bundle.build(self.root)
        before = output.read_bytes(), checksum.read_bytes()
        path = self.root / "README.md"
        for data in (b"\0", b"\xfe", b"/" + b"Users" + b"/example/secret",
                     b"ghp_" + b"X" * 40, b"-----BEGIN " + b"OPENSSH PRIVATE KEY-----"):
            path.write_bytes(data)
            with self.assertRaises(ValueError):
                bundle.build(self.root)
        path.unlink()
        with self.assertRaises(ValueError):
            bundle.build(self.root)
        self.assertEqual((output.read_bytes(), checksum.read_bytes()), before)

    def test_no_symlinks_in_files_directories_or_destination(self):
        for name in ("README.md", "rankspool/ui", "dist"):
            path = self.root / name
            if not path.exists():
                path.mkdir()
            other = path.with_name("moved")
            path.rename(other)
            path.symlink_to(other)
            with self.assertRaises(ValueError):
                bundle.build(self.root)
            path.unlink()
            other.rename(path)

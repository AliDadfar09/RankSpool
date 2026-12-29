"""Create a deterministic, versioned source ZIP from the current checkout."""

import hashlib
import os
import re
import stat
import tempfile
import tomllib
from pathlib import Path
from zipfile import ZipFile, ZipInfo

# Explicit filenames include reviewed work in progress, even before a Git commit.
# New files are excluded until named here. Run this tool from the source tree.
ALLOW = {
    "": """
        .gitignore CHANGELOG.md CONTRIBUTING.md Clone.command Compare.html Demo.command LICENSE
        Learn.html MLX.command PROGRESS.md README.md Routing.html SECURITY.md Skills.command
        Studio.command Try.command pyproject.toml
    """,
    ".github": "PULL_REQUEST_TEMPLATE.md",
    ".github/ISSUE_TEMPLATE": "bug_report.yml feature_request.yml",
    ".github/workflows": "ci.yml",
    "docs": """
        bundle.md calendar_json_cpu.md evaluation.md launch.md registry.md release.md routing.md
        studio.md third-party.md transfer.md transfer_v2.md
    """,
    "docs/assets": "rankspool-demo.svg",
    "examples": """
        MLX.md automatic.py bundle.py calendar_demo.py calendar_json_cpu.py calendar_preview.py
        calibrate.py checks.py compare_skills.py cpu_demo.py cpu_env.zsh desk_task.py lab.py
        language_cases.jsonl math_practice.py measure_languages.py measure_routing.py
        measure_skills.py native_mlx.py preview.py quantized_lab.py route_replay.py route_scores.py
        routing_holdout.py routing_replication.py skills_data.py skills_eval.py skills_extra.py
        skills_replay.py skills_runtime.py terminal_cast.py train_skills.py transfer.py transfer_v2.py try_skills.py
        try_trio.py upgrade_math.py
    """,
    "rankspool": """
        __init__.py __main__.py arithmetic.py bench.py cli.py compose.py demo.py desktop.py discovery.py
        inspection.py math_phrasing.py math_policy.py package.py plan.py registry.py
        registry_check.py registry_http.py resolver.py routing.py store.py
    """,
    "rankspool/ui": """
        RankSpool.swift evaluation.js finder.js index.html inspect.js recordings.js snapshot.js
        studio.css studio.js
    """,
    "results": """
        calendar_json_cpu.json cpu-calendar.json github-batch.json github-inspections.json languages.json
        native_attachments.json native_calendar.json quantized.json transfer.json transfer_v2.json
    """,
    "results/automatic": "math-validation.json",
    "results/automatic/before": "frozen.json summary.json",
    "results/automatic/final": "frozen.json summary.json",
    "results/automatic/first": "frozen.json summary.json",
    "results/three-skills": """
        FirstRun.html calibration.json comparison.json policy.json test.json training.json valid.json
    """,
    "results/three-skills/first": "comparison.json policy.json test.json valid.json",
    "tests": """
        evaluation.test.cjs inspect.test.cjs studio.test.cjs test_arithmetic.py test_auto_math.py
        test_auto_session.py test_bench.py test_bundle.py test_calendar.py test_calendar_json_cpu.py
        test_calendar_preview.py test_checks.py test_compose.py test_demo.py test_desk.py test_desktop.py
        test_discovery.py test_generation.py test_inspection.py test_language_benchmark.py
        test_language_routes.py test_math_phrasing.py test_native_mlx.py test_native_results.py
        test_package.py test_plan.py test_preview.py test_quantized_lab.py test_recorded_routing.py
        test_recorded_skills.py test_registry.py test_resolver.py test_routing.py
        test_routing_holdout.py test_routing_replication.py test_skills_data.py test_skills_eval.py
        test_skills_extra.py test_skills_replay.py test_skills_rollback.py test_store.py
        test_transfer.py test_transfer_v2.py
    """,
}
FILES = sorted((Path(folder) / name).as_posix()
               for folder, names in ALLOW.items() for name in names.split())
PRIVATE = re.compile(
    r"/(?:Users|home)/[^/\s]+|/var/folders/[A-Za-z0-9_-]+/|[A-Za-z]:[\\/]+Users[\\/]+"
    r"|-----BEGIN [A-Z ]{0,20}PRIVATE KEY-----"
    r"|\b(?:gh[pousr]_|github_pat_|hf_|sk-|AKIA|ASIA)[A-Za-z0-9_-]{16,}"
    r"|https?://[^/\s@]+:[^/\s@]+@"
    r"""|(?i:\b(?:api[_-]?key|password|secret|token)["']?\s*[:=]\s*["'][a-z0-9._~+/=-]{16,})"""
)


def _read(root, name):
    relative = Path(name)
    path = root / relative
    if (relative.is_absolute() or ".." in relative.parts or path.is_symlink()
            or any((root / p).is_symlink() for p in relative.parents)
            or not path.is_file() or path.stat().st_size > 2**21):
        raise ValueError(f"Missing or unsafe bundle source: {name}")
    data = path.read_bytes()
    try:
        text = data.decode("utf-8")
    except UnicodeError:
        raise ValueError(f"Expected UTF-8 text: {name}") from None
    if "\0" in text or PRIVATE.search(text):
        raise ValueError(f"Review possible private or binary content: {name}")
    return data


def build(root):
    metadata = _read(root, "pyproject.toml")
    project = tomllib.loads(metadata.decode("utf-8")).get("project")
    version = project.get("version") if isinstance(project, dict) else None
    if not isinstance(version, str) or not re.fullmatch(r"\d+\.\d+\.\d+(?:(?:a|b|rc)\d+)?", version):
        raise ValueError("Expected a release version in pyproject.toml")
    archive_name = f"RankSpool-{version}.zip"
    dist = root / "dist"
    target = dist / archive_name
    checksum = dist / (archive_name + ".sha256")
    if any(p.is_symlink() for p in (dist, target, checksum)):
        raise ValueError("Refusing a symlink in the output paths")
    dist.mkdir(mode=0o700, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dist) as temp:
        staged = Path(temp) / archive_name
        # Fixed ZIP timestamps, Unix modes and no compressor-specific variation.
        with ZipFile(staged, "x") as archive:
            for name in FILES:
                info = ZipInfo("RankSpool/" + name)
                info.create_system = 3
                mode = 0o755 if name.endswith(".command") else 0o644
                info.external_attr = (stat.S_IFREG | mode) << 16
                archive.writestr(info, metadata if name == "pyproject.toml" else _read(root, name))
        staged.chmod(0o600)
        with staged.open("rb") as source:
            digest = hashlib.file_digest(source, "sha256").hexdigest()
        sidecar = Path(temp) / checksum.name
        sidecar.write_text(f"{digest}  {archive_name}\n", encoding="ascii")
        sidecar.chmod(0o600)
        os.replace(staged, target)
        os.replace(sidecar, checksum)
    return target, checksum


if __name__ == "__main__":
    try:
        output, digest_file = build(Path(__file__).resolve().parents[1])
    except (ValueError, OSError) as exc:
        raise SystemExit(f"Bundle stopped. {exc}") from None
    print(f"Built dist/{output.name} with {len(FILES)} files")
    print(digest_file.read_text(encoding="ascii"), end="")

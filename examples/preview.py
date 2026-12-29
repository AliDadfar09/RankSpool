"""Build a self-contained Studio browser preview without a server or bundler."""

import base64
import hashlib
import os
import re
import tempfile
from pathlib import Path

from .bundle import _read

OUTPUT = "RankSpool-Studio.html"
SCRIPTS = ("snapshot.js", "recordings.js", "inspect.js", "finder.js", "evaluation.js", "studio.js")
SCRIPT_TAG = re.compile(r'<script defer src="([^"]+)"></script>')
STYLESHEET = '<link rel="stylesheet" href="studio.css" />'
POLICY = re.compile(r'<meta\s+http-equiv="Content-Security-Policy"\s+content="[^"]*"\s*/>')


def _asset(root, name):
    # Normalize newlines exactly as an HTML parser will before checking the hashes.
    data = _read(root, "rankspool/ui/" + name)
    return data.decode("utf-8").replace("\r\n", "\n").replace("\r", "\n")


def _hash(text):
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    return "'sha256-" + base64.b64encode(digest).decode("ascii") + "'"


def render(root):
    """Inline the reviewed UI sources, with scripts after all their DOM targets."""
    page = _asset(root, "index.html")
    if (tuple(SCRIPT_TAG.findall(page)) != SCRIPTS or page.count(STYLESHEET) != 1
            or len(POLICY.findall(page)) != 1 or page.count("</body>") != 1):
        raise ValueError("Studio asset list changed. Review the preview builder.")
    page = SCRIPT_TAG.sub("", page)
    page = POLICY.sub("<!--PREVIEW_POLICY-->", page)
    page = page.replace(STYLESHEET, "<!--PREVIEW_STYLE-->")
    if re.search(r"<(?:script|style|link|base|iframe|object|embed)\b|\bhttp-equiv\s*=|"
                 r"\b(?:href|src|srcset|poster|background|style|on\w+)\s*=", page, re.I):
        raise ValueError("Unexpected embedded resource in Studio HTML.")

    style = _asset(root, "studio.css")
    if re.search(r"</style\b|@import\b|\burl\s*\(", style, re.I):
        raise ValueError("Studio CSS must be self-contained.")
    scripts = [_asset(root, name) for name in SCRIPTS]
    if any(re.search(r"</?script\b|<!--", script, re.I) for script in scripts):
        raise ValueError("A Studio script cannot be safely embedded as inline HTML.")

    hashes = " ".join(_hash(script) for script in scripts)
    policy = ("default-src 'none'; base-uri 'none'; form-action 'none'; "
              f"script-src {hashes}; script-src-attr 'none'; "
              "style-src 'unsafe-inline'; img-src data:; connect-src https://api.github.com")
    page = page.replace("<!--PREVIEW_POLICY-->",
                        f'<meta http-equiv="Content-Security-Policy" content="{policy}" />')
    page = page.replace("<!--PREVIEW_STYLE-->", f"<style>{style}</style>")
    # defer has no effect on classic inline scripts. Keep their original order at body end.
    inline = "\n    ".join(f"<script>{script}</script>" for script in scripts)
    return page.replace("</body>", f"  {inline}\n  </body>")


def build(root):
    dist = root / "dist"
    target = dist / OUTPUT
    if dist.is_symlink() or target.is_symlink():
        raise ValueError("Refusing a symlink in the preview output paths.")
    data = render(root).encode("utf-8")
    dist.mkdir(mode=0o700, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dist) as temp:
        staged = Path(temp) / OUTPUT
        staged.write_bytes(data)
        staged.chmod(0o600)
        os.replace(staged, target)
    return target


if __name__ == "__main__":
    try:
        output = build(Path(__file__).resolve().parents[1])
    except (ValueError, OSError) as exc:
        raise SystemExit(f"Preview build stopped. {exc}") from None
    with output.open("rb") as stream:
        print(f"{hashlib.file_digest(stream, 'sha256').hexdigest()}  {output.name}")

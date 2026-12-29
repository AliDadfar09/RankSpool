"""On-demand, isolated test of a signed RankSpool feed on IPv4 loopback."""

import subprocess
import tempfile
import threading
from http.client import HTTPException
from pathlib import Path

from .demo import sample_package
from .package import verify
from .registry import Client, _publisher, _save_index, _signed
from .registry_http import push, server


def _exercise(url, root, signer, public):
    package, expected = sample_package(root, "registry-check")
    client = Client(url, public, root / "cache")
    key = push(url, signer, package=package, license_id="LicenseRef-Private")
    for offline in (False, True):
        if verify(client.fetch(key, offline=offline)) != expected:
            raise ValueError("The downloaded test package changed.")
    push(url, signer, withdrawal=key)
    if client.list():
        raise ValueError("The withdrawn test release is still listed.")
    for offline in (False, True):
        try:
            client.fetch(key, offline=offline)
        except ValueError as exc:
            if "withdrawn" not in str(exc):
                raise
        else:
            raise ValueError("A withdrawn test release was accepted.")
    return {"ok": True, "package": key, "checks": ["Signed upload", "Verified download",
            "Offline fetch", "Withdrawal", "Rejection"]}


def run_check():
    """Exercise the production HTTP client and server without touching any configured feed."""
    try:
        with tempfile.TemporaryDirectory(prefix="rankspool-check-") as tmp:
            root = Path(tmp)
            signer, public, feed = root / "key", root / "key.pub", root / "feed"
            try:
                subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "check",
                                "-f", signer], check=True, capture_output=True, timeout=10)
            except (OSError, subprocess.SubprocessError) as exc:
                raise ValueError("Could not create a test key. Check OpenSSH ssh-keygen.") from exc
            feed.mkdir()
            _save_index(feed, _signed({}, signer, _publisher(signer)))
            try:
                httpd = server(feed, 0, public)
            except PermissionError as exc:
                raise ValueError("Loopback access was denied. Run Studio in a session that allows "
                                 "a temporary listener on 127.0.0.1.") from exc
            with httpd:
                thread = threading.Thread(target=httpd.serve_forever, args=(0.05,), daemon=True)
                thread.start()
                try:
                    return _exercise(f"http://127.0.0.1:{httpd.server_port}", root, signer, public)
                finally:
                    httpd.shutdown()
                    thread.join()
    except (OSError, HTTPException) as exc:
        raise ValueError("The local registry test failed. Check temporary storage and loopback access.") from exc

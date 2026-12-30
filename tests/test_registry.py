"""Exercise real signatures, versioned downloads and the HTTP handler without a model."""

import io
import json
import os
import shutil
import socket
import subprocess
import tempfile
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from http.client import HTTPConnection
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from rankspool import registry
from rankspool.cli import execute, main, parser
from rankspool.desktop import Desktop
from rankspool.package import pack, verify
from rankspool.registry_check import run_check
from rankspool.registry_http import Handler, _LENGTHS, _receive, push, server
from rankspool.store import Store


def make_key(path):
    subprocess.run(["ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-f", path], check=True)
    return Path(str(path) + ".pub")


@unittest.skipUnless(shutil.which("ssh-keygen"), "registry tests require OpenSSH")
class RegistryTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.directory = self.root / "published"
        self.cache = self.root / "cache"
        self.signer = self.root / "signer"
        self.public = make_key(self.signer)
        self.client = registry.Client(str(self.directory), self.public, self.cache)
        self.model = self.root / "model"
        self.model.mkdir()
        for name in ("model.safetensors", "config.json", "tokenizer.json"):
            (self.model / name).write_bytes(b"{}")
        self.adapter = self.root / "source"
        self.adapter.mkdir()
        config = {"num_layers": 1, "lora_parameters": {"rank": 1, "scale": 1, "dropout": 0}}
        (self.adapter / "adapter_config.json").write_text(json.dumps(config))
        header = {"layer.lora_" + k: {"dtype": "F32", "shape": [1, 1],
                                      "data_offsets": [4*i, 4*i+4]} for i, k in enumerate("ab")}
        raw = json.dumps(header).encode()
        raw += b" " * (-len(raw) % 8)
        (self.adapter / "adapters.safetensors").write_bytes(len(raw).to_bytes(8, "little") + raw + bytes(8))
        self.package = self.root / "pkg"
        self.info = pack(self.adapter, self.model, self.package, "calendar", "1.0.0")
        self.key = registry.publish(self.directory, self.package, self.signer, "LicenseRef-Private")
        self.index = self.directory / "index.json"

    def test_publish_fetch_and_offline_install(self):
        entry, = self.client.list()
        self.assertEqual(entry["license"], "LicenseRef-Private")
        self.assertEqual(entry["model_id"], self.info["model_id"])
        self.assertTrue(entry["publisher"].startswith("SHA256:"))
        self.assertEqual(entry["key"], self.key)
        with self.assertRaisesRegex(ValueError, "not cached"):
            self.client.fetch(self.key, offline=True)
        fetched = self.client.fetch(self.key)
        self.assertEqual(verify(fetched), self.info)
        self.directory.rename(self.root / "unavailable")
        self.assertEqual(self.client.list(offline=True), [entry])
        self.assertEqual(self.client.fetch(self.key, offline=True), fetched)
        store = Store(self.root / "home")
        self.assertEqual(store.install(fetched, self.model), self.key)
        self.assertIsNone(store.current(self.model))
        (self.model / "tokenizer.json").write_text("changed")
        with self.assertRaisesRegex(ValueError, "fingerprint"):
            store.install(fetched, self.model)
        with self.assertRaises(ValueError):
            self.client.fetch(self.key)

    def test_withdrawal_is_permanent_across_refresh_and_cached_fetch(self):
        old = self.index.read_bytes()
        self.client.fetch(self.key)
        package = self.root / "pkg2"
        pack(self.adapter, self.model, package, "calendar", "2.0.0")
        new = registry.publish(self.directory, package, self.signer, "MIT")
        self.assertEqual(len(self.client.list()), 2)
        registry.withdraw(self.directory, self.key, self.signer)
        self.assertEqual([r["key"] for r in self.client.list()], [new])
        for offline in (True, False):
            with self.assertRaisesRegex(ValueError, "withdrawn"):
                self.client.fetch(self.key, offline=offline)
        with self.assertRaisesRegex(ValueError, "already published"):
            registry.publish(self.directory, self.package, self.signer, "MIT")
        self.index.write_bytes(old)
        with self.assertRaisesRegex(ValueError, "rolled back"):
            self.client.list()
        self.assertEqual(self.client.list(offline=True)[0]["key"], new)

    def test_wrong_publisher_and_changed_index_are_rejected(self):
        other = self.root / "other"
        client = registry.Client(str(self.directory), make_key(other), self.cache)
        with self.assertRaisesRegex(ValueError, "signature"):
            client.list()
        with self.assertRaisesRegex(ValueError, "signature"):
            registry.withdraw(self.directory, self.key, other)
        self.client.list()
        self.index.write_text(self.index.read_text().replace("LicenseRef-Private", "MIT"))
        with self.assertRaisesRegex(ValueError, "signature"):
            self.client.list()
        self.assertEqual(self.client.list(offline=True)[0]["license"], "LicenseRef-Private")
        shutil.copyfile(self.index, self.client.cache / "index.json")
        with self.assertRaisesRegex(ValueError, "signature"):
            self.client.list(offline=True)

    def test_changed_manifest_and_cache_corruption_fail_closed(self):
        path = self.directory / "packages" / self.key / "skill.json"
        original = path.read_bytes()
        path.write_bytes(original + b" ")
        with self.assertRaisesRegex(ValueError, "signed release"):
            self.client.fetch(self.key)
        self.assertFalse((self.client.cache / "packages" / self.key).exists())
        path.write_bytes(original)
        package = self.client.fetch(self.key)
        (package / "adapter_config.json").write_text("{}")
        with self.assertRaises(ValueError):
            self.client.fetch(self.key, offline=True)

    def test_boundary_validation(self):
        for url in ("http://example.com", "https://name@host", "file:///tmp/feed", ""):
            with self.assertRaises(ValueError):
                registry.Client(url, self.public, self.cache)
        for key in ("../escape@1.0.0", "calendar@1.0.0/..", "x@../1.0.0"):
            with self.assertRaises(ValueError):
                self.client.fetch(key)
        with self.assertRaisesRegex(ValueError, "license"):
            registry.publish(self.directory, self.package, self.signer, "bad\nlicense")
        with self.assertRaisesRegex(ValueError, "outside"):
            registry.publish(self.package / "nested", self.package, self.signer, "MIT")
        with patch.dict(registry._LIMITS, {"adapters.safetensors": 10}):
            with self.assertRaisesRegex(ValueError, "size limit"):
                self.client.fetch(self.key)
        (self.client.cache / "packages" / self.key).symlink_to(self.package)
        with self.assertRaisesRegex(ValueError, "symlinks"):
            self.client.fetch(self.key)

    def test_cli_fetch_installs_without_activation(self):
        cli = parser()

        def run(*argv):
            args = cli.parse_args(["--home", str(self.root / "home"), "registry", *map(str, argv)])
            return execute(args)

        client = ("--url", self.directory, "--public-key", self.public)
        self.assertEqual(json.loads(run("list", *client))[0]["key"], self.key)
        self.assertEqual(run("fetch", self.key, *client, "--model", self.model), "Installed " + self.key)
        self.assertEqual(Store(self.root / "home").installed(), [(self.key, False)])
        run("withdraw", self.key, "--directory", self.directory, "--signing-key", self.signer)
        self.assertEqual(json.loads(run("list", *client)), [])

    def test_cli_offline_fetch_errors_and_recovery(self):
        home = self.root / "home"

        def run(*argv, error=None):
            out, err = io.StringIO(), io.StringIO()
            with redirect_stdout(out), redirect_stderr(err):
                code = main(["--home", str(home), "registry", *argv,
                             "--url", str(self.directory), "--public-key", str(self.public)])
            self.assertEqual(code, 1 if error else 0, err.getvalue())
            self.assertEqual(err.getvalue(), f"rankspool: {error}\n" if error else "")
            if error:
                self.assertEqual(out.getvalue(), "")
            return out.getvalue().strip()

        def offline(*argv, error=None):
            with patch.object(registry.Client, "_download", side_effect=AssertionError("offline read")):
                return run(*argv, "--offline", error=error)

        offline("fetch", self.key, error="No verified registry index cached")
        listing = run("list")
        self.assertEqual(json.loads(listing)[0]["key"], self.key)
        offline("fetch", self.key, error="Package is not cached")
        offline("fetch", "calendar@9.0.0", error="Unknown or withdrawn release")

        path = run("fetch", self.key)
        self.assertEqual(offline("list"), listing)
        self.assertEqual(offline("fetch", self.key), path)
        self.assertEqual(verify(Path(path)), self.info)
        self.assertEqual(Store(home).installed(), [])

        registry.withdraw(self.directory, self.key, self.signer)
        self.assertEqual(offline("fetch", self.key), path)
        self.assertEqual(json.loads(run("list")), [])
        offline("fetch", self.key, error="Unknown or withdrawn release")

    def test_studio_shares_signed_feed_cache_and_store(self):
        studio = Desktop(self.root / "studio", self.model, self.root / "no-run")
        settings = {"RANKSPOOL_FEED": str(self.directory), "RANKSPOOL_KEY": str(self.public)}
        with patch.dict(os.environ, settings):
            result, = studio.handle({"action": "registry"})
            self.assertEqual(result["key"], self.key)
            state = studio.handle({"action": "fetch", "key": self.key})
            self.assertTrue(state["registry"])
            self.assertEqual(studio.store.installed(), [(self.key, False)])
            registry.withdraw(self.directory, self.key, self.signer)
            self.assertEqual(studio.handle({"action": "registry"}), [])
            with self.assertRaisesRegex(ValueError, "withdrawn"):
                studio.handle({"action": "fetch", "key": self.key, "offline": True})
            self.assertEqual(studio.store.installed(), [(self.key, False)])

    def _connect_to(self, server_info):
        def connect(connection):
            client, remote = socket.socketpair()
            client.settimeout(5)
            connection.sock = client
            def handle():
                with remote:
                    Handler(remote, ("127.0.0.1", 1), server_info)
            thread = threading.Thread(target=handle, daemon=True)
            thread.start()
            self.addCleanup(thread.join, 2)
        return connect

    def test_http_over_socket_pairs(self):
        # Exercise urllib, HTTP framing and the real handler even in sandboxes that deny bind().
        server_info = SimpleNamespace(directory=self.directory, publisher=self.client.public)
        connect = self._connect_to(server_info)
        client = registry.Client("http://127.0.0.1:8766", self.public, self.cache)
        with patch.object(HTTPConnection, "connect", connect), patch.object(Handler, "log_message"):
            self.assertEqual(verify(client.fetch(self.key)), self.info)
            package = self.root / "second"
            info = pack(self.adapter, self.model, package, "calendar", "2.0.0")
            new_key = push(client.url, self.signer, package=package, license_id="MIT")
            self.assertEqual(verify(client.fetch(new_key)), info)
            push(client.url, self.signer, withdrawal=self.key)
            self.assertEqual([item["key"] for item in client.list()], [new_key])
            server_info.publisher = None
            request = HTTPConnection("127.0.0.1")
            request.request("PUT", "/index.json")
            with request.getresponse() as response:
                self.assertEqual(response.status, 405)
                response.read()
            request.close()
            self.assertEqual([item["key"] for item in client.list()], [new_key])
            for path in ("/.lock", "/../signer", "/packages/../skill.json",
                         f"/packages/{self.key}/skill.json", "/"):
                request = HTTPConnection("127.0.0.1")
                request.request("GET", path)
                with request.getresponse() as response:
                    self.assertEqual(response.status, 404)
                    response.read()
                request.close()

    def test_registry_check_over_socket_pairs(self):
        httpd = MagicMock(server_port=8766)

        def local_server(directory, port, public):
            self.assertEqual(port, 0)
            httpd.directory = directory
            httpd.publisher = registry._public(public)[0]
            self.assertNotEqual(httpd.publisher, self.client.public)
            return httpd

        with patch("rankspool.registry_check.server", local_server), \
                patch.object(HTTPConnection, "connect", self._connect_to(httpd)), \
                patch.object(Handler, "log_message"):
            result = run_check()
        self.assertTrue(result["ok"])
        self.assertEqual(result["package"], "registry-check@1.0.0")
        self.assertEqual(len(result["checks"]), 5)
        httpd.shutdown.assert_called_once()
        self.assertFalse(httpd.directory.parent.exists())

    def test_registry_check_reports_denied_loopback_and_cleans_up(self):
        with patch("rankspool.registry_check.server", side_effect=PermissionError("internal")) as bind:
            with self.assertRaisesRegex(ValueError, "Loopback access was denied"):
                run_check()
        self.assertFalse(bind.call_args.args[0].parent.exists())

    def test_upload_checks_signed_transition_and_payload(self):
        original = self.index.read_bytes()
        old = json.loads(original)["releases"]
        public = self.client.public
        other = self.root / "other"
        other_public = registry._public(make_key(other))[0]
        new = old | {"calendar@2.0.0": old[self.key]}
        release = registry._signed(new, self.signer, public)
        tampered = {self.key: old[self.key] | {"license": "MIT"}}
        withdrawn = {self.key: old[self.key] | {"withdrawn": True}}
        for raw, payload in (
            (registry._signed(withdrawn, other, other_public), b""),
            (registry._signed(tampered, self.signer, public), b""),
            (registry._signed({}, self.signer, public), b""),
            (original, b""),
            (release, b""),
            (release, b"xyz"),
        ):
            frame = _LENGTHS.pack(len(raw), *([int(bool(payload))] * 3)) + raw + payload
            with self.assertRaises(ValueError):
                _receive(self.directory, public, io.BytesIO(frame), len(frame))
            self.assertEqual(self.index.read_bytes(), original)
            self.assertFalse((self.directory / "packages" / "calendar@2.0.0").exists())

    def test_live_loopback(self):
        try:
            httpd = server(self.directory, 0)
        except PermissionError:
            self.skipTest("Sandbox denied binding loopback")
        with httpd, patch.object(Handler, "log_message"):
            thread = threading.Thread(target=httpd.serve_forever, daemon=True)
            thread.start()
            try:
                url = f"http://127.0.0.1:{httpd.server_port}"
                client = registry.Client(url, self.public, self.cache)
                self.assertEqual(verify(client.fetch(self.key)), self.info)
            finally:
                httpd.shutdown()
                thread.join(2)
        with patch.object(Handler, "log_message"):
            self.assertTrue(run_check()["ok"])

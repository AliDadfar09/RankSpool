"""Loopback feed. Optional PUT accepts one signed, append-only change per request."""

import shutil
import struct
import tempfile
from http.client import HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.request import Request

from .package import _parse
from .registry import (
    _INDEX, _LIMITS, _SMALL, Client, _check_index, _commit, _locked, _package,
    _public, _read_index, _save_index, publish, withdraw,
)

# Index, manifest, config and weights lengths in bytes, followed by their contents.
# There are no file names or archive paths in the upload body.
_LENGTHS = struct.Struct(">4I")
_TYPE = "application/vnd.rankspool.update.v1"


def push(url, signing_key, *, package=None, license_id=None, withdrawal=None):
    """Sign the next index locally. Only the index and optional new adapter leave the client."""
    with tempfile.TemporaryDirectory() as tmp:
        client = Client(url, Path(str(signing_key) + ".pub"), Path(tmp))
        if not client.opener:
            raise ValueError("Use --directory for local publication")
        client.list()
        paths = [client.cache / _INDEX]
        if withdrawal is None:
            key = publish(client.cache, package, signing_key, license_id)
            paths.extend(_package(client.cache, key) / name for name in _LIMITS)
        else:
            key = withdrawal
            withdraw(client.cache, key, signing_key)
        sizes = [path.stat().st_size for path in paths]
        frame = _LENGTHS.pack(*sizes, *([0] * (4 - len(sizes))))

        def body():
            yield frame
            for path in paths:
                with path.open("rb") as source:
                    while chunk := source.read(65536):
                        yield chunk

        request = Request(f"{client.url}/{_INDEX}", data=body(), method="PUT",
                          headers={"Content-Length": str(len(frame) + sum(sizes)),
                                   "Content-Type": _TYPE})
        try:
            with client.opener.open(request, timeout=30) as response:
                if response.status != 204:
                    raise ValueError("Unexpected registry response. Check the feed before retrying.")
        except HTTPException as exc:
            raise ValueError("Upload interrupted. Check the feed before retrying.") from exc
        return key


def _receive(directory, public, stream, size):
    header = stream.read(_LENGTHS.size)
    if len(header) != _LENGTHS.size:
        raise ValueError("Missing upload header")
    length, *sizes = _LENGTHS.unpack(header)
    if (size != len(header) + length + sum(sizes) or not 0 < length <= _SMALL
            or any(n > limit for n, limit in zip(sizes, _LIMITS.values()))):
        raise ValueError("Invalid upload size")
    raw = stream.read(length)
    if len(raw) != length:
        raise ValueError("Truncated index")
    releases = _check_index(raw, public)
    previous = _read_index(directory, public)
    changed = set(previous) ^ set(releases)
    changed.update(key for key in previous if previous[key] != releases.get(key))
    if len(changed) != 1 or not changed <= releases.keys():
        raise ValueError("Expected one new or withdrawn version")
    key, = changed
    record = releases[key]
    if key in previous:
        if any(sizes) or previous[key]["withdrawn"] or record != previous[key] | {"withdrawn": True}:
            raise ValueError("Existing versions are immutable")
    elif record["withdrawn"] or not all(sizes):
        raise ValueError("Missing package")

    # Do not hold the publishing lock while receiving the potentially large payload.
    with tempfile.TemporaryDirectory(dir=directory) as tmp:
        staged = Path(tmp) / "package"
        if not record["withdrawn"]:
            staged.mkdir()
            for name, remaining in zip(_LIMITS, sizes):
                with (staged / name).open("xb") as output:
                    while remaining:
                        block = stream.read(min(remaining, 65536))
                        if not block:
                            raise ValueError("Truncated package")
                        output.write(block)
                        remaining -= len(block)
        with _locked(directory):
            if previous != _read_index(directory, public):
                raise ValueError("Registry changed during upload")
            if record["withdrawn"]:
                _save_index(directory, raw)
            else:
                _commit(directory, raw, key, record, staged)


def _asset(directory, path):
    index = directory / _INDEX
    if index.is_symlink() or not index.is_file() or index.stat().st_size > _SMALL:
        raise ValueError("Missing registry index")
    if path == "/" + _INDEX:
        return index
    prefix, folder, key, file = path.split("/")
    if prefix or folder != "packages" or file not in _LIMITS:
        raise ValueError("Unknown asset")
    entry = _parse(index.read_bytes())["releases"][key]
    if entry["withdrawn"] is not False:
        raise ValueError("Withdrawn")
    asset = _package(directory, key) / file
    if asset.is_symlink() or not asset.is_file() or asset.stat().st_size > _LIMITS[file]:
        raise ValueError("Expected a regular file")
    return asset


class Handler(BaseHTTPRequestHandler):
    def do_PUT(self):
        if self.path != "/" + _INDEX or not self.server.publisher:
            self.send_error(405)
            return
        try:
            if ("Transfer-Encoding" in self.headers or self.headers.get("Content-Type") != _TYPE
                    or len(self.headers.get_all("Content-Length", [])) != 1):
                raise ValueError("Expected a fixed-length registry update")
            self.connection.settimeout(30)
            _receive(self.server.directory, self.server.publisher, self.rfile,
                     int(self.headers["Content-Length"]))
        except (ValueError, OSError):
            self.send_error(400, "Registry update refused")
            return
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        try:
            asset = _asset(self.server.directory, self.path)
            size = asset.stat().st_size
            stream = asset.open("rb")
        except (KeyError, TypeError, OSError, ValueError):
            self.send_error(404)
            return
        with stream:
            self.send_response(200)
            mime = "application/json" if asset.suffix == ".json" else "application/octet-stream"
            self.send_header("Content-Type", mime)
            self.send_header("Content-Length", str(size))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            shutil.copyfileobj(stream, self.wfile)


def server(directory, port, public_key=None):
    if not 0 <= port <= 65535:
        raise ValueError("Port must be between 0 and 65535")
    _asset(directory, "/" + _INDEX)
    public = _public(public_key)[0] if public_key else None
    if public:
        _read_index(directory, public)
    httpd = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    httpd.directory = directory
    httpd.publisher = public
    return httpd

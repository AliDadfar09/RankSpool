"""Verify the downloadable Studio page without loading models or contacting GitHub."""

import base64
import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from html.parser import HTMLParser
from pathlib import Path

from examples import preview

UI = Path(__file__).resolve().parents[1] / "rankspool/ui"


class Page(HTMLParser):
    def __init__(self, source):
        super().__init__()
        self.tags = []
        self.scripts = []
        self.css = []
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def handle_data(self, data):
        if self.lasttag == "script" and data.strip():
            self.scripts.append(data)
        if self.lasttag == "style" and data.strip():
            self.css.append(data)


class PreviewTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.ui = self.root / "rankspool/ui"
        shutil.copytree(UI, self.ui)
        self.output = preview.build(self.root)
        self.data = self.output.read_bytes()
        self.html = self.data.decode("utf-8")
        self.page = Page(self.html)

    def test_exact_script_order_styles_and_dom_before_startup(self):
        template = (UI / "index.html").read_text(encoding="utf-8")
        original = Page(template)
        scripts = [attrs["src"] for tag, attrs in original.tags if tag == "script"]
        self.assertEqual(self.page.scripts, [(UI / file).read_text(encoding="utf-8") for file in scripts])
        self.assertEqual(self.page.css, [(UI / "studio.css").read_text(encoding="utf-8")])
        self.assertEqual(self.html.split("<body>")[1].split("<script>")[0].strip(),
                         template.split("<body>")[1].split("</body>")[0].strip())
        self.assertTrue(self.html.rstrip().endswith("</script>\n  </body>\n</html>"))
        self.assertTrue(all(not attrs for tag, attrs in self.page.tags if tag == "script"))

    def test_no_external_assets_and_only_hashed_scripts(self):
        policies = []
        for tag, attrs in self.page.tags:
            self.assertNotIn(tag, {"link", "iframe", "object", "embed", "base"})
            self.assertFalse({"src", "href", "srcset", "poster", "background"}.intersection(attrs))
            self.assertFalse(any(name.startswith("on") for name in attrs))
            if tag == "meta" and "http-equiv" in attrs:
                self.assertEqual(attrs["http-equiv"], "Content-Security-Policy")
                policies.append(attrs["content"])
        self.assertNotRegex(self.page.css[0], r"(?i)@import\b|\burl\s*\(")
        policy, = policies
        self.assertLess(self.html.index(policy), self.html.index("<style>"))
        hashes = ["'sha256-" + base64.b64encode(hashlib.sha256(script.encode()).digest()).decode() + "'"
                  for script in self.page.scripts]
        directives = [directive.split() for directive in policy.split(";")]
        self.assertEqual({name: sources for name, *sources in directives}, {
            "default-src": ["'none'"], "base-uri": ["'none'"], "form-action": ["'none'"],
            "script-src": hashes, "script-src-attr": ["'none'"], "style-src": ["'unsafe-inline'"],
            "img-src": ["data:"], "connect-src": ["https://api.github.com"],
        })
        self.assertEqual(len(directives), 8)

    def test_reproducible_single_file_even_with_crlf_checkout(self):
        self.assertEqual(self.output, self.root / "dist/RankSpool-Studio.html")
        self.assertEqual(list(self.output.parent.iterdir()), [self.output])
        for file in self.ui.iterdir():
            if file.suffix in {".js", ".css", ".html"}:
                file.write_bytes(file.read_text(encoding="utf-8").replace("\n", "\r\n").encode())
        self.assertEqual(preview.build(self.root).read_bytes(), self.data)

    def test_unreviewed_resources_and_unsafe_inputs_preserve_previous_output(self):
        for name, extra in (("snapshot.js", "</ScRiPt><script>unexpected()</script>"),
                            ("studio.css", '@import "elsewhere.css"'),
                            ("studio.css", "</style><script>alert()</script>"),
                            ("index.html", '<img src="https://example.org/image.png">'),
                            ("index.html", '<script defer src="other.js"></script>')):
            with self.subTest(name=name, extra=extra):
                path = self.ui / name
                original = path.read_bytes()
                path.write_bytes(original + extra.encode())
                with self.assertRaises(ValueError):
                    preview.build(self.root)
                self.assertEqual(self.output.read_bytes(), self.data)
                path.write_bytes(original)
        script = self.ui / "studio.js"
        script.unlink()
        script.symlink_to(UI / "studio.js")
        with self.assertRaises(ValueError):
            preview.build(self.root)
        self.assertEqual(self.output.read_bytes(), self.data)

    @unittest.skipUnless(shutil.which("node"), "Node is required to exercise browser startup")
    def test_inline_scripts_render_first_view_without_storage_or_fetch(self):
        # A DOM substitute tests startup logic only. The HTML assertions above cover script placement.
        check = r"""
        const assert = require('node:assert/strict');
        const vm = require('node:vm');
        const scripts = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
        const nodes = new Map(), requests = [];
        function element(id) {
          if (!nodes.has(id)) nodes.set(id, {
            value: '', innerHTML: '', textContent: '',
            getContext: () => new Proxy({}, {get: () => () => {}}),
          });
          return nodes.get(id);
        }
        const context = vm.createContext({
          window: {addEventListener() {}, scrollTo() {}},
          document: {getElementById: element, querySelector: element, addEventListener() {}},
          fetch: (url) => {requests.push(url); throw Error('Network disabled');},
          URLSearchParams, AbortSignal, AbortController, setTimeout, clearTimeout,
        });
        for (const script of scripts) vm.runInContext(script, context);
        setImmediate(() => {
          assert.match(element('page').innerHTML, /GitHub Radar/);
          assert.equal(element('count').textContent, context.window.snapshot.items.length+' repositories');
          assert.match(element('grid').innerHTML, /huggingface\/peft/);
          assert.equal(context.window.finderExamples.length, 2);
          assert.deepEqual(requests, []);
        });
        """
        subprocess.run(["node", "-e", check], input=json.dumps(self.page.scripts),
                       text=True, check=True, timeout=15)

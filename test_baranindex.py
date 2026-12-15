#!/usr/bin/env python3
"""Offline tests for baranindex. Run: python3 -m unittest -v"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import baranindex  # noqa: E402

FILES = {
    "src/auth.py": (
        "import utils\n\n"
        "def login_user(name):\n    return name\n\n"
        "class Session:\n    pass\n"),
    "src/utils.py": (
        "def helper(x):\n    return x + 1\n"),
    "src/api.py": (
        "from auth import Session\n\n"
        "def handle_login(req):\n    return Session()\n"),
    "web/app.js": (
        "import { helper } from '../src/utils.js';\n"
        "function renderLogin() { return helper(1); }\n"),
    "README.md": "# Auth Guide\n\nHow login works.\n",
}


class IndexTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        for rel, content in FILES.items():
            path = os.path.join(self.tmp, rel)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(content)
        self.index = baranindex.build_index(self.tmp)

    def test_files_and_symbols(self):
        files = self.index["files"]
        self.assertEqual(len(files), 5)
        self.assertIn("login_user", files["src/auth.py"]["symbols"])
        self.assertIn("Session", files["src/auth.py"]["symbols"])
        self.assertIn("renderLogin", files["web/app.js"]["symbols"])

    def test_edges_resolved(self):
        edges = self.index["edges"]
        self.assertIn("src/utils.py", edges["src/auth.py"])
        self.assertIn("src/auth.py", edges["src/api.py"])

    def test_query_login(self):
        hits = baranindex.query_index(self.index, ["login"])
        files = [h["file"] for h in hits]
        self.assertIn("src/auth.py", files)
        top = hits[0]
        self.assertTrue(any("login" in s.lower()
                            for s in top["symbols"]))

    def test_stats_hubs(self):
        st = baranindex.stats_index(self.index)
        self.assertEqual(st["files"], 5)
        self.assertGreaterEqual(st["symbols"], 6)
        hub_names = [h["file"] for h in st["hubs"]]
        self.assertIn("src/utils.py", hub_names)

    def test_deps(self):
        deps = baranindex.deps_of(self.index, "src/auth.py")
        self.assertIn("src/utils.py", deps["imports_files"])
        self.assertIn("src/api.py", deps["imported_by"])


class CliTests(unittest.TestCase):
    def test_cli_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            for rel, content in FILES.items():
                path = os.path.join(tmp, rel)
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8") as fh:
                    fh.write(content)
            out = os.path.join(tmp, "idx.json")
            cli = os.path.join(HERE, "baranindex.py")
            proc = subprocess.run(
                [sys.executable, cli, "index", tmp, "--out", out],
                capture_output=True, text=True, timeout=60)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            proc = subprocess.run(
                [sys.executable, cli, "query", "login", "--index", out,
                 "--json"], capture_output=True, text=True, timeout=60)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            hits = json.loads(proc.stdout)
            self.assertTrue(any(h["file"].endswith("auth.py")
                                for h in hits))


if __name__ == "__main__":
    unittest.main()

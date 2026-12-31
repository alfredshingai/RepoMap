import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from repomap.graph import analyze
from repomap.report import build_report
from repomap.htmlview import build_html


def write_tree(root, files):
    for rel, content in files.items():
        path = os.path.join(root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)


class Workspace:
    def __init__(self, files):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        write_tree(self.root, files)
        self.data = analyze(self.root, name="fixture")

    def node(self, path):
        return next(n for n in self.data["nodes"] if n["path"] == path)

    def entries(self, kind):
        return {e["path"]: e for e in self.data["entries"][kind]}

    def by_reason(self, kind, path):
        return self.entries(kind).get(path)

    def close(self):
        self.tmp.cleanup()


class JsTsTests(unittest.TestCase):
    def setUp(self):
        self.files = {
            "package.json": json.dumps({
                "name": "demo",
                "main": "src/index.ts",
                "module": "dist/out.js",
                "exports": {".": {"import": "./src/index.ts"}},
                "bin": {"tool": "bin/cli.js"},
                "scripts": {"start": "tsx src/server.tsx"},
            }),
            "tsconfig.json": json.dumps({
                "compilerOptions": {"baseUrl": ".", "paths": {"@/*": ["src/*"]}}
            }),
            "src/index.ts": "import './api';\nexport * from './util';\n",
            "src/api.ts": "import { db } from '@/db';\nimport './util';\nimport './nope';\n",
            "src/util.ts": "import './api';\nexport const u = 1;\n",
            "src/db/index.ts": "export const db = 1;\n",
            "src/server.tsx": "import './index';\nimport { createRoot } from 'react-dom/client';\ncreateRoot(document.body);\n",
            "bin/cli.js": "#!/usr/bin/env node\nrequire('../src/util.js');\n",
            "dist/out.js": "export const out = 1;\n",
            "node_modules/foo/index.js": "require('../../src/index');\n",
        }
        self.ws = Workspace(self.files)

    def tearDown(self):
        self.ws.close()

    def test_imports_and_aliases(self):
        self.assertEqual(self.ws.node("src/index.ts")["imports"], ["src/api.ts", "src/util.ts"])
        self.assertEqual(self.ws.node("src/api.ts")["imports"], ["src/db/index.ts", "src/util.ts"])
        self.assertEqual(self.ws.node("src/api.ts")["missing"], ["./nope"])
        self.assertEqual(self.ws.node("src/server.tsx")["imports"], ["src/index.ts"])
        self.assertEqual(self.ws.node("bin/cli.js")["imports"], ["src/util.ts"])
        self.assertNotIn("node_modules/foo/index.js", [n["path"] for n in self.ws.data["nodes"]])
        self.assertNotIn("dist/out.js", [n["path"] for n in self.ws.data["nodes"]])

    def test_declared_entries(self):
        declared = self.ws.entries("declared")
        self.assertIn("src/index.ts", declared)
        reasons = " ".join(declared["src/index.ts"]["reasons"])
        self.assertIn("package.json main", reasons)
        self.assertIn("exports", reasons)
        self.assertIn("bin/cli.js", declared)
        unresolved = [e for e in self.ws.data["entries"]["declared"] if e.get("path") is None]
        self.assertTrue(any(e.get("target") == "dist/out.js" for e in unresolved))

    def test_likely_entries(self):
        likely = self.ws.entries("likely")
        self.assertIn("src/server.tsx", likely)
        reasons = " ".join(likely["src/server.tsx"]["reasons"])
        self.assertIn("script", reasons)
        self.assertIn("createRoot", reasons)
        self.assertNotIn("src/index.ts", likely)

    def test_cycles(self):
        self.assertEqual(self.ws.data["cycles"], [["src/api.ts", "src/util.ts"]])

    def test_reading_order_starts_at_entries(self):
        order = [item["path"] for item in self.ws.data["reading_order"]]
        self.assertEqual(order[0], "bin/cli.js")
        self.assertIn("src/index.ts", order[:3])
        self.assertIn("src/db/index.ts", order)
        self.assertEqual(len(order), len(set(order)))

    def test_summary(self):
        s = self.ws.data["summary"]
        self.assertEqual(s["files"], 6)
        self.assertEqual(s["edges"], 7)
        self.assertEqual(s["unresolved"], 1)
        self.assertEqual(s["entry_points"]["declared"], 3)

    def test_report_and_html(self):
        report = build_report(self.ws.data)
        self.assertIn("## Entry points", report)
        self.assertIn("src/index.ts", report)
        self.assertIn("## Import cycles", report)
        html = build_html(self.ws.data)
        self.assertIn("const DATA = {", html)
        self.assertIn("src/api.ts", html)
        self.assertNotIn("/*__DATA__*/", html)


class PythonTests(unittest.TestCase):
    def setUp(self):
        files = {
            "pyproject.toml": (
                "[project]\nname = \"demo\"\nversion = \"1.0\"\n"
                "[project.scripts]\ndemo = \"demo.cli:main\"\n"
            ),
            "src/demo/__init__.py": "from .core import run\n",
            "src/demo/cli.py": (
                "import requests\n"
                "from .core import run\n"
                "from demo.helpers import x\n"
                "from .missing import nope\n"
                "if __name__ == '__main__':\n    run()\n"
            ),
            "src/demo/core.py": "from . import helpers\nfrom .utils import thing\n",
            "src/demo/utils.py": "from .core import run\n",
            "src/demo/helpers.py": "x = 1\n",
            "run.py": "from demo.cli import main\n",
            "tests/test_cli.py": "from demo.cli import main\n",
            "venv/lib/site.py": "from demo.cli import main\n",
        }
        self.ws = Workspace(files)

    def tearDown(self):
        self.ws.close()

    def test_python_edges(self):
        self.assertEqual(
            self.ws.node("src/demo/cli.py")["imports"],
            ["src/demo/core.py", "src/demo/helpers.py"],
        )
        self.assertEqual(self.ws.node("src/demo/cli.py")["missing"], [".missing"])
        self.assertEqual(self.ws.node("src/demo/core.py")["imports"], ["src/demo/helpers.py", "src/demo/utils.py"])
        self.assertEqual(self.ws.node("src/demo/utils.py")["imports"], ["src/demo/core.py"])
        self.assertEqual(self.ws.node("src/demo/__init__.py")["imports"], ["src/demo/core.py"])
        self.assertEqual(self.ws.node("run.py")["imports"], ["src/demo/cli.py"])
        paths = [n["path"] for n in self.ws.data["nodes"]]
        self.assertNotIn("venv/lib/site.py", paths)

    def test_python_declared_and_cycle(self):
        declared = self.ws.entries("declared")
        self.assertIn("src/demo/cli.py", declared)
        self.assertIn("demo.cli:main", " ".join(declared["src/demo/cli.py"]["reasons"]))
        self.assertEqual(self.ws.data["cycles"], [["src/demo/core.py", "src/demo/utils.py"]])


class PolyglotTests(unittest.TestCase):
    def setUp(self):
        files = {
            "go.mod": "module example.com/app\n\ngo 1.22\n",
            "cmd/server/main.go": "package main\nimport (\n\"fmt\"\n\"example.com/app/internal/store\"\n)\nfunc main(){ fmt.Println(store.X) }\n",
            "internal/store/store.go": "package store\nimport \"example.com/app/internal/util\"\nvar X = util.Y\n",
            "internal/util/util.go": "package util\nvar Y = 1\n",
            "Cargo.toml": "[[bin]]\nname = \"tool\"\npath = \"src/main.rs\"\n",
            "src/main.rs": "mod cli;\nuse crate::core::engine::run;\nfn main(){ run(); }\n",
            "src/cli.rs": "use super::core::engine;\nuse serde::Serialize;\npub struct Start;\n",
            "src/core/mod.rs": "pub mod engine;\n",
            "src/core/engine.rs": "use crate::cli::Start;\npub fn run(){}\n",
            "src/main/java/com/acme/App.java": "package com.acme;\nimport com.acme.util.Helper;\npublic class App { public static void main(String[] a){ new Helper(); } }\n",
            "src/main/java/com/acme/util/Helper.java": "package com.acme.util;\npublic class Helper {}\n",
            "lib/app.rb": "require_relative 'app/helper'\n",
            "lib/app/helper.rb": "class Helper; end\n",
            "bin/run.rb": "#!/usr/bin/env ruby\nrequire_relative '../lib/app'\n",
            "index.php": "<?php\nrequire __DIR__ . '/lib/foo.php';\n",
            "lib/foo.php": "<?php\nnamespace Lib;\nclass Foo {}\n",
            "main.c": "#include \"util.h\"\nint main(void){ return 0; }\n",
            "util.h": "#ifndef UTIL_H\n#define UTIL_H\n#endif\n",
            "src/Program.cs": "using Acme.Utils;\nnamespace Acme.App { class Program { static void Main(){} } }\n",
            "src/Utils.cs": "namespace Acme.Utils { class Tools {} }\n",
            "lib/main.dart": "import 'src/app.dart';\nvoid main(){}\n",
            "lib/src/app.dart": "class App {}\n",
            "main.tf": "resource \"x\" \"y\" {}\n",
        }
        self.ws = Workspace(files)

    def tearDown(self):
        self.ws.close()

    def test_go(self):
        self.assertEqual(self.ws.node("cmd/server/main.go")["imports"], ["internal/store/store.go"])
        self.assertEqual(self.ws.node("internal/store/store.go")["imports"], ["internal/util/util.go"])
        self.assertEqual(len(self.ws.node("internal/store/store.go")["missing"]), 0)
        self.assertIn("cmd/server/main.go", self.ws.entries("likely"))
        self.assertIn("Declares func main()", " ".join(self.ws.entries("likely")["cmd/server/main.go"]["reasons"]))

    def test_rust(self):
        self.assertEqual(self.ws.node("src/main.rs")["imports"], ["src/cli.rs", "src/core/engine.rs"])
        self.assertEqual(self.ws.node("src/cli.rs")["imports"], ["src/core/engine.rs"])
        self.assertEqual(self.ws.node("src/core/mod.rs")["imports"], ["src/core/engine.rs"])
        self.assertEqual(self.ws.node("src/core/engine.rs")["imports"], ["src/cli.rs"])
        self.assertIn("src/main.rs", self.ws.entries("declared"))
        self.assertIn(["src/cli.rs", "src/core/engine.rs"], self.ws.data["cycles"])

    def test_java(self):
        self.assertEqual(self.ws.node("src/main/java/com/acme/App.java")["imports"], ["src/main/java/com/acme/util/Helper.java"])
        self.assertIn("src/main/java/com/acme/App.java", self.ws.entries("likely"))

    def test_ruby(self):
        self.assertEqual(self.ws.node("lib/app.rb")["imports"], ["lib/app/helper.rb"])
        self.assertEqual(self.ws.node("bin/run.rb")["imports"], ["lib/app.rb"])

    def test_php(self):
        self.assertEqual(self.ws.node("index.php")["imports"], ["lib/foo.php"])
        self.assertIn("index.php", self.ws.entries("likely"))

    def test_c_and_csharp_and_dart(self):
        self.assertEqual(self.ws.node("main.c")["imports"], ["util.h"])
        self.assertIn("main.c", self.ws.entries("likely"))
        self.assertEqual(self.ws.node("src/Program.cs")["imports"], ["src/Utils.cs"])
        self.assertIn("src/Program.cs", self.ws.entries("likely"))
        self.assertEqual(self.ws.node("lib/main.dart")["imports"], ["lib/src/app.dart"])
        self.assertIn("lib/main.dart", self.ws.entries("likely"))

    def test_inventory_excludes_tf_and_includes_all_langs(self):
        paths = [n["path"] for n in self.ws.data["nodes"]]
        self.assertNotIn("main.tf", paths)
        self.assertGreaterEqual(len(self.ws.data["summary"]["languages"]), 8)


class LimitsTests(unittest.TestCase):
    def test_truncation_note(self):
        files = {f"src/f{i}.ts": "export const x = 1;\n" for i in range(5)}
        tmp = tempfile.TemporaryDirectory()
        write_tree(tmp.name, files)
        try:
            data = analyze(tmp.name, max_files=2)
            self.assertTrue(data["summary"]["truncated"])
            self.assertEqual(len(data["nodes"]), 2)
            self.assertTrue(any("first 2" in n for n in data["notes"]))
        finally:
            tmp.cleanup()

    def test_empty_repo(self):
        tmp = tempfile.TemporaryDirectory()
        write_tree(tmp.name, {"README.md": "hello\n"})
        try:
            data = analyze(tmp.name)
            self.assertEqual(data["nodes"], [])
            report = build_report(data)
            self.assertIn("Reading order", report)
            build_html(data)
        finally:
            tmp.cleanup()

    def test_reading_order_seeds_hubs_when_entries_only_in_examples(self):
        files = {
            "examples/demo.js": "require('../src/core.js');\nserver.listen(3000);\n",
            "src/core.js": "require('./util.js');\n",
            "src/util.js": "require('./core.js');\n",
            "src/other.js": "require('./core.js');\n",
        }
        tmp = tempfile.TemporaryDirectory()
        write_tree(tmp.name, files)
        try:
            data = analyze(tmp.name, budget=4)
            order = [x["path"] for x in data["reading_order"]]
            self.assertEqual(len(order), 3)
            self.assertEqual(order[0], "src/core.js")
            self.assertNotIn("examples/demo.js", order)
            self.assertTrue(any("core hubs" in n for n in data["notes"]))
        finally:
            tmp.cleanup()

    def test_reading_order_respects_budget_with_many_roots(self):
        tmp = tempfile.TemporaryDirectory()
        write_tree(tmp.name, {f"packages/p{i}/index.ts": "export const x = 1;\n" for i in range(6)})
        try:
            data = analyze(tmp.name, budget=3)
            self.assertEqual(len(data["reading_order"]), 3)
        finally:
            tmp.cleanup()


if __name__ == "__main__":
    unittest.main()

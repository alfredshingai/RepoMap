"""Import extraction and resolution for the supported languages."""

import ast
import json
import os
import posixpath
import re

JS_EXTS = ("ts", "tsx", "js", "jsx", "mts", "cts", "mjs", "cjs", "d.ts")

JS_IMPORT_RE = re.compile(
    r"(?<![\w$.])import\s+(?:type\s+)?(?:[\w*{}$,\s]+?\s+from\s+)?['\"]([^'\"]+)['\"]"
)
JS_EXPORT_RE = re.compile(
    r"(?<![\w$.])export\s+(?:type\s+)?(?:\*(?:\s+as\s+\w+)?|\{[^}]*\})\s+from\s*['\"]([^'\"]+)['\"]"
)
JS_REQUIRE_RE = re.compile(r"\b(?:require|import)\s*\(\s*['\"]([^'\"]+)['\"]\s*\)")

PY_IMPORT_LINE = re.compile(r"^\s*import\s+(.+)$")
PY_FROM_LINE = re.compile(r"^\s*from\s+(\.*)([\w.]*)\s+import\s+\(?(.+?)\)?\s*$")

GO_BLOCK = re.compile(r"\bimport\s*\((.*?)\)", re.S)
GO_SINGLE = re.compile(r"\bimport\s+(?:[\w.]+\s+)?(?:\"([^\"]+)\"|`([^`]+)`)")
GO_SPEC = re.compile(r"[\"`]([^\"`]+)[\"`]")

RUST_MOD = re.compile(r"(?m)^\s*(?:pub(?:\([^)]*\))?\s+)?mod\s+([A-Za-z_]\w*)\s*;")
RUST_USE = re.compile(r"(?m)^\s*(?:pub(?:\([^)]*\))?\s+)?use\s+([^;]+);")

JAVA_IMPORT = re.compile(r"(?m)^\s*import\s+(?:static\s+)?([\w.]+)(\s*\.\s*\*)?")
CS_USING = re.compile(r"(?m)^\s*using\s+(?:static\s+)?([\w.]+)\s*;")
CS_NAMESPACE = re.compile(r"(?m)^\s*namespace\s+([\w.]+)")
PHP_NAMESPACE = re.compile(r"(?m)^\s*namespace\s+([\w\\]+)\s*[;{]")
PHP_USE = re.compile(r"(?m)^\s*use\s+(?!function\b|const\b)([^;]+);")
PHP_REQ = re.compile(
    r"(?i)\b(?:require|require_once|include|include_once)\s*\(?\s*(?:__DIR__\s*\.\s*)?['\"]([^'\"]+)['\"]"
)
RUBY_REQ_REL = re.compile(r"(?m)^\s*require_relative\s*\(?\s*['\"]([^'\"]+)['\"]")
RUBY_REQ = re.compile(r"(?m)^\s*require\s*\(?\s*['\"]([^'\"]+)['\"]")
C_INCLUDE = re.compile(r"(?m)^\s*#\s*include\s*\"([^\"]+)\"")
DART_IMPORT = re.compile(r"(?m)^\s*(?:import|export|part)\s+['\"]([^'\"]+)['\"]")
JAVA_PACKAGE = re.compile(r"(?m)^\s*package\s+([\w.]+)")
GO_MODULE = re.compile(r"(?m)^\s*module\s+(\S+)")


def norm(path):
    p = posixpath.normpath(path)
    if p == ".":
        return ""
    if p == ".." or p.startswith("../") or p.startswith("/"):
        return None
    return p


def parse_jsonc(text):
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    text = re.sub(r"(?m)^\s*//.*$", "", text)
    text = re.sub(r"(?<!:)//[^\n\"']*$", "", text, flags=re.M)
    text = re.sub(r",\s*([}\]])", r"\1", text)
    return json.loads(text)


def _strip_c_style(text, hash_comments=False):
    out = []
    i = 0
    n = len(text)
    quote = None
    while i < n:
        ch = text[i]
        if quote:
            out.append(ch)
            if ch == "\\" and i + 1 < n:
                out.append(text[i + 1])
                i += 2
                continue
            if ch == quote:
                quote = None
            i += 1
            continue
        if ch in ("'", '"', "`"):
            quote = ch
            out.append(ch)
            i += 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "/":
            j = text.find("\n", i)
            if j == -1:
                break
            out.append("\n")
            i = j + 1
            continue
        if ch == "/" and i + 1 < n and text[i + 1] == "*":
            j = text.find("*/", i + 2)
            if j == -1:
                break
            out.append(" " * 0 + "\n" * text.count("\n", i, j))
            i = j + 2
            continue
        if hash_comments and ch == "#" and i + 1 < n and text[i + 1] != "[":
            j = text.find("\n", i)
            if j == -1:
                break
            out.append("\n")
            i = j + 1
            continue
        out.append(ch)
        i += 1
    return "".join(out)


_STRING_RE = re.compile(r'"(?:\\.|[^"\\\n])*"|\'(?:\\.|[^\'\\\n])*\'|`(?:\\.|[^`\\])*`', re.S)


def signal_source(lang, text):
    if lang == "Python":
        t = re.sub(r"(\"\"\"|''')[\s\S]*?\1", '""', text)
        t = _STRING_RE.sub('""', t)
        return re.sub(r"(?m)#.*$", "", t)
    if lang == "Ruby":
        return re.sub(r"(?m)#.*$", "", text)
    if lang == "PHP":
        return _STRING_RE.sub('""', _strip_c_style(text, hash_comments=True))
    return _STRING_RE.sub('""', _strip_c_style(text))


class Resolver:
    def __init__(self, root, file_paths, lang_by_path):
        self.root = root
        self.files = set(file_paths)
        self.langs = lang_by_path
        self._prep()

    def _read_small(self, rel, limit=8000):
        try:
            with open(os.path.join(self.root, rel), "r", encoding="utf-8", errors="replace") as fh:
                return fh.read(limit)
        except OSError:
            return ""

    def _prep(self):
        self.py_roots = [r for r in (".", "src", "lib") if r == "." or os.path.isdir(os.path.join(self.root, r))]

        self.go_module = None
        self.go_pkgs = {}
        for rel in self.files:
            if rel == "go.mod" or rel.endswith("/go.mod"):
                m = GO_MODULE.search(self._read_small(rel))
                if m and not self.go_module:
                    self.go_module = m.group(1).strip()
        for rel in self.files:
            if rel.endswith(".go"):
                d = posixpath.dirname(rel)
                self.go_pkgs.setdefault(d, []).append(rel)
        for k in self.go_pkgs:
            self.go_pkgs[k].sort(key=lambda p: (p.endswith("_test.go"), p))

        self.js_paths = []
        self.js_base = "."
        self.js_alias_configured = False
        for name in ("tsconfig.json", "jsconfig.json"):
            if name in self.files:
                try:
                    data = parse_jsonc(self._read_small(name, 200000))
                    opts = data.get("compilerOptions") or {}
                    self.js_base = norm(opts.get("baseUrl") or ".") or ""
                    paths = opts.get("paths") or {}
                    if isinstance(paths, dict):
                        for pat, targets in paths.items():
                            if isinstance(targets, list):
                                self.js_paths.append((pat, [t for t in targets if isinstance(t, str)]))
                                self.js_alias_configured = True
                    if opts.get("baseUrl") is not None:
                        self.js_alias_configured = True
                except Exception:
                    pass
                break

        self.java_fq = {}
        self.java_pkgs = {}
        for rel in self.files:
            if self.langs.get(rel) in ("Java", "Kotlin"):
                head = self._read_small(rel, 4000)
                m = JAVA_PACKAGE.search(head)
                pkg = m.group(1) if m else ""
                stem = posixpath.basename(rel).rsplit(".", 1)[0]
                if pkg:
                    self.java_fq.setdefault(pkg + "." + stem, rel)
                    self.java_pkgs.setdefault(pkg, []).append(rel)
                else:
                    self.java_fq.setdefault(stem, rel)

        self.cs_ns = {}
        for rel in self.files:
            if self.langs.get(rel) == "C#":
                head = self._read_small(rel, 4000)
                m = CS_NAMESPACE.search(head)
                if m:
                    self.cs_ns.setdefault(m.group(1), []).append(rel)
        for k in self.cs_ns:
            self.cs_ns[k].sort()

        self.php_fq = {}
        for rel in self.files:
            if self.langs.get(rel) == "PHP":
                head = self._read_small(rel, 6000)
                m = PHP_NAMESPACE.search(head)
                stem = posixpath.basename(rel).rsplit(".", 1)[0]
                ns = m.group(1) if m else ""
                fq = (ns.strip("\\") + "\\" + stem) if ns else stem
                self.php_fq.setdefault(fq.lower(), rel)

        self.c_roots = [r for r in (".", "include", "src", "inc", "src/include") if r == "." or os.path.isdir(os.path.join(self.root, r))]

    def resolve_file_target(self, target):
        base = norm(target.lstrip("./"))
        if base is None:
            return None
        hit = self._js_try(base)
        if hit:
            return hit
        for cand in (base, base + ".ts", base + ".tsx", base + ".js"):
            if cand in self.files:
                return cand
        return None

    def resolve_python_module(self, dotted):
        return self._py_abs(dotted)

    def _js_try(self, base):
        if base is None:
            return None
        cands = [base]
        stem, dot, ext = base.rpartition(".")
        if dot and ext in ("js", "jsx", "mjs", "cjs"):
            repl = {"js": ["ts", "tsx", "d.ts"], "jsx": ["tsx"], "mjs": ["mts"], "cjs": ["cts"]}[ext]
            for e in repl:
                cands.append(stem + "." + e)
        for e in JS_EXTS:
            cands.append(base + "." + e)
        for e in JS_EXTS:
            cands.append((base + "/" if base else "") + "index." + e)
        for c in cands:
            if c in self.files:
                return c
        return None

    def _js_alias(self, spec):
        matched = False
        for pattern, targets in self.js_paths:
            if "*" in pattern:
                pre, _, post = pattern.partition("*")
                if spec.startswith(pre) and spec.endswith(post) and len(spec) >= len(pre) + len(post):
                    matched = True
                    mid = spec[len(pre):len(spec) - len(post)]
                    for t in targets:
                        base = norm(posixpath.join(self.js_base, t.replace("*", mid)))
                        hit = self._js_try(base)
                        if hit:
                            return hit, True
            elif spec == pattern:
                matched = True
                for t in targets:
                    hit = self._js_try(norm(posixpath.join(self.js_base, t)))
                    if hit:
                        return hit, True
        if self.js_alias_configured and not matched and self.js_base is not None:
            base = norm(posixpath.join(self.js_base or "", spec))
            hit = self._js_try(base)
            if hit:
                return hit, False
        return None, matched

    def _js_imports(self, path, text):
        code = _strip_c_style(text)
        specs = []
        for rx in (JS_IMPORT_RE, JS_EXPORT_RE, JS_REQUIRE_RE):
            for m in rx.finditer(code):
                spec = m.group(1)
                if spec not in specs:
                    specs.append(spec)
        imports, missing = [], []
        for spec in specs:
            if spec.startswith("./") or spec.startswith("../") or spec in (".", ".."):
                base = norm(posixpath.join(posixpath.dirname(path), spec))
                hit = self._js_try(base)
                if hit:
                    imports.append(hit)
                else:
                    missing.append(spec)
            elif self.js_alias_configured:
                hit, matched = self._js_alias(spec)
                if hit:
                    imports.append(hit)
                elif matched:
                    missing.append(spec)
        return self._clean(path, imports, missing)

    def _py_try_base(self, base):
        if base is None:
            return None
        if base == "":
            return "__init__.py" if "__init__.py" in self.files else None
        for suf in (".py", "/__init__.py"):
            cand = base + suf
            if cand in self.files:
                return cand
        return None

    def _py_abs(self, dotted):
        rel = dotted.replace(".", "/")
        for root in self.py_roots:
            hit = self._py_try_base(norm(posixpath.join(root, rel)))
            if hit:
                return hit
        return None

    def _py_relative_base(self, path, level, module):
        parts = path.split("/")[:-1]
        up = level - 1
        if up > 0:
            parts = parts[:-up] if up <= len(parts) else []
        mod_parts = module.split(".") if module else []
        joined = "/".join(parts + mod_parts)
        return norm(joined) if joined else ""

    def _py_imports(self, path, text):
        imports, missing = [], []
        try:
            tree = ast.parse(text)
        except SyntaxError:
            return self._py_regex(path, text)
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    hit = self._py_abs(alias.name)
                    if hit:
                        imports.append(hit)
            elif isinstance(node, ast.ImportFrom):
                module = node.module or ""
                names = [a.name for a in node.names if a.name != "*"]
                if node.level:
                    base = self._py_relative_base(path, node.level, module)
                    if module:
                        hit = self._py_try_base(base)
                        if hit:
                            imports.append(hit)
                        else:
                            found = False
                            for name in names:
                                sub = self._py_try_base(norm(posixpath.join(base or "", name)))
                                if sub:
                                    imports.append(sub)
                                    found = True
                            if not found:
                                missing.append("." * node.level + module)
                    else:
                        found = False
                        for name in names:
                            sub = self._py_try_base(norm(posixpath.join(base or "", name)))
                            if sub:
                                imports.append(sub)
                                found = True
                        if not found:
                            hit = self._py_try_base(base)
                            if hit:
                                imports.append(hit)
                            else:
                                missing.append("." * node.level + module)
                else:
                    hit = self._py_try_base(norm(module.replace(".", "/"))) if module else self._py_abs(module)
                    if not hit:
                        hit = self._py_abs(module)
                    if hit:
                        imports.append(hit)
                    else:
                        for name in names:
                            sub = self._py_abs(module + "." + name) if module else None
                            if sub:
                                imports.append(sub)
        return self._clean(path, imports, missing)

    def _py_regex(self, path, text):
        imports, missing = [], []
        for line in text.splitlines():
            m = PY_FROM_LINE.match(line)
            if m:
                dots, module, names = m.group(1), m.group(2), m.group(3)
                if dots:
                    base = self._py_relative_base(path, len(dots), module)
                    hit = self._py_try_base(base)
                    if hit:
                        imports.append(hit)
                    else:
                        found = False
                        for name in re.split(r"[\s,]+", names):
                            name = name.split(" as ")[0].strip()
                            if not name or name == "*":
                                continue
                            sub = self._py_try_base(norm(posixpath.join(base or "", name)))
                            if sub:
                                imports.append(sub)
                                found = True
                        if not found:
                            missing.append(dots + module)
                elif module:
                    hit = self._py_abs(module)
                    if not hit:
                        for name in re.split(r"[\s,]+", names):
                            name = name.split(" as ")[0].strip()
                            if not name or name == "*":
                                continue
                            sub = self._py_abs(module + "." + name)
                            if sub:
                                imports.append(sub)
                    else:
                        imports.append(hit)
                continue
            m = PY_IMPORT_LINE.match(line)
            if m:
                for part in m.group(1).split(","):
                    name = part.strip().split(" as ")[0].strip()
                    if name and re.match(r"^[\w.]+$", name):
                        hit = self._py_abs(name)
                        if hit:
                            imports.append(hit)
        return self._clean(path, imports, missing)

    def _go_imports(self, path, text):
        code = _strip_c_style(text)
        specs = []
        for m in GO_BLOCK.finditer(code):
            for s in GO_SPEC.findall(m.group(1)):
                specs.append(s)
        for m in GO_SINGLE.finditer(code):
            spec = m.group(1) or m.group(2)
            if spec and spec not in specs:
                specs.append(spec)
        imports, missing = [], []
        local = self.go_module
        for spec in specs:
            if local and (spec == local or spec.startswith(local + "/")):
                rel_dir = spec[len(local):].strip("/")
                targets = self.go_pkgs.get(rel_dir, [])
                filtered = [t for t in targets if not t.endswith("_test.go")] or targets
                if filtered:
                    imports.extend(filtered)
                else:
                    missing.append(spec)
        return self._clean(path, imports, missing)

    def _rust_crate_src(self, path):
        parts = path.split("/")
        dirs = parts[:-1]
        if "src" in dirs:
            idx = len(dirs) - 1 - dirs[::-1].index("src")
            return "/".join(parts[: idx + 1])
        return ""

    def _rust_module_dir(self, path):
        d = posixpath.dirname(path)
        stem = posixpath.basename(path).rsplit(".", 1)[0]
        if stem in ("mod", "lib", "main"):
            return d
        return (d + "/" + stem) if d else stem

    def _expand_rust_use(self, text):
        text = text.strip()
        if not text:
            return []

        def split_top(s):
            items, depth, cur = [], 0, []
            for ch in s:
                if ch == "{":
                    depth += 1
                    cur.append(ch)
                elif ch == "}":
                    depth -= 1
                    cur.append(ch)
                elif ch == "," and depth == 0:
                    items.append("".join(cur).strip())
                    cur = []
                else:
                    cur.append(ch)
            tail = "".join(cur).strip()
            if tail:
                items.append(tail)
            return items

        out = []
        for item in split_top(text):
            if not item:
                continue
            if "{" in item:
                pre, _, rest = item.partition("{")
                inner = rest.rsplit("}", 1)[0]
                for sub in split_top(inner):
                    sub = sub.split(" as ")[0].strip()
                    if sub:
                        out.append(pre.rstrip(":") + ("::" if not pre.endswith("::") and pre else "") + sub)
            else:
                item = item.split(" as ")[0].strip()
                if item:
                    out.append(item)
        return out

    def _rust_resolve_path(self, path, segments):
        segs = [s for s in segments if s]
        if len(segs) < 2:
            return None
        head = segs[0]
        rest = segs[1:]
        if head == "crate":
            base_dir = self._rust_crate_src(path)
        elif head == "self":
            base_dir = self._rust_module_dir(path)
        elif head == "super":
            mod_dir = self._rust_module_dir(path)
            base_dir = posixpath.dirname(mod_dir) if "/" in mod_dir else ""
            if path.startswith("src/") and not base_dir:
                base_dir = "src"
        else:
            return None
        if rest and rest[0] == "self":
            rest = rest[1:]
        for i in range(len(rest), 0, -1):
            full = "/".join([p for p in ([base_dir] + rest[:i]) if p])
            for cand in (full + ".rs", full + "/mod.rs"):
                if cand in self.files:
                    return cand
        return None

    def _rust_imports(self, path, text):
        code = _strip_c_style(text)
        imports, missing = [], []
        d = posixpath.dirname(path)
        stem = posixpath.basename(path).rsplit(".", 1)[0]
        for m in RUST_MOD.finditer(code):
            name = m.group(1)
            cands = [posixpath.join(d, name + ".rs") if d else name + ".rs",
                     (posixpath.join(d, name) + "/mod.rs") if d else name + "/mod.rs"]
            if stem not in ("mod", "lib", "main"):
                sub = (posixpath.join(d, stem) if d else stem)
                cands += [sub + "/" + name + ".rs", sub + "/" + name + "/mod.rs"]
            hit = next((norm(c) for c in cands if norm(c) in self.files), None)
            if hit:
                imports.append(hit)
            else:
                missing.append("mod " + name)
        for m in RUST_USE.finditer(code):
            for item in self._expand_rust_use(m.group(1)):
                item = item.lstrip(":")
                segs = item.split("::")
                if segs and segs[0] in ("crate", "self", "super"):
                    hit = self._rust_resolve_path(path, segs)
                    if hit:
                        imports.append(hit)
        return self._clean(path, imports, missing)

    def _java_imports(self, path, text, lang):
        code = _strip_c_style(text)
        imports = []
        for m in JAVA_IMPORT.finditer(code):
            fq = m.group(1).rstrip(".")
            wildcard = m.group(2) is not None
            if wildcard:
                imports.extend(self.java_pkgs.get(fq, []))
            else:
                hit = self.java_fq.get(fq)
                if hit:
                    imports.append(hit)
        return self._clean(path, imports, [])

    def _cs_imports(self, path, text):
        code = _strip_c_style(text)
        imports = []
        for m in CS_USING.finditer(code):
            targets = self.cs_ns.get(m.group(1), [])
            if len(targets) <= 80:
                imports.extend(targets)
        return self._clean(path, imports, [])

    def _ruby_imports(self, path, text):
        imports, missing = [], []
        for m in RUBY_REQ_REL.finditer(text):
            spec = m.group(1)
            d = posixpath.dirname(path)
            cands = [norm(posixpath.join(d, spec)), norm(posixpath.join(d, spec + ".rb"))]
            hit = next((c for c in cands if c in self.files), None)
            if hit:
                imports.append(hit)
            else:
                missing.append(spec)
        for m in RUBY_REQ.finditer(text):
            spec = m.group(1)
            for root in (".", "lib", "app/lib"):
                for cand in (norm(posixpath.join(root, spec)), norm(posixpath.join(root, spec + ".rb"))):
                    if cand in self.files:
                        imports.append(cand)
                        break
        return self._clean(path, imports, missing)

    def _php_expand_use(self, spec):
        spec = spec.strip()
        if "{" in spec:
            pre, _, rest = spec.partition("{")
            inner = rest.rsplit("}", 1)[0]
            pre = pre.rstrip("\\")
            return [(pre + "\\" + item.strip()) for item in inner.split(",") if item.strip()]
        return [spec]

    def _php_imports(self, path, text):
        code = _strip_c_style(text, hash_comments=True)
        imports, missing = [], []
        for m in PHP_REQ.finditer(code):
            spec = m.group(1)
            d = posixpath.dirname(path)
            rel_spec = spec.lstrip("/")
            cands = []
            for base in (posixpath.join(d, rel_spec), norm(rel_spec)):
                if base is None:
                    continue
                b = norm(base)
                if b is None:
                    continue
                cands += [b, b + ".php"] if not b.endswith(".php") else [b]
            hit = next((c for c in cands if c in self.files), None)
            if hit:
                imports.append(hit)
            elif spec.startswith(".") or spec.startswith("../"):
                missing.append(spec)
        for m in PHP_USE.finditer(code):
            for item in self._php_expand_use(m.group(1)):
                hit = self.php_fq.get(item.lower())
                if hit:
                    imports.append(hit)
        return self._clean(path, imports, missing)

    def _c_imports(self, path, text):
        imports, missing = [], []
        d = posixpath.dirname(path)
        for m in C_INCLUDE.finditer(text):
            spec = m.group(1)
            cands = [norm(posixpath.join(d, spec))] + [norm(posixpath.join(r, spec)) for r in self.c_roots if r != "."] + [norm(spec)]
            hit = next((c for c in cands if c and c in self.files), None)
            if hit:
                imports.append(hit)
            else:
                missing.append(spec)
        return self._clean(path, imports, missing)

    def _dart_imports(self, path, text):
        imports, missing = [], []
        d = posixpath.dirname(path)
        for m in DART_IMPORT.finditer(text):
            spec = m.group(1)
            if spec.startswith("package:") or spec.startswith("dart:"):
                continue
            hit = norm(posixpath.join(d, spec))
            if hit in self.files:
                imports.append(hit)
            else:
                missing.append(spec)
        return self._clean(path, imports, missing)

    @staticmethod
    def _clean(path, imports, missing):
        seen, out = set(), []
        for p in imports:
            if p and p != path and p not in seen:
                seen.add(p)
                out.append(p)
        mseen, mout = set(), []
        for m in missing:
            if m not in mseen:
                mseen.add(m)
                mout.append(m)
        return out, mout

    def imports_for(self, path, lang, text):
        if lang in ("JavaScript", "TypeScript"):
            return self._js_imports(path, text)
        if lang == "Python":
            return self._py_imports(path, text)
        if lang == "Go":
            return self._go_imports(path, text)
        if lang == "Rust":
            return self._rust_imports(path, text)
        if lang in ("Java", "Kotlin"):
            return self._java_imports(path, text, lang)
        if lang == "C#":
            return self._cs_imports(path, text)
        if lang == "Ruby":
            return self._ruby_imports(path, text)
        if lang == "PHP":
            return self._php_imports(path, text)
        if lang in ("C", "C++", "C/C++ header"):
            return self._c_imports(path, text)
        if lang == "Dart":
            return self._dart_imports(path, text)
        return [], []

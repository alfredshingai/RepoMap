"""Manifest readers: declared entry points and start scripts."""

import json
import posixpath
import re

from .resolver import parse_jsonc

PY_SCRIPT_RE = re.compile(r"([\w.-]+)\s*=\s*['\"]?([\w.]+):([\w.]+)['\"]?")
CARGO_SECTION = re.compile(r"^\s*\[\[?([\w.-]+)\]\]?\s*$")


def _read(root, rel, limit=400000):
    try:
        with open(posixpath.join(root, rel), "r", encoding="utf-8", errors="replace") as fh:
            return fh.read(limit)
    except OSError:
        return ""


class Collector:
    def __init__(self, root, files, resolver):
        self.root = root
        self.files = files
        self.resolver = resolver
        self.declared = []
        self.likely_hints = []
        self._declared_seen = {}
        self._hint_seen = set()

    def add_declared(self, path, target, reason):
        path = path if path in self.files else None
        if path is None:
            key = ("target", target or "")
        else:
            key = ("path", path)
        if key not in self._declared_seen:
            entry = {"path": path, "kind": "declared", "reasons": []}
            if path is None:
                entry["target"] = target or ""
            self._declared_seen[key] = entry
            self.declared.append(entry)
        entry = self._declared_seen[key]
        if reason not in entry["reasons"]:
            entry["reasons"].append(reason)

    def add_hint(self, path, reason):
        if path not in self.files:
            return
        key = (path, reason)
        if key in self._hint_seen:
            return
        self._hint_seen.add(key)
        self.likely_hints.append((path, reason))

    def add_package_json(self, rel, nested=False):
        try:
            manifest = json.loads(_read(self.root, rel))
        except Exception:
            return
        if not isinstance(manifest, dict):
            return
        prefix = "" if rel == "package.json" else rel[: -len("package.json")]
        label = rel

        def add(field, target):
            if not isinstance(target, str) or not target:
                return
            if posixpath.basename(target.rstrip("/")) == "package.json":
                return
            relp = target.lstrip("./")
            resolved = self.resolver.resolve_file_target(posixpath.join(prefix, relp))
            self.add_declared(resolved, target, f"{label} {field} \u2192 {target}")

        add("main", manifest.get("main"))
        add("module", manifest.get("module"))
        add("source", manifest.get("source"))
        if isinstance(manifest.get("browser"), str):
            add("browser", manifest.get("browser"))

        def walk_exports(value, path_label):
            if isinstance(value, str):
                if value.startswith("./"):
                    add(path_label, value)
            elif isinstance(value, list):
                for item in value:
                    walk_exports(item, path_label)
            elif isinstance(value, dict):
                for key, item in value.items():
                    sub = key if key.startswith(".") else f"{path_label} ({key})"
                    walk_exports(item, f"{path_label}[{key}]" if key.startswith(".") else sub)

        if manifest.get("exports"):
            walk_exports(manifest["exports"], "exports")
        if isinstance(manifest.get("bin"), str):
            add("bin", manifest["bin"])
        elif isinstance(manifest.get("bin"), dict):
            for name, value in manifest["bin"].items():
                add(f'bin "{name}"', value)
        if nested:
            return
        scripts = manifest.get("scripts")
        if isinstance(scripts, dict):
            for name, command in scripts.items():
                if not isinstance(command, str):
                    continue
                if not re.match(r"^(start|dev|serve|preview|launch|run)([:_-].*)?$", name, re.I):
                    continue
                for token in re.split(r"[\s;&|()]+", command):
                    clean = token.strip("'\"")
                    if not clean or clean.startswith("-") or not re.match(r"^[.\w@/-]+\.(?:[cm]?[jt]sx?)$", clean, re.I):
                        continue
                    resolved = self.resolver.resolve_file_target(clean)
                    if resolved:
                        self.add_hint(resolved, f'{label} script "{name}"')

    def _add_py_script(self, rel, name, module, func):
        if not re.match(r"^[\w.]+$", module):
            return
        target = self.resolver.resolve_python_module(module)
        self.add_declared(target, f"{module}:{func}", f"{rel} script {name} = {module}:{func}")

    def add_python_scripts(self, rel):
        text = _read(self.root, rel)
        if not text:
            return
        if rel == "setup.py":
            for m in re.finditer(r"['\"]([\w.-]+)\s*=\s*([\w.]+):([\w.]+)['\"]", text):
                self._add_py_script(rel, m.group(1), m.group(2), m.group(3))
            return
        section = ""
        in_console = False
        item_re = re.compile(r"([\w.-]+)\s*=\s*['\"]?([\w.]+):([\w.]+)")
        for line in text.splitlines():
            sec = re.match(r"^\s*\[([^\]]+)\]", line)
            if sec:
                section = sec.group(1).strip().lower()
                in_console = False
                continue
            if re.match(r"^\s*console_scripts\s*=", line):
                in_console = True
                for m in item_re.finditer(line.split("=", 1)[1]):
                    self._add_py_script(rel, m.group(1), m.group(2), m.group(3))
                continue
            if in_console:
                if line.strip():
                    for m in item_re.finditer(line):
                        self._add_py_script(rel, m.group(1), m.group(2), m.group(3))
                continue
            if section.endswith("scripts"):
                for m in item_re.finditer(line):
                    self._add_py_script(rel, m.group(1), m.group(2), m.group(3))

    def add_cargo(self, rel):
        text = _read(self.root, rel)
        if not text:
            return
        prefix = "" if rel == "Cargo.toml" else rel[: -len("Cargo.toml")]
        section = None
        name = None
        for line in text.splitlines():
            m = CARGO_SECTION.match(line)
            if m:
                section = m.group(1)
                name = None
                continue
            if section in ("bin", "lib"):
                m = re.match(r"^\s*name\s*=\s*\"([^\"]+)\"", line)
                if m:
                    name = m.group(1)
                    continue
                m = re.match(r"^\s*path\s*=\s*\"([^\"]+)\"", line)
                if m:
                    target = posixpath.normpath(posixpath.join(prefix, m.group(1)))
                    label = f'Cargo.toml [[{section}]]' + (f' "{name}"' if name else "")
                    self.add_declared(target, m.group(1), f"{label} \u2192 {m.group(1)}".replace(f"{prefix}Cargo.toml", "Cargo.toml"))

    def add_deno(self, rel):
        try:
            data = parse_jsonc(_read(self.root, rel))
        except Exception:
            return
        if not isinstance(data, dict):
            return
        prefix = "" if rel in ("deno.json", "deno.jsonc") else rel.rsplit("/", 1)[0] + "/"

        def add(field, value):
            if isinstance(value, str):
                resolved = self.resolver.resolve_file_target(posixpath.join(prefix, value.lstrip("./")))
                self.add_declared(resolved, value, f"{rel} {field} \u2192 {value}")

        add("main", data.get("main"))
        exports = data.get("exports")
        if isinstance(exports, str):
            add("exports", exports)
        elif isinstance(exports, dict):
            for key, value in exports.items():
                add(f"exports[{key}]", value)

    def add_composer(self, rel):
        try:
            data = json.loads(_read(self.root, rel))
        except Exception:
            return
        if not isinstance(data, dict):
            return
        prefix = "" if rel == "composer.json" else rel[: -len("composer.json")] + ""
        bins = data.get("bin")
        if isinstance(bins, str):
            bins = [bins]
        if isinstance(bins, list):
            for b in bins:
                if isinstance(b, str):
                    target = posixpath.normpath(posixpath.join(prefix, b))
                    self.add_declared(target, b, f"{rel} bin \u2192 {b}")

    def run(self):
        pkg_files = [f for f in self.files if f == "package.json" or f.endswith("/package.json")]
        pkg_files.sort(key=lambda p: (p.count("/"), p))
        for rel in pkg_files[:200]:
            self.add_package_json(rel, nested=(rel != "package.json"))
        for rel in self.files:
            if rel in ("pyproject.toml", "setup.cfg", "setup.py"):
                self.add_python_scripts(rel)
            elif rel == "Cargo.toml" or rel.endswith("/Cargo.toml"):
                if rel.count("/") <= 3:
                    self.add_cargo(rel)
            elif rel in ("deno.json", "deno.jsonc") or rel.endswith("/deno.json") or rel.endswith("/deno.jsonc"):
                self.add_deno(rel)
            elif rel == "composer.json" or rel.endswith("/composer.json"):
                self.add_composer(rel)
        return self.declared, self.likely_hints

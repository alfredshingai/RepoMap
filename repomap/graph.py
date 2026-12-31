"""Repository scan: files, imports, entry points, cycles and reading order."""

import os
import posixpath
import re
from collections import deque

from . import __version__
from .entrypoints import build_entries
from .languages import (
    IGNORED_DIRS,
    SIGNAL_RULES,
    is_minified,
    is_secondary,
    language_for,
)
from .manifests import Collector
from .resolver import Resolver, signal_source

MAX_PARSE_CHARS = 700_000


def _read_file(root, rel):
    try:
        with open(os.path.join(root, rel), "r", encoding="utf-8", errors="replace") as fh:
            return fh.read(MAX_PARSE_CHARS)
    except OSError:
        return ""


def collect_files(root):
    files = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames
            if d not in IGNORED_DIRS and d.lower() not in IGNORED_DIRS and d not in (".git", ".hg", ".svn")
        )
        rel_dir = os.path.relpath(dirpath, root)
        rel_dir = "" if rel_dir == "." else rel_dir.replace(os.sep, "/")
        for name in sorted(filenames):
            rel = posixpath.join(rel_dir, name) if rel_dir else name
            files.append(rel)
    return files


def strongly_connected(nodes):
    graph = {p: [t for t in n["imports"] if t in nodes] for p, n in nodes.items()}
    visited = set()
    order = []
    for start in sorted(graph):
        if start in visited:
            continue
        visited.add(start)
        stack = [(start, 0)]
        while stack:
            v, i = stack[-1]
            if i < len(graph[v]):
                w = graph[v][i]
                stack[-1] = (v, i + 1)
                if w not in visited:
                    visited.add(w)
                    stack.append((w, 0))
            else:
                order.append(v)
                stack.pop()
    rev = {p: [] for p in graph}
    for p, targets in graph.items():
        for t in targets:
            rev[t].append(p)
    seen = set()
    comps = []
    for start in reversed(order):
        if start in seen:
            continue
        seen.add(start)
        stack = [start]
        comp = []
        while stack:
            v = stack.pop()
            comp.append(v)
            for w in rev[v]:
                if w not in seen:
                    seen.add(w)
                    stack.append(w)
        if len(comp) > 1:
            comps.append(sorted(comp))
    comps.sort(key=lambda c: (-len(c), c[0]))
    return comps


def reading_order(nodes, entries, hubs, budget=25, max_depth=4):
    order = []
    seen = set()

    def add(path, depth, reason):
        if path not in nodes or path in seen or len(order) >= budget:
            return
        seen.add(path)
        order.append({
            "path": path,
            "depth": depth,
            "reason": reason,
            "lines": nodes[path]["lines"],
        })

    declared = {}
    for entry in entries["declared"]:
        path = entry.get("path")
        if path in nodes and path not in declared:
            declared[path] = entry["reasons"][0] if entry.get("reasons") else "declared entry point"
    likely = {}
    for entry in entries["likely"]:
        path = entry.get("path")
        if path in nodes and path not in likely:
            likely[path] = entry["reasons"][0] if entry.get("reasons") else "likely entry point"

    roots = []
    for path in list(declared) + list(likely):
        if path not in roots and not is_secondary(path):
            roots.append(path)

    hub_seeded = False
    roots = roots[:budget]
    if not roots:
        primary_hubs = [h["path"] for h in hubs if not is_secondary(h["path"])]
        roots = (primary_hubs or [h["path"] for h in hubs])[:5]
        hub_seeded = True
    if not roots:
        roots = [p for p in sorted(nodes) if not is_secondary(p)][:budget] or sorted(nodes)[:budget]
        hub_seeded = True

    for path in roots:
        if hub_seeded:
            incoming_count = sum(1 for n in nodes.values() if path in n["imports"])
            reason = f"hub file (no primary entry point detected; {incoming_count} importers)"
        elif path in declared:
            reason = f"declared entry point: {declared[path]}"
        else:
            reason = f"likely entry point: {likely.get(path, 'heuristic')}"
        add(path, 0, reason)
    queue = deque((p, 0) for p in roots)
    while queue and len(order) < budget:
        path, depth = queue.popleft()
        if depth >= max_depth:
            continue
        for target in nodes[path]["imports"]:
            if target in nodes and target not in seen and len(order) < budget:
                add(target, depth + 1, f"imported by {path}")
                queue.append((target, depth + 1))
    for hub in hubs:
        if len(order) >= budget:
            break
        if hub["path"] not in seen:
            add(hub["path"], -1, f"core hub (imported by {hub['incoming']} files)")
    for path in sorted(nodes, key=lambda p: (p.count("/"), p)):
        if len(order) >= budget:
            break
        if path not in seen and not is_secondary(path):
            add(path, -1, "remaining file overview")
    return order


def analyze(root, name=None, max_files=20000, budget=25):
    root = os.path.abspath(root)
    all_files = collect_files(root)
    files_set = set(all_files)
    code_all = [f for f in all_files if language_for(f) and not is_minified(f)]
    truncated = len(code_all) > max_files
    code = code_all[:max_files] if truncated else code_all
    name = name or os.path.basename(root.rstrip("/")) or "repository"

    lang_by_path = {rel: language_for(rel) for rel in code}
    resolver = Resolver(root, files_set, lang_by_path)

    nodes = {}
    for rel in code:
        lang = lang_by_path[rel]
        text = _read_file(root, rel)
        imports, missing = resolver.imports_for(rel, lang, text)
        signals = []
        clean = signal_source(lang, text)
        for pattern, reason in SIGNAL_RULES.get(lang, []):
            if re.search(pattern, clean) and reason not in signals:
                signals.append(reason)
        if lang == "Go" and signals and not re.search(r"(?m)^\s*package\s+main\b", text):
            signals = []
        lines = text.count("\n") + (1 if text and not text.endswith("\n") else 0)
        nodes[rel] = {
            "path": rel,
            "lang": lang,
            "lines": lines,
            "imports": imports,
            "missing": missing,
            "signals": signals,
        }

    incoming = {p: [] for p in nodes}
    for n in nodes.values():
        for target in n["imports"]:
            if target in nodes and n["path"] not in incoming[target]:
                incoming[target].append(n["path"])
    for target in incoming:
        incoming[target].sort()
    edges = sum(len(v) for v in incoming.values())

    collector = Collector(root, files_set, resolver)
    declared, hints = collector.run()
    for entry in declared:
        if entry.get("path") and entry["path"] not in nodes:
            entry["target"] = entry.get("target") or entry["path"]
            entry["path"] = None
    entries = build_entries(nodes, declared, hints)

    entry_paths = set()
    for entry in entries["declared"] + entries["likely"]:
        if entry.get("path"):
            entry_paths.add(entry["path"])

    hubs = sorted(
        ({"path": p, "incoming": len(v), "lines": nodes[p]["lines"], "lang": nodes[p]["lang"]}
         for p, v in incoming.items() if v),
        key=lambda h: (-h["incoming"], h["path"]),
    )[:25]

    orphans = sorted(
        p for p, v in incoming.items() if not v and p not in entry_paths
    )
    cycles = strongly_connected(nodes)
    order = reading_order(nodes, entries, hubs, budget=budget)

    lang_counts = {}
    for n in nodes.values():
        lang_counts[n["lang"]] = lang_counts.get(n["lang"], 0) + 1
    languages = dict(sorted(lang_counts.items(), key=lambda kv: (-kv[1], kv[0])))

    unresolved = sum(len(n["missing"]) for n in nodes.values())
    notes = []
    if truncated:
        notes.append(
            f"Repository has {len(code_all)} source files; only the first {max_files} (sorted by path) were mapped."
        )
    if not entries["declared"] and not entries["likely"]:
        notes.append("No entry point was detected; the reading order starts from the most-imported files.")
    elif order and order[0]["reason"].startswith("hub file"):
        notes.append("Detected entry points are in test, example or demo folders; the reading order starts from core hubs.")

    node_list = [{
        "path": p,
        "lang": n["lang"],
        "lines": n["lines"],
        "imports": n["imports"],
        "missing": n["missing"],
        "signals": n["signals"],
        "incoming": incoming[p],
    } for p, n in sorted(nodes.items())]

    data = {
        "name": name,
        "generator": f"repomap {__version__}",
        "summary": {
            "files": len(nodes),
            "all_files": len(all_files),
            "edges": edges,
            "unresolved": unresolved,
            "languages": languages,
            "entry_points": {
                "declared": len(entries["declared"]),
                "likely": len(entries["likely"]),
            },
            "cycles": len(cycles),
            "truncated": truncated,
        },
        "entries": entries,
        "nodes": node_list,
        "hubs": hubs,
        "orphans": orphans,
        "cycles": cycles,
        "reading_order": order,
        "notes": notes,
    }
    return data

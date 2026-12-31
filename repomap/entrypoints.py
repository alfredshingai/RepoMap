"""Entry point detection: declared targets and likely starting files."""

from .languages import CONVENTIONAL_STEMS, CONVENTION_FILES, is_secondary


def build_entries(nodes, declared, hints):
    incoming = {p: [] for p in nodes}
    for n in nodes.values():
        for target in n["imports"]:
            if target in nodes and n["path"] not in incoming[target]:
                incoming[target].append(n["path"])
    for target in incoming:
        incoming[target].sort()

    likely = {}

    def note(path, reason):
        if path not in nodes:
            return
        likely.setdefault(path, [])
        if reason not in likely[path]:
            likely[path].append(reason)

    for path, reason in hints:
        note(path, reason)
    for n in nodes.values():
        for reason in n["signals"]:
            note(n["path"], reason)

    declared_paths = {e["path"] for e in declared if e.get("path")}
    for n in nodes.values():
        path = n["path"]
        if path in declared_paths or incoming[path]:
            continue
        parts = path.split("/")
        name = parts[-1]
        stem = name.rsplit(".", 1)[0] if "." in name else name
        if len(parts) == 1 or (len(parts) == 2 and parts[0] in ("src", "app", "lib", "client", "server")):
            if stem in CONVENTIONAL_STEMS:
                note(path, f"Conventional start filename ({name})")
        ext = "." + name.rsplit(".", 1)[-1].lower() if "." in name else ""
        for fname in CONVENTION_FILES.get(ext, set()):
            if path == fname or path.endswith("/" + fname):
                note(path, f"Conventional {ext} entry file ({fname})")

    for e in declared:
        path = e.get("path")
        if path in likely:
            del likely[path]

    declared_sorted = sorted(
        declared, key=lambda e: (e.get("path") is None, e.get("path") or e.get("target") or "")
    )
    likely_sorted = [
        {"path": p, "kind": "likely", "reasons": reasons, "incoming": len(incoming.get(p, []))}
        for p, reasons in sorted(likely.items(), key=lambda kv: (is_secondary(kv[0]), kv[0]))
    ]
    return {"declared": declared_sorted, "likely": likely_sorted}

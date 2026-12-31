"""Markdown onboarding report built from the map data."""


def _cell(text):
    return str(text).replace("|", "\\|")


def build_report(data):
    s = data["summary"]
    out = []
    add = out.append
    add(f"# RepoMap: {data['name']}")
    add("")
    lang_text = ", ".join(f"{k} ({v})" for k, v in list(s["languages"].items())[:8])
    if len(s["languages"]) > 8:
        lang_text += f", and {len(s['languages']) - 8} more"
    add(
        f"Static map of **{s['files']} source files**"
        + (f" ({lang_text})" if lang_text else "")
        + f", **{s['edges']} internal import links**, **{s['entry_points']['declared']} declared** and "
        f"**{s['entry_points']['likely']} likely** entry points, **{s['cycles']} import cycles**, and "
        f"**{s['unresolved']} unresolved** relative references."
    )
    add("")

    add("## At a glance")
    add("")
    add("| Metric | Value |")
    add("| --- | --- |")
    add(f"| Source files mapped | {s['files']} |")
    add(f"| Files in repository (non-ignored) | {s['all_files']} |")
    add(f"| Internal import links | {s['edges']} |")
    add(f"| Declared entry points | {s['entry_points']['declared']} |")
    add(f"| Likely entry points | {s['entry_points']['likely']} |")
    add(f"| Import cycles (strongly connected groups) | {s['cycles']} |")
    add(f"| Unresolved relative references | {s['unresolved']} |")
    add("")

    add("## Entry points")
    add("")
    add("### Declared in project manifests")
    add("")
    entries = data["entries"]
    if entries["declared"]:
        add("| File | Evidence |")
        add("| --- | --- |")
        for e in entries["declared"]:
            path = f"`{_cell(e['path'])}`" if e.get("path") else f"(unresolved target `{_cell(e.get('target', ''))}`)"
            add(f"| {path} | {_cell('; '.join(e['reasons']))} |")
    else:
        add("No entry points were declared in package.json, pyproject.toml, Cargo.toml, deno.json or composer.json.")
    add("")
    add("### Likely starts (heuristic)")
    add("")
    if entries["likely"]:
        add("| File | Why it was selected |")
        add("| --- | --- |")
        for e in entries["likely"]:
            add(f"| `{_cell(e['path'])}` | {_cell('; '.join(e['reasons']))} |")
    else:
        add("No likely starting files were detected from filenames, start scripts, startup calls or package conventions.")
    add("")

    add(f"## Reading order (first {len(data['reading_order'])} files)")
    add("")
    if data["reading_order"]:
        add("| # | File | Why | Lines |")
        add("| --- | --- | --- | --- |")
        for i, item in enumerate(data["reading_order"], 1):
            add(f"| {i} | `{_cell(item['path'])}` | {_cell(item['reason'])} | {item['lines']} |")
    else:
        add("No files to order.")
    add("")

    add("## Core hubs (most imported)")
    add("")
    if data["hubs"]:
        add("| File | Imported by | Lines |")
        add("| --- | --- | --- |")
        for h in data["hubs"][:15]:
            add(f"| `{_cell(h['path'])}` | {h['incoming']} | {h['lines']} |")
    else:
        add("No internal imports were found, so there are no hub files.")
    add("")

    dirs = {}
    for n in data["nodes"]:
        parts = n["path"].split("/")
        key = parts[0] + "/" if len(parts) > 1 else "(root)"
        entry = dirs.setdefault(key, {"files": 0, "langs": {}})
        entry["files"] += 1
        entry["langs"][n["lang"]] = entry["langs"].get(n["lang"], 0) + 1
    add("## Directory overview")
    add("")
    if dirs:
        add("| Directory | Source files | Main languages |")
        add("| --- | --- | --- |")
        for key, entry in sorted(dirs.items(), key=lambda kv: (-kv[1]["files"], kv[0]))[:30]:
            langs = ", ".join(
                f"{lang} ({count})"
                for lang, count in sorted(entry["langs"].items(), key=lambda kv: (-kv[1], kv[0]))[:3]
            )
            add(f"| `{_cell(key)}` | {entry['files']} | {_cell(langs)} |")
    add("")

    if data["cycles"]:
        add("## Import cycles")
        add("")
        for i, comp in enumerate(data["cycles"][:10], 1):
            shown = " \u2194 ".join(f"`{p}`" for p in comp[:12])
            more = f" (+{len(comp) - 12} more)" if len(comp) > 12 else ""
            add(f"{i}. {len(comp)} files: {shown}{more}")
        if len(data["cycles"]) > 10:
            add(f"- and {len(data['cycles']) - 10} more cycle groups in `map.json`")
        add("")

    add("## Orphans (no file imports them and not an entry point)")
    add("")
    if data["orphans"]:
        add(f"{len(data['orphans'])} files. First 20:")
        add("")
        for p in data["orphans"][:20]:
            add(f"- `{p}`")
        if len(data["orphans"]) > 20:
            add(f"- and {len(data['orphans']) - 20} more in `map.json`")
    else:
        add("None.")
    add("")

    if data["notes"]:
        add("## Notes")
        add("")
        for note in data["notes"]:
            add(f"- {note}")
        add("")

    add("## How this map was made and its limits")
    add("")
    add("- Static, heuristic analysis of the files in the repository. Imports are read from source text; nothing is executed or installed.")
    add("- Relative imports are resolved to mapped files. Package imports, aliases (except tsconfig/jsconfig `paths`), generated code, and dynamic or computed imports may be ignored or unresolved.")
    add("- Ignored directories include `node_modules`, `vendor`, `dist`, `build`, `out`, `coverage`, `target`, virtual environments, caches and `.git`.")
    add("- Entry point detection is heuristic: declared targets come from project manifests; likely starts come from start scripts, common filenames and startup-call patterns. Each reason is shown so a guess is never mistaken for a fact.")
    add("- Cycles are groups of files that import each other directly or indirectly (Tarjan/Kosaraju strongly connected components), not execution cycles.")
    add("- Import graphs approximate structure; they are not a call graph and do not prove runtime behavior. Use `map.json` for the full node list and `repomap.html` for the interactive view.")
    add("")
    return "\n".join(out)

"""Command line entry point for RepoMap."""

import argparse
import json
import os
import sys

from . import __version__
from .graph import analyze
from .htmlview import build_html
from .report import build_report


def _print_summary(data, paths):
    s = data["summary"]
    lang_count = len(s["languages"])
    print(f"RepoMap: {data['name']}")
    print(
        f"Scanned {s['files']} source files ({lang_count} languages) \u00b7 {s['edges']} internal links \u00b7 "
        f"{s['unresolved']} unresolved \u00b7 {s['cycles']} cycle groups"
    )
    print(
        f"Entry points: {s['entry_points']['declared']} declared, {s['entry_points']['likely']} likely"
    )
    shown = 0
    for label, items in (("declared", data["entries"]["declared"]), ("likely", data["entries"]["likely"])):
        for e in items:
            if shown >= 10:
                break
            where = e.get("path") or f"(unresolved) {e.get('target', '')}"
            print(f"  {label}: {where} \u2014 {e['reasons'][0]}")
            shown += 1
    if data["notes"]:
        for note in data["notes"]:
            print(f"Note: {note}")
    print(f"Reading order: {len(data['reading_order'])} files listed in {paths['md']}")
    for key in ("md", "json", "html"):
        if key in paths:
            print(f"Wrote {paths[key]}")


def cmd_analyze(args):
    if not os.path.isdir(args.repo):
        print(f"error: repository folder not found: {args.repo}", file=sys.stderr)
        return 2
    data = analyze(args.repo, name=args.name, max_files=args.max_files, budget=args.budget)
    if not data["nodes"]:
        print(
            "error: no supported source files found. Check the path, or note that dependency and build folders are skipped.",
            file=sys.stderr,
        )
        return 1
    os.makedirs(args.out, exist_ok=True)
    paths = {
        "md": os.path.join(args.out, "CODEBASE_MAP.md"),
        "json": os.path.join(args.out, "map.json"),
    }
    with open(paths["md"], "w", encoding="utf-8") as fh:
        fh.write(build_report(data))
    with open(paths["json"], "w", encoding="utf-8") as fh:
        json.dump(data, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    if not args.no_html:
        paths["html"] = os.path.join(args.out, "repomap.html")
        with open(paths["html"], "w", encoding="utf-8") as fh:
            fh.write(build_html(data))
    _print_summary(data, paths)
    return 0


def main(argv=None):
    parser = argparse.ArgumentParser(
        prog="repomap",
        description="Map a repository's internal imports, entry points, hubs and reading order.",
    )
    parser.add_argument("--version", action="version", version=f"repomap {__version__}")
    sub = parser.add_subparsers(dest="command")

    analyze_p = sub.add_parser("analyze", help="Map a local repository folder")
    analyze_p.add_argument("repo", help="Path to the repository root")
    analyze_p.add_argument("--out", default="results", help="Output folder (default: results)")
    analyze_p.add_argument("--name", default=None, help="Display name (default: folder name)")
    analyze_p.add_argument("--budget", type=int, default=25, help="Files in the reading order (default: 25)")
    analyze_p.add_argument("--max-files", type=int, default=20000, help="Maximum source files to map (default: 20000)")
    analyze_p.add_argument("--no-html", action="store_true", help="Skip the interactive HTML map")

    sub.add_parser("version", help="Print the version")

    args = parser.parse_args(argv)
    if args.command == "version":
        print(__version__)
        return 0
    if args.command == "analyze":
        return cmd_analyze(args)
    parser.print_help()
    return 2

# RepoMap

Map a codebase's internal imports, entry points, hubs, cycles and reading order.
Two ways to use it, both local-first:

- **Browser explorer** (JavaScript/TypeScript): open a folder and explore an interactive map.
- **Python analyzer** (11 language families): CLI that writes a markdown guide, a full JSON map and a self-contained offline HTML map.

Files are read as text only; nothing is uploaded or executed.

## Python analyzer

Requires Python 3.10+ (standard library only, nothing to install):

```sh
python3 -m repomap analyze /path/to/repo --out results --name "owner/name"
```

Options:

- `--budget 40` — number of files in the reading order (default 25)
- `--max-files 40000` — cap mapped source files (default 20000)
- `--no-html` — skip the interactive HTML map
- `--name "display name"` — label used in the outputs

Outputs in `--out` (default `results/`):

- `CODEBASE_MAP.md` — headline counts, declared and likely entry points with evidence, reading order, core hubs, directory overview, import cycles, orphans and limits
- `map.json` — full graph: every file with language, line count, imports, unresolved references, importers and signals
- `repomap.html` — offline interactive map (pan, zoom, search, entry points, follow imports)

### Supported languages

Direct import graphs:

| Language | What is resolved |
| --- | --- |
| JavaScript / TypeScript | static `import`/`export ... from`, `require()`, dynamic `import()`, relative paths, extension swaps, directory indexes, `tsconfig.json`/`jsconfig.json` `baseUrl` and `paths` aliases |
| Python | `import` and `from ... import` (AST), relative and absolute imports, `src/` layouts, package `__init__.py` |
| Go | imports against the `go.mod` module path, package folders |
| Rust | `mod x;`, `use crate::...`, `self`, `super`, grouped imports, `src/` crate roots |
| Java / Kotlin | imports through package declarations, including wildcard package imports |
| C# | `using` namespaces resolved through `namespace` declarations |
| Ruby | `require_relative` and `require` (root, `lib/`) |
| PHP | `require`/`include`, `use` statements through namespaces |
| C / C++ | quoted `#include "..."` against the file folder, root and include folders |
| Dart | relative `import`/`export`/`part` |

Other source files are counted in the inventory and directory overview without import edges.

### Entry points

- **Declared**: `package.json` (`main`, `module`, `source`, string `browser`, `exports`, `bin`, including workspace/sub-package manifests), Python console scripts (`pyproject.toml`, `setup.cfg`, `setup.py`), `Cargo.toml` `[[bin]]`/`[lib]` paths, `deno.json(c)` `main`/`exports`, and `composer.json` `bin`. Unresolved targets (for example build output in `dist/`) are listed with their target.
- **Likely (guesses, each with reasons)**: `start`/`dev`/`serve`/`preview`/`run` package scripts, conventional start filenames, framework startup calls (`createRoot`, `createApp`, `createServer`, `.listen`, `Deno.serve`, `Bun.serve`), `require.main === module`, `if __name__ == "__main__"`, `func main`, `fn main`, `static void main` / `fun main`, C# `Main`, C/C++ `main()`, Ruby `__FILE__ == $0`, Dart `main()`, Swift `@main`, shebangs and conventional files.
- Files in test/example/benchmark/demo folders are listed but deprioritized. When only such entries exist (or none), the reading order starts from core hubs.

### Reading order and graph

The reading order starts from primary entry points and follows imports. When a library declares no entry point, it starts from the most-imported hubs. The report also lists core hubs, static strongly connected groups (import cycles), orphans and a directory overview.

Static heuristic analysis, not a compiler, bundler or call graph: external packages, dynamic/computed imports and generated code are ignored or listed as unresolved. Dependency and build folders (`node_modules`, `vendor`, `dist`, `build`, `out`, `coverage`, `target`, virtualenvs, caches, `.git`) are skipped.

### Tests

```sh
python3 -m unittest discover -s tests
```

## Browser explorer

Use Node.js 20+, npm and Python 3. From this directory:

```sh
npm install
npm run build
python3 -m http.server 8000 --bind 127.0.0.1 --directory dist
```

Open http://127.0.0.1:8000 in a browser with directory selection support. The build copies the TypeScript parser and its notices locally. No network connection is needed after setup. Files are parsed in memory, never uploaded or executed.

Try the sample or choose Open folder. Arrows point from importer to imported file. Search paths or click a file to see both directions. Drag empty space to pan, scroll or use +/− to zoom, and click the percentage to fit. Amber warnings indicate missing relative references.

<a name="entry-points"></a>**Entry points** (the button in the toolbar) lists declared package entry points separately from likely starts:

- Declared: `main`, `module`, string `browser`, `exports` targets and `bin` paths from the root `package.json`, when they resolve to a mapped file. Declared targets that point outside the map (for example build output in `dist/`) are listed as unresolved. Entry files get a colored left edge on the map.
- Likely starts (guesses): files named like `index`, `main`, `app`, `server`, `client`, `cli`, `bootstrap` or `entry` at the root or directly under `src/` with no importers; files referenced by `start`/`dev`/`serve`/`preview`/`launch`/`run` package scripts; and files that call common startup functions (`createRoot`, `createApp`, `createServer`, `.listen`, `Deno.serve`, `Bun.serve`), check `require.main === module`, or begin with a Node shebang. Each finding shows the reasons it was selected.

Select a file and use **Follow imports** to highlight every file it imports directly or indirectly; **Stop** clears the highlight.

Supports JS/TS, JSX/TSX, CommonJS and ESM extensions, literal relative imports, require calls and re-exports. Looks for exact files, TS equivalents of JS paths, inferred extensions and directory indexes. This is a static approximation, not a bundler: packages, aliases and computed paths are ignored. Non-code relative imports may appear unresolved. Common dependency and generated directories including node_modules, vendor, build, dist, out and coverage are skipped.

MIT; the bundled TypeScript parser retains its own license and notices.

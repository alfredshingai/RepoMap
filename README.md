# RepoMap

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

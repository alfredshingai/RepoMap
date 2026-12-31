"""Language detection and repository conventions."""

import re

LANG_BY_EXT = {
    "js": "JavaScript", "jsx": "JavaScript", "mjs": "JavaScript", "cjs": "JavaScript",
    "ts": "TypeScript", "tsx": "TypeScript", "mts": "TypeScript", "cts": "TypeScript",
    "py": "Python", "pyw": "Python",
    "go": "Go",
    "rs": "Rust",
    "java": "Java",
    "kt": "Kotlin", "kts": "Kotlin",
    "rb": "Ruby",
    "php": "PHP",
    "c": "C", "h": "C/C++ header",
    "cc": "C++", "cpp": "C++", "cxx": "C++", "hpp": "C++", "hh": "C++", "hxx": "C++",
    "cs": "C#",
    "swift": "Swift",
    "scala": "Scala",
    "dart": "Dart",
    "lua": "Lua",
    "ex": "Elixir", "exs": "Elixir",
    "erl": "Erlang",
    "hs": "Haskell",
    "clj": "Clojure", "cljs": "Clojure",
    "fs": "F#", "fsx": "F#",
    "pl": "Perl",
    "r": "R",
    "jl": "Julia",
    "zig": "Zig",
    "nim": "Nim",
    "groovy": "Groovy", "gradle": "Groovy",
    "m": "Objective-C", "mm": "Objective-C",
    "lua": "Lua",
    "vue": "Vue",
    "svelte": "Svelte",
    "astro": "Astro",
    "sql": "SQL",
    "sh": "Shell", "bash": "Shell", "zsh": "Shell",
    "ps1": "PowerShell",
    "vb": "Visual Basic",
    "asm": "Assembly", "s": "Assembly",
}

JS_EXTS = ("ts", "tsx", "js", "jsx", "mts", "cts", "mjs", "cjs", "d.ts")

IGNORED_DIRS = {
    "node_modules", "bower_components", "vendor", "dist", "build", "out",
    "coverage", "target", ".git", ".hg", ".svn", ".next", ".nuxt", ".output",
    ".cache", ".yarn", ".turbo", ".parcel-cache", ".svelte-kit", ".vite",
    ".vercel", ".venv", "venv", "env", "__pycache__", ".tox", ".nox",
    ".mypy_cache", ".pytest_cache", ".ruff_cache", ".pytype", ".eggs",
    "site-packages", ".gradle", ".idea", ".vscode", "pods", "deriveddata",
    "storybook-static", ".dart_tool", ".terraform", ".angular", ".nx",
    "obj", "tmp", "temp", ".sass-cache", ".next-turbo", "htmlcov",
    "jspm_packages", ".docusaurus",
}

SWIFT_SKIP = {"pods"}

MANIFESTS = (
    "package.json", "pyproject.toml", "setup.py", "setup.cfg", "requirements.txt",
    "Cargo.toml", "go.mod", "pom.xml", "build.gradle", "build.gradle.kts",
    "Gemfile", "composer.json", "deno.json", "deno.jsonc", "tsconfig.json",
    "jsconfig.json", "Makefile", "CMakeLists.txt", "Dockerfile", "compose.yaml",
    "docker-compose.yml", "*.sln", "*.csproj", "pubspec.yaml", "Package.swift",
)

CODE_EXTENSIONS = set(LANG_BY_EXT)

CONVENTIONAL_STEMS = {
    "index", "main", "app", "server", "client", "cli", "bootstrap", "entry",
    "manage", "wsgi", "asgi", "run", "application", "program", "startup",
}

JS_STARTUP = [
    (r"\bcreateRoot\s*\(", "Calls createRoot()"),
    (r"\bhydrateRoot\s*\(", "Calls hydrateRoot()"),
    (r"\bcreateApp\s*\(", "Calls createApp()"),
    (r"\bbootstrapApplication\s*\(", "Calls bootstrapApplication()"),
    (r"\bDeno\.serve\s*\(", "Calls Deno.serve()"),
    (r"\bBun\.serve\s*\(", "Calls Bun.serve()"),
    (r"\bcreateServer\s*\(", "Calls createServer()"),
    (r"\.listen\s*\(", "Calls .listen()"),
    (r"\bReactDOM\.(?:render|hydrate)\s*\(", "Calls ReactDOM.render()"),
    (r"require\.main\s*===\s*module", "Checks require.main === module"),
    (r"^\s*#!.*\bnode\b", "Node shebang"),
]

PYTHON_STARTUP = [
    (r"__name__\s*==\s*['\"]__main__['\"]", "Has if __name__ == '__main__' guard"),
    (r"^\s*#!.*\bpython", "Python shebang"),
]

GO_STARTUP = [(r"(?m)^\s*func\s+main\s*\(\s*\)", "Declares func main() in package main")]
RUST_STARTUP = [(r"(?m)^\s*(?:pub\s+)?fn\s+main\s*\(\s*\)", "Declares fn main()")]
JAVA_STARTUP = [(r"static\s+void\s+main\s*\(", "Declares static void main()")]
KOTLIN_STARTUP = [(r"(?m)^\s*fun\s+main\s*\(", "Declares fun main()")]
CSHARP_STARTUP = [
    (r"static\s+(?:async\s+)?(?:void|int|Task(?:<int>)?)\s+Main\s*\(", "Declares static Main()"),
]
RUBY_STARTUP = [(r"__FILE__\s*==\s*\$0", "Has __FILE__ == $0 guard")]
CPP_STARTUP = [(r"(?m)^\s*(?:int|signed|auto)\s+main\s*\([^;]*$", "Declares main()")]
SWIFT_STARTUP = [(r"@main\b", "Uses @main attribute")]
DART_STARTUP = [(r"(?m)^\s*(?:void\s+main\s*\(|Future\s*<\s*void\s*>\s+main\s*\()", "Declares main()")]
SCALA_STARTUP = [(r"(?m)^\s*def\s+main\s*\(", "Declares def main()")]
PHP_STARTUP = [(r"(?m)^\s*<\?php", "PHP entry file")]

SIGNAL_RULES = {
    "JavaScript": JS_STARTUP,
    "TypeScript": JS_STARTUP,
    "Python": PYTHON_STARTUP,
    "Go": GO_STARTUP,
    "Rust": RUST_STARTUP,
    "Java": JAVA_STARTUP,
    "Kotlin": KOTLIN_STARTUP,
    "C#": CSHARP_STARTUP,
    "Ruby": RUBY_STARTUP,
    "C": CPP_STARTUP,
    "C++": CPP_STARTUP,
    "C/C++ header": CPP_STARTUP,
    "Swift": SWIFT_STARTUP,
    "Dart": DART_STARTUP,
    "Scala": SCALA_STARTUP,
    "PHP": PHP_STARTUP,
}

CONVENTION_FILES = {
    ".py": {"main.py", "app.py", "manage.py", "wsgi.py", "asgi.py", "__main__.py", "run.py", "server.py"},
    ".go": {"main.go"},
    ".rs": {"main.rs", "lib.rs"},
    ".rb": {"config.ru", "Rakefile", "bin/rails", "bin/setup", "bin/console", "bin/rake"},
    ".php": {"index.php", "public/index.php", "artisan"},
    ".dart": {"lib/main.dart", "bin/main.dart"},
    ".swift": {"main.swift"},
}


SECONDARY_SEGMENTS = {
    "example", "examples", "demo", "demos", "sample", "samples", "test", "tests",
    "__tests__", "spec", "specs", "benchmark", "benchmarks", "bench", "benches",
    "fixture", "fixtures", "mock", "mocks", "stub", "stubs", "doc", "docs",
}
_SECONDARY_WORDS = {"test", "tests", "spec", "specs", "bench", "benchmark", "example", "examples", "mock", "mocks", "fixture", "fixtures", "demo", "demos"}


def is_secondary(path):
    parts = path.lower().split("/")
    if any(p in SECONDARY_SEGMENTS for p in parts[:-1]):
        return True
    name = parts[-1]
    stem = name.rsplit(".", 1)[0]
    expanded = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", stem)
    words = set(re.split(r"[._\-\s]+", expanded.lower()))
    return bool(words & _SECONDARY_WORDS)


def language_for(path):
    name = path.rsplit("/", 1)[-1]
    if name.lower().endswith(".d.ts"):
        return "TypeScript"
    ext = name.rsplit(".", 1)[-1].lower() if "." in name else ""
    return LANG_BY_EXT.get(ext)


def is_minified(path):
    name = path.rsplit("/", 1)[-1].lower()
    return name.endswith(".min.js") or name.endswith(".min.mjs") or name.endswith(".min.cjs") or name.endswith(".bundle.js")

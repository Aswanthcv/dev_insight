"""Language detection, file classification and ignore rules.

Nothing here executes repository code; files are only read as bytes.
"""
from __future__ import annotations

from dataclasses import dataclass

# Directories never worth indexing.
IGNORED_DIRS = {
    ".git", ".hg", ".svn", ".bzr",
    "node_modules", "bower_components", "jspm_packages",
    "venv", ".venv", "env", ".env", "virtualenv",
    "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache",
    ".tox", ".nox", ".eggs", ".idea", ".vscode", ".cursor",
    "dist", "build", "out", "coverage", "htmlcov", ".next", ".nuxt",
    "target", "vendor", ".gradle", ".terraform", ".dart_tool",
    ".cache", ".parcel-cache", ".sass-cache", "eggs", "*.egg-info",
}

# Files excluded from AI indexing because they look like secrets.
SECRET_FILENAMES = {
    ".env", ".env.local", ".env.production", ".env.development",
    ".npmrc", ".pypirc", ".netrc", "netrc", "credentials",
    "credentials.json", "service-account.json", "secrets.json",
    "secrets.yaml", "secrets.yml", "secrets.toml", ".secrets.yaml",
    ".ssh", "id_rsa", "id_ed25519", "id_dsa", "id_ecdsa",
    ".htpasswd", "keystore.jks", "terraform.tfstate",
}
SECRET_SUFFIXES = (
    ".pem", ".key", ".p12", ".pfx", ".jks", ".keystore", ".ppk",
    ".crt", ".cer", ".der", ".gpg", ".asc", ".ovpn", ".kdbx",
)
SECRET_PREFIXES = ("id_rsa", "id_ed25519", "id_dsa", "id_ecdsa")

# Binary / media extensions — never read as text.
BINARY_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".ico", ".bmp", ".webp", ".tif",
    ".tiff", ".svg", ".pdf", ".zip", ".tar", ".gz", ".tgz", ".bz2",
    ".xz", ".7z", ".rar", ".jar", ".war", ".ear", ".exe", ".dll",
    ".so", ".dylib", ".pyc", ".pyo", ".class", ".o", ".a", ".lib",
    ".woff", ".woff2", ".ttf", ".otf", ".eot", ".mp3", ".mp4", ".mov",
    ".avi", ".wav", ".flac", ".ogg", ".webm", ".sqlite", ".sqlite3",
    ".db", ".mdb", ".bin", ".dat", ".iso", ".img", ".dmg", ".pak",
    ".pack", ".idx", ".swp", ".swo", ".DS_Store", ".log", ".tmp",
    ".bak", ".orig", ".rej", ".egg", ".whl", ".deb", ".rpm", ".msi",
}

# Large generated artifacts skipped even when not binary.
GENERATED_FILENAMES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock",
    "Pipfile.lock", "composer.lock", "Cargo.lock", "go.sum",
    "gemfile.lock", "uv.lock",
}
GENERATED_SUFFIXES = (".min.js", ".min.css", ".min.map", ".map",
                      ".bundle.js", ".lock", ".pyc")

LANGUAGE_BY_EXTENSION = {
    ".py": "python", ".pyi": "python",
    ".js": "javascript", ".mjs": "javascript", ".cjs": "javascript",
    ".jsx": "javascript",
    ".ts": "typescript", ".tsx": "typescript",
    ".md": "markdown", ".markdown": "markdown",
    ".rst": "rst", ".txt": "text",
    ".html": "html", ".htm": "html", ".vue": "html", ".svelte": "html",
    ".css": "css", ".scss": "css", ".less": "css",
    ".json": "json", ".yml": "yaml", ".yaml": "yaml",
    ".toml": "toml", ".ini": "ini", ".cfg": "ini", ".conf": "ini",
    ".sh": "shell", ".bash": "shell", ".zsh": "shell", ".bat": "shell",
    ".ps1": "shell",
    ".sql": "sql",
    ".go": "go", ".rs": "rust", ".java": "java", ".kt": "kotlin",
    ".rb": "ruby", ".php": "php", ".c": "c", ".h": "c", ".cpp": "cpp",
    ".hpp": "cpp", ".cc": "cpp", ".cs": "csharp", ".swift": "swift",
    ".scala": "scala", ".lua": "lua", ".pl": "perl", ".r": "r",
    ".dart": "dart", ".ex": "elixir", ".exs": "elixir",
    ".erl": "erlang", ".hs": "haskell", ".clj": "clojure",
    ".zig": "zig", ".m": "objective-c",
    ".dockerfile": "dockerfile", ".tf": "terraform",
}

MANIFEST_FILENAMES = {
    "requirements.txt", "requirements-dev.txt", "requirements-test.txt",
    "setup.py", "setup.cfg", "pyproject.toml", "package.json",
    "pipfile", "cargo.toml", "go.mod", "pom.xml", "build.gradle",
    "gemfile", "composer.json",
}

DOC_EXTENSIONS = {".md", ".markdown", ".rst", ".txt"}
CONFIG_EXTENSIONS = {".ini", ".cfg", ".conf", ".yml", ".yaml", ".toml",
                     ".properties", ".env.example", ".editorconfig"}


@dataclass
class FileDecision:
    relative_path: str
    language: str
    kind: str          # source | document | manifest | config | other
    skip: bool = False
    reason: str = ""   # binary | secret | generated | ignored | oversized


def classify(path: str, size: int, max_file_bytes: int) -> FileDecision:
    """Decide whether a file is indexed and how it is classified."""
    normalized = path.replace("\\", "/")
    lower = normalized.lower()
    name = normalized.rsplit("/", 1)[-1]
    name_lower = name.lower()
    suffix = ""
    dot = name_lower.rfind(".")
    if dot > 0:
        suffix = name_lower[dot:]

    # Directory-level ignore rules (also applied to each path segment).
    segments = [s for s in normalized.split("/") if s]
    for segment in segments[:-1]:
        if segment in IGNORED_DIRS or segment.endswith(".egg-info"):
            return FileDecision(normalized, "text", "other", True, "ignored")

    if name_lower in SECRET_FILENAMES or name_lower.startswith(SECRET_PREFIXES) \
            or suffix in SECRET_SUFFIXES or ".env." in name_lower:
        return FileDecision(normalized, "text", "other", True, "secret")
    if name_lower in GENERATED_FILENAMES or lower.endswith(GENERATED_SUFFIXES):
        return FileDecision(normalized, "text", "other", True, "generated")
    if suffix in BINARY_EXTENSIONS or name_lower == "ds_store":
        return FileDecision(normalized, "text", "other", True, "binary")
    if size > max_file_bytes:
        return FileDecision(normalized, "text", "other", True, "oversized")

    language = LANGUAGE_BY_EXTENSION.get(suffix, "text")
    if name_lower == "dockerfile" or name_lower.startswith("dockerfile."):
        language = "dockerfile"

    if name_lower in MANIFEST_FILENAMES or name_lower.startswith("requirements"):
        kind = "manifest"
    elif suffix in DOC_EXTENSIONS and language in ("markdown", "rst", "text"):
        kind = "document"
    elif suffix in CONFIG_EXTENSIONS or language in (
        "yaml", "toml", "ini", "json", "dockerfile", "terraform"
    ):
        # package.json / pyproject.toml already classified as manifests.
        kind = "config"
    elif language in (
        "python", "javascript", "typescript", "go", "rust", "java",
        "kotlin", "ruby", "php", "c", "cpp", "csharp", "swift", "scala",
        "shell", "sql", "html", "css", "lua", "perl", "r", "dart",
        "elixir", "erlang", "haskell", "clojure", "zig", "objective-c",
    ):
        kind = "source"
    else:
        kind = "other"

    return FileDecision(normalized, language, kind)


PARSER_SUPPORTED_LANGUAGES = {"python", "javascript", "typescript"}
DOCUMENT_LANGUAGES = {"markdown", "rst", "text"}

"""Read-only release checklist for small creative and software projects."""
import argparse
import json
import re
from pathlib import Path

MAX_BYTES = 512 * 1024
SKIP = {".git", ".venv", "node_modules", "__pycache__"}
TEXT_EXT = {".txt", ".md", ".json", ".yaml", ".yml", ".toml", ".ini", ".py", ".js", ".ts", ".html", ".css", ".sh", ".csv"}
MARKERS = {
    "private-key": re.compile(r"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----"),
    "credential-literal": re.compile(r"""(?im)^[ \t]*(?:["']?)(?:api[_-]?key|access[_-]?token|client[_-]?secret|password)(?:["']?)[ \t]*[:=][ \t]*["'][^"'\n]{12,}["']"""),
}


def review(root, required=()):
    root = Path(root).resolve(strict=True)
    if not root.is_dir():
        raise ValueError("project path must be a directory")
    findings = []
    scanned = 0

    def add(level, code, path):
        findings.append({"level": level, "code": code, "path": path})

    for name in sorted(set(required)):
        rel = Path(name)
        if rel.is_absolute() or ".." in rel.parts:
            raise ValueError("required paths must be relative to the project")
        path = root / rel
        if not path.resolve().is_relative_to(root):
            raise ValueError("required path resolves outside the project")
        if not path.is_file():
            add("error", "missing-required-file", rel.as_posix())

    def onerror(exc):
        add("warning", "directory-not-readable", str(Path(exc.filename).relative_to(root)))

    import os
    for directory, dirs, files in os.walk(root, followlinks=False, onerror=onerror):
        current = Path(directory)
        for name in sorted(dirs):
            if name not in SKIP and (current / name).is_symlink():
                add("warning", "symlink-skipped", (current / name).relative_to(root).as_posix())
        dirs[:] = sorted(name for name in dirs if name not in SKIP and not (current / name).is_symlink())
        for name in sorted(files):
            p = current / name
            rel = p.relative_to(root).as_posix()
            if p.is_symlink():
                add("warning", "symlink-skipped", rel)
                continue
            if not p.is_file():
                add("warning", "nonregular-file-skipped", rel)
                continue
            if (name == ".env" or name.startswith(".env.")) and name not in {".env.example", ".env.sample", ".env.template"}:
                add("error", "environment-file", rel)
            if p.suffix.lower() in {".pem", ".key", ".p12", ".pfx"}:
                add("error", "possible-private-key-file", rel)
            if name.lower() in {"credentials.json", "secrets.json", "id_rsa", "id_ed25519"}:
                add("error", "sensitive-filename", rel)
            if p.suffix.lower() not in TEXT_EXT:
                continue
            try:
                with p.open("rb") as file:
                    data = file.read(MAX_BYTES + 1)
                if len(data) > MAX_BYTES:
                    add("warning", "large-text-skipped", rel)
                    continue
                content = data.decode("utf-8")
            except (OSError, UnicodeError):
                add("warning", "text-not-readable", rel)
                continue
            scanned += 1
            for code, pattern in MARKERS.items():
                if pattern.search(content):
                    add("warning", code, rel)
    return {"scanned_text_files": scanned, "findings": findings}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="directory to review")
    parser.add_argument("--require", action="append", default=[], metavar="PATH", help="required relative file (repeatable)")
    parser.add_argument("--json", action="store_true", help="emit a JSON report")
    args = parser.parse_args(argv)
    try:
        report = review(args.project, args.require)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if args.json:
        print(json.dumps(report, indent=2, ensure_ascii=False))
    else:
        print(f"Scanned text files: {report['scanned_text_files']}")
        for item in report["findings"]:
            print(f"{item['level'].upper()}: {item['code']} — {item['path']}")
        if not report["findings"]:
            print("No configured checks flagged an issue. Manual review still required.")
    return 1 if report["findings"] else 0


if __name__ == "__main__":
    raise SystemExit(main())

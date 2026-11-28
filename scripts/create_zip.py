"""Builds gamewala-project.zip at the repo root (works on Windows and Linux).
Excludes node_modules, virtualenvs, .env, __pycache__, media uploads, build caches, databases and logs."""
import os
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "gamewala-project.zip")
SKIP_DIRS = {"node_modules", "venv", ".venv", "env", "__pycache__", "media", "dist", "build", ".git", "staticfiles", ".pytest_cache",
             ".vite", "backups", ".idea", ".vscode"}
SKIP_FILES = {".env", "gamewala-project.zip", "db.sqlite3", "queue.sqlite3", "bridge.log", "config.ini"}
SKIP_EXT = {".pyc", ".log", ".sqlite3"}


def main():
    n = 0
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as z:
        for base, dirs, files in os.walk(ROOT):
            dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
            for f in files:
                if f in SKIP_FILES or os.path.splitext(f)[1] in SKIP_EXT:
                    continue
                full = os.path.join(base, f)
                z.write(full, os.path.join("gamewala", os.path.relpath(full, ROOT)))
                n += 1
    print(f"Wrote {OUT} ({n} files, {os.path.getsize(OUT) // 1024} KB)")


if __name__ == "__main__":
    main()

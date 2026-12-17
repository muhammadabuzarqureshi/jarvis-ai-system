"""Memory for J.A.R.V.I.S.: full-text search over folders you choose.

    python jarvis_memory.py <folder> [<folder> ...]   add or refresh folders
    python jarvis_memory.py --list                    show what is stored
    python jarvis_memory.py --clear                   forget everything

Everything stays in one SQLite file on this computer.
"""

import os
import re
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

from jarvis_core import data_dir, setup_console

CHUNK_SIZE = 1000
OVERLAP = 200
MAX_FILE_BYTES = 1_000_000
TEXT_FILES = {".py", ".md", ".txt", ".json", ".js", ".jsx", ".ts", ".tsx", ".html", ".css",
              ".sh", ".yaml", ".yml", ".toml", ".rs", ".c", ".h", ".java", ".sql", ".csv"}
SKIP_FOLDERS = {"node_modules", "__pycache__", "dist", "build", "venv", "env", "target"}
# Files that often hold passwords or keys.
SECRET_FILES = re.compile(r"secret|credential|password|token|service_account|jarvis_config", re.IGNORECASE)

# Words that would match almost every document.
STOP_WORDS = set(
    "a an and are as at be but by can could did do does for from had has have how i if in into is it its "
    "me my of on or our please should sir so tell than that the their them then there these they this to "
    "us was we were what when where which who why will with would write you your jarvis about".split())


def _connect():
    db = sqlite3.connect(data_dir() / "jarvis_memory.db")
    db.execute("CREATE VIRTUAL TABLE IF NOT EXISTS memory USING fts5("
               "body, source UNINDEXED, folder UNINDEXED, tokenize='porter unicode61')")
    return db


def _chunks(text):
    step = CHUNK_SIZE - OVERLAP
    for start in range(0, max(len(text) - OVERLAP, 1), step):
        yield text[start:start + CHUNK_SIZE]


def _files(folder):
    for root, dirs, names in os.walk(folder):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in SKIP_FOLDERS]
        for name in names:
            path = Path(root, name)
            if path.suffix.lower() in TEXT_FILES and not SECRET_FILES.search(name) \
                    and not name.startswith("."):
                yield path


def index_folder(folder):
    """Stores the text files of a folder. Returns (files, pieces)."""
    folder = Path(folder).expanduser().resolve()
    if not folder.is_dir():
        raise NotADirectoryError(f"This folder does not exist: {folder}")
    files = pieces = 0
    with closing(_connect()) as db, db:
        db.execute("DELETE FROM memory WHERE folder = ?", (str(folder),))
        for path in _files(folder):
            try:
                if path.stat().st_size > MAX_FILE_BYTES:
                    continue
                text = path.read_text(encoding="utf-8")
            except (OSError, UnicodeDecodeError):
                continue
            if not text.strip():
                continue
            files += 1
            source = (Path(folder.name) / path.relative_to(folder)).as_posix()
            for chunk in _chunks(text):
                db.execute("INSERT INTO memory VALUES (?, ?, ?)", (chunk, source, str(folder)))
                pieces += 1
    return files, pieces


def query_memory(query, n_results=3):
    """Returns the stored text that fits a question best, or ''."""
    if not (data_dir() / "jarvis_memory.db").exists():
        return ""
    words = [w for w in re.findall(r"\w+", query.lower()) if w not in STOP_WORDS and len(w) > 1]
    if not words:
        return ""
    match = " OR ".join(f'"{w}"' for w in dict.fromkeys(words))
    try:
        with closing(_connect()) as db:
            rows = db.execute("SELECT source, body FROM memory WHERE memory MATCH ? ORDER BY rank LIMIT ?",
                              (match, n_results)).fetchall()
    except sqlite3.Error:
        return ""
    return "\n".join(f"--- {source} ---\n{body}" for source, body in rows)


def list_folders():
    with closing(_connect()) as db:
        return db.execute("SELECT folder, COUNT(DISTINCT source) FROM memory GROUP BY folder").fetchall()


def clear():
    with closing(_connect()) as db, db:
        db.execute("DELETE FROM memory")


def main(args):
    if not args or args[0] in ("-h", "--help"):
        print(__doc__)
    elif args[0] == "--clear":
        clear()
        print("Memory cleared.")
    elif args[0] == "--list":
        rows = list_folders()
        for folder, count in rows:
            print(f"{folder}  ({count} files)")
        if not rows:
            print("The memory is empty.")
    else:
        for folder in args:
            try:
                files, pieces = index_folder(folder)
            except NotADirectoryError as err:
                print(err)
                return 1
            print(f"Stored {files} files ({pieces} pieces) from {folder}")
    return 0


if __name__ == "__main__":
    setup_console()
    sys.exit(main(sys.argv[1:]))

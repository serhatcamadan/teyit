"""TEYIT · tools/scan_secrets.py — no API keys or auth headers in the repo or the LLM cache        v1 · 2026-11-26
Scans every git-tracked file plus everything under data/llm_cache/ (cache files are committed, and an echoed request
could carry a header). Prints file:line and the pattern NAME only — never the matched text. Exit 1 on any hit.
  python tools/scan_secrets.py
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

KOK = Path(__file__).resolve().parents[1]
PATTERNS = {
    "openai_key": re.compile(r"sk-(proj-)?[A-Za-z0-9_-]{20,}"),
    "bearer": re.compile(r"Bearer\s+[A-Za-z0-9._-]{10,}"),
    "auth_header": re.compile(r'"[Aa]uthorization"\s*:'),
    "key_assignment": re.compile(r"(OPENAI_API_KEY|TEYIT_DENETIM_TUZ)\s*=\s*['\"]?[A-Za-z0-9_-]{12,}"),
    "private_key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
}
JSON_ONLY = {"auth_header"}      # code legitimately builds the header from the environment; data files must never hold it
SKIP = {"tools/scan_secrets.py", "tests/test_security.py"}       # these files contain the patterns themselves


def files() -> list[Path]:
    r = subprocess.run(["git", "ls-files"], cwd=KOK, capture_output=True, text=True, check=False)
    tracked = [KOK / f for f in r.stdout.splitlines()] if r.returncode == 0 else \
        [p for p in KOK.rglob("*") if p.is_file() and ".venv" not in p.parts and ".git" not in p.parts]
    cache = list((KOK / "data/llm_cache").rglob("*.json")) if (KOK / "data/llm_cache").exists() else []
    return sorted({p for p in tracked + cache if p.is_file() and str(p.relative_to(KOK)) not in SKIP})


def scan_file(p: Path) -> list[tuple[int, str]]:
    try:
        lines = p.read_text("utf-8").splitlines()
    except (UnicodeDecodeError, OSError):
        return []
    active = {n: rx for n, rx in PATTERNS.items() if n not in JSON_ONLY or p.suffix in (".json", ".jsonl")}
    return [(i, name) for i, line in enumerate(lines, 1) for name, rx in active.items() if rx.search(line)]


def main() -> int:
    fs = files()
    hits = [(p, i, n) for p in fs for i, n in scan_file(p)]
    for p, i, n in hits:
        print(f"{p.relative_to(KOK)}:{i}: {n}")
    print(f"scanned {len(fs)} files · {len(hits)} findings")
    return 1 if hits else 0


if __name__ == "__main__":
    sys.exit(main())

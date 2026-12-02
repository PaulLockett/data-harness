"""data-harness publish_check — the gate between a local skill and the public repo.

A skill folder is private until it is promoted (see CONTRIBUTING.md).
`dh publish-check <skill-path>` runs the mechanical half of promotion
(`--all` runs it for every skill git already tracks):

1. `dh check-skill` passes.
2. No file names a home directory, an email address, a provider key, or a
   password written next to the word "password" or "credentials".
3. No term from `$DH_SCRATCH_DIR/private-terms.txt` appears (your own list:
   one term per line — a name, an employer, a client. It never leaves your
   machine, so the public repo does not learn what you consider private).
4. No file is over 5 MB and the skill is under 25 MB (raw captures stay
   out; fixtures carry the small canonical record).

Inside a git checkout it reads the files git tracks or would track in the
folder (so a raw capture you have ignored is not counted); a folder git
ignores entirely, which is every skill not yet promoted, is read whole.

An accepted exception is one line in `<skill>/.publish-allow`: the exact
matched text, then ` # why`. It ships with the skill, so a reviewer sees it.

Passing this is necessary, not sufficient. It cannot tell whether a source's
terms allow the capture or whether a row names a living person; the closing
reminder lists what only a reader can check.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

MAX_FILE, MAX_SKILL = 5 * 2**20, 25 * 2**20
SKIP_DIRS = {"__pycache__", ".git", ".venv"}

_SECRET_WORD = r"(?:pass(?:word|wd)|credentials?|secret|api[_-]?key|access[_-]?token|auth[_-]?token)"
RULES = [
    ("home-path", re.compile(r"/Users/[A-Za-z0-9._-]+|/home/[a-z_][a-z0-9._-]*/|[A-Z]:\\Users\\[A-Za-z0-9._-]+")),
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}")),
    ("provider-key", re.compile(
        r"\bsk-[A-Za-z0-9]{20,}|\bAKIA[0-9A-Z]{16}\b|\bgh[pousr]_[A-Za-z0-9]{30,}|\bxox[baprs]-[A-Za-z0-9-]{10,}"
        r"|\baccess-(?:production|sandbox|development)-[0-9a-f-]{20,}"
        r"|\beyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}|Bearer\s+[A-Za-z0-9._-]{20,}")),
    # `password = "hunter2"` in code or config.
    ("secret-assignment", re.compile(
        r"(?i)\b" + _SECRET_WORD + r"\b\s*[=:]\s*[\"'][^\"'\s]{6,}[\"']")),
    # `Credentials to use: someone@example.org / S3cret!value` in prose.
    ("secret-in-prose", re.compile(
        r"(?i)\b(?:pass(?:word|wd)|credentials?)\b[^\n]{0,80}?[/:,]\s*"
        r"(?=[^\s`\"']*[0-9])(?=[^\s`\"']*[A-Za-z])(?=[^\s`\"']*[^A-Za-z0-9\s`\"'_./-])[^\s`\"']{8,}")),
]


def _private_terms() -> list[str]:
    f = Path(os.environ.get("DH_SCRATCH_DIR", "~/.data-harness")).expanduser() / "private-terms.txt"
    if not f.exists():
        return []
    return [t.strip() for t in f.read_text().splitlines() if t.strip() and not t.startswith("#")]


def _allowed(skill: Path) -> set[str]:
    f = skill / ".publish-allow"
    if not f.exists():
        return set()
    return {ln.split(" # ")[0].strip() for ln in f.read_text().splitlines() if ln.strip() and not ln.startswith("#")}


def _files(skill: Path) -> list[Path]:
    """The files that are, or would become, public."""
    try:
        out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z", "--", "."],
                             cwd=skill, capture_output=True, text=True, check=True).stdout
        listed = [skill / p for p in out.split("\0") if p and (skill / p).is_file()]
    except (OSError, subprocess.CalledProcessError):
        listed = []
    return sorted(listed or (p for p in skill.rglob("*") if p.is_file()))


def scan(skill: Path) -> list[str]:
    """Findings for one skill folder, as `path:line: rule: matched text`."""
    allowed, terms, findings, total = _allowed(skill), _private_terms(), [], 0
    term_rx = re.compile("|".join(re.escape(t) for t in terms), re.I) if terms else None
    for f in _files(skill):
        if SKIP_DIRS & set(f.relative_to(skill).parts) or f.name in {".DS_Store", ".publish-allow"}:
            continue
        size = f.stat().st_size
        total += size
        rel = f.relative_to(skill)
        if size > MAX_FILE:
            findings.append(f"{rel}: size: {size / 2**20:.1f} MB is over the 5 MB per-file limit")
            continue
        try:
            text = f.read_text()
        except UnicodeDecodeError:
            continue  # binary fixture input; the size limits are its only check
        for n, line in enumerate(text.splitlines(), 1):
            for rule, rx in RULES + ([("private-term", term_rx)] if term_rx else []):
                for m in rx.finditer(line):
                    hit = m.group(0)
                    if hit not in allowed:
                        shown = hit if rule in {"home-path", "email", "private-term"} else hit[:12] + "…"
                        findings.append(f"{rel}:{n}: {rule}: {shown}")
    if total > MAX_SKILL:
        findings.append(f"(skill): size: {total / 2**20:.1f} MB is over the 25 MB per-skill limit")
    return findings


REMINDER = """Mechanical checks passed. What only a reader can check (CONTRIBUTING.md):
  - the source's terms and robots.txt allow this capture, and SKILL.md says so
  - no fixture row identifies a living person
  - every status claim in SKILL.md and the case READMEs is true today"""


def _promoted() -> list[Path]:
    """Skills git tracks. `_template` and other `_` folders are scaffolds."""
    out = subprocess.run(["git", "ls-files", "interaction-skills/*/SKILL.md", "domain-skills/*/SKILL.md"],
                         capture_output=True, text=True, check=True).stdout
    return [Path(p).parent for p in out.split() if not Path(p).parent.name.startswith("_")]


def _all() -> int:
    """Every promoted skill, one line each; the full report for any that fail."""
    import contextlib, io
    failed = 0
    for skill in _promoted():
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            rc = main([str(skill)])
        if rc:
            failed += 1
            print(buf.getvalue().rstrip())
        else:
            print(f"ok   {skill}")
    return 1 if failed else 0


def main(argv: list) -> int:
    if not argv:
        print("usage: dh publish-check <skill-path> | --all", file=sys.stderr); return 2
    if argv[0] == "--all":
        return _all()
    skill = Path(argv[0])
    if not (skill / "SKILL.md").exists():
        print(f"{skill}: no SKILL.md — not a skill folder", file=sys.stderr); return 2
    from check_skill import main as check_main
    if check_main([str(skill)]) != 0:
        print(f"{skill}: publish-check FAILED (check-skill is not green)"); return 1
    findings = scan(skill)
    for line in findings:
        print(f"  ✗ {line}")
    if findings:
        print(f"{skill}: publish-check FAILED ({len(findings)} finding(s))"); return 1
    print(f"{skill}: publish-check ok\n{REMINDER}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

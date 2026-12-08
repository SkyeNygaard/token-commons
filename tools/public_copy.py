"""Build the public copy of this repository, or check that main could be copied today.

    python3 tools/public_copy.py --check                  scan what would be published; exit 1 on a problem
    python3 tools/public_copy.py OUT --repo OWNER/NAME     write the public copy into the empty folder OUT

Only files tracked by git are considered, so nothing local or ignored can slip in.
Private material stays behind (see PRIVATE). Links to it are turned into plain text.
Standard library only. Runs in the Checks job, so main stays ready to publish.
"""
import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HERE = "SkyeNygaard/token-commons"

# Working notes that do not go public (docs/history/design-notes.md §17, part 1).
PRIVATE = ("research/", "posts/", "tests/cloud-probe/", "local/")

# Things that must never be published. Each is (what it is, pattern).
FORBIDDEN = [
    ("an email address", re.compile(r"[\w.+-]+@(?!users\.noreply\.github\.com|example\.(?:org|com|net)\b|anthropic\.com\b)[\w-]+\.[a-z]{2,}", re.I)),
    ("a home folder path", re.compile(r"/Users/(?!ada\b|\w+/\.\.\.)\w+|/home/(?!runner\b|user\b|\w+/\.\.\.)\w+|[A-Z]:\\Users\\\w+")),
    ("a GitHub token", re.compile(r"\b(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{30,}|\bgithub_pat_[A-Za-z0-9_]{40,}")),
    ("an Anthropic or OpenAI key", re.compile(r"\bsk-(?:ant-)?[A-Za-z0-9_-]{24,}")),
    ("an AWS key", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("a private key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("a Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}")),
]
# A file may name a pattern above on purpose, to test for it. Those lines are allowed here.
ALLOWED_LINES = {
    "tools/public_copy.py": None,                     # this file lists the patterns
    "tests/test_public_copy.py": None,                # and this one tests them
    "tools/commons.py": re.compile(r"PERSONAL = re\.compile|/Users/ada"),
}
LINK_TO_PRIVATE = re.compile(r"\[([^\]]+)\]\((?:\.\./)*(" + "|".join(re.escape(p) for p in PRIVATE) + r")[^)]*\)")
TEXT = {".md", ".txt", ".html", ".json", ".jsonl", ".py", ".js", ".sql", ".yml", ".yaml", ".jsonc", ".sh", ""}


def tracked():
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
    return sorted(p for p in out.decode().split("\0") if p)


def public(paths):
    return [p for p in paths if not p.startswith(PRIVATE)]


def scan(rel, text):
    """Return the problems in one file's text."""
    problems = []
    allow = ALLOWED_LINES.get(rel, False)
    if allow is None:
        return problems
    for n, line in enumerate(text.splitlines(), 1):
        if allow and allow.search(line):
            continue
        for what, pattern in FORBIDDEN:
            if pattern.search(line):
                problems.append(f"{rel}:{n}: {what}")
    return problems


def rewrite(text, repo):
    text = LINK_TO_PRIVATE.sub(r"\1", text)
    return text.replace(HERE, repo) if repo else text


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("out", nargs="?", help="empty folder to write the public copy into")
    ap.add_argument("--repo", help="OWNER/NAME of the public repository, put in place of " + HERE)
    ap.add_argument("--check", action="store_true", help="only scan; write nothing")
    args = ap.parse_args(argv)
    if not args.check and not (args.out and args.repo):
        ap.error("give OUT and --repo, or --check")
    if args.repo and not re.fullmatch(r"[A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100}", args.repo):
        ap.error("--repo must look like owner/name")

    files, problems, dangling = public(tracked()), [], []
    out = Path(args.out).resolve() if args.out else None
    if out and out.exists() and any(out.iterdir()):
        ap.error(f"{out} is not empty")
    for rel in files:
        src = ROOT / rel
        if src.is_symlink():
            problems.append(f"{rel}: is a link")
            continue
        if src.suffix not in TEXT:
            if out:
                (out / rel).parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, out / rel)
            continue
        text = rewrite(src.read_text(errors="replace"), args.repo)
        problems += scan(rel, text)
        dangling += [f"{rel}: mentions {p}" for p in PRIVATE
                     if p in text and rel.endswith((".md", ".txt", ".html"))]
        if out:
            (out / rel).parent.mkdir(parents=True, exist_ok=True)
            (out / rel).write_text(text)

    print(f"{len(files)} files would be published; left out: {', '.join(PRIVATE)}")
    for d in dangling:
        print(f"note: {d} (left as plain text; the reader cannot open it)")
    for p in problems:
        print(f"PROBLEM: {p}")
    if problems:
        print("Not ready to publish.")
        return 1
    print("Ready to publish." if not out else f"Public copy written to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

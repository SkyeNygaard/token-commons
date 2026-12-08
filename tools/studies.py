#!/usr/bin/env python3
"""Token Commons: studies and findings. Standard library only.

A study is one piece of research, worked on in the open on a branch named
study/<id>. People and their agents add to it through pull requests into that
branch. When its leads say it is ready and a curator merges it into main, it
becomes a finding, and the website lists it.

    python3 tools/studies.py self-check
    python3 tools/studies.py new ID --title T --question Q --lead NAME [--task ID]... [--idea ID] [--plan PATH] [--practice]
    python3 tools/studies.py check [ID...]               check study folders on this checkout
    python3 tools/studies.py check-change BASE HEAD      check what a change between two commits touches
    python3 tools/studies.py publish                     on main: turn merged studies into findings
    python3 tools/studies.py build-site                  studies -> site/data/findings.json
    python3 tools/studies.py start                       on GitHub: open a study from a "Start a study" issue
    python3 tools/studies.py command                     on GitHub: act on /check, /merge or /ready in a pull request

Nothing in a study is ever run. Every job that can write to the repository
reads study files as data, with this program as it is on main.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
from commons import PERSONAL, dump, load, parse_form  # noqa: E402

ID = re.compile(r"[a-z0-9][a-z0-9-]{2,47}")
NAME = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})")       # a GitHub name
STATUSES = ("draft", "review", "finding", "retracted")
SECTIONS = ("Answer", "Evidence", "How it was done", "Reproducing this", "Limits", "What would change this")
OPTIONAL = ("Background", "References")       # in the template; may be deleted, but not left as the template wrote them
ANSWER_MAX = 600
TYPES = {"data": {".json", ".jsonl", ".csv", ".md", ".txt"}, "figures": {".svg", ".png"}, "ledger": {".json"},
         # code that re-creates the tables and figures. Kept and published; never run by the project's jobs,
         # except by hand in the "Re-run a study" job, which has no secrets and cannot write.
         "code": {".py", ".r", ".jl", ".js", ".mjs", ".ts", ".sh", ".sql", ".ipynb", ".md", ".txt", ".toml",
                  ".cfg", ".json", ".yaml", ".yml", ".lock", ".csv"},
         "inputs": {".json", ".jsonl", ".csv", ".md", ".txt"}}
DEPTH = {"data": 2, "figures": 2, "ledger": 2, "inputs": 6, "code": 3}     # inputs/ mirrors paths like results/<task>/<who>/x
KEPT = ("data/", "figures/", "ledger/", "inputs/")              # the trail: added to, never changed or removed
FILE_MAX, TOTAL_MAX, FILES_MAX = 500_000, 5_000_000, 100
OPEN_PER_PERSON = 3
REF = re.compile(r"(?<![\w/.-])((?:results|tasks|plans|studies)/[\w.-]+(?:/[\w.-]+)*)")
BOT = ("token-commons-bot", "41898282+github-actions[bot]@users.noreply.github.com")


def today():
    return dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")


# --- checking a study --------------------------------------------------------

def sections(text):
    """finding.md -> (title, {heading: body}). Only '# ' and '## ' headings count."""
    title, found, current = None, {}, None
    for line in text.splitlines():
        if line.startswith("# ") and title is None:
            title = line[2:].strip()
        elif line.startswith("## "):
            current = line[3:].strip()
            found[current] = []
        elif current:
            found[current].append(line)
    return title, {k: "\n".join(v).strip() for k, v in found.items()}


def check_files(folder):
    """Plain files of the kinds a study may hold, nothing large, nothing personal."""
    problems, total, count = [], 0, 0
    for here, dirs, files in os.walk(folder, followlinks=False):
        rel_dir = Path(here).relative_to(folder)
        for name in sorted(dirs + files):
            path, rel = Path(here) / name, (rel_dir / name).as_posix()
            if path.is_symlink() or not (path.is_file() or path.is_dir()):
                problems.append(f"{rel} is not a plain file or folder")
                continue
            if path.is_dir():
                top = rel.split("/")[0]
                if top not in TYPES or len(rel.split("/")) > DEPTH[top]:
                    problems.append(f"{rel}: folders may only be data/, figures/ and ledger/ (one level deep), code/ and inputs/")
                continue
            count += 1
            size = path.stat().st_size
            total += size
            top = rel.split("/")[0]
            if rel_dir == Path(".") and name not in ("study.json", "finding.md", "CITATION.cff"):
                problems.append(f"{rel}: only study.json and finding.md sit at the top; put data in data/")
            elif top in TYPES and path.suffix.lower() not in TYPES[top]:
                problems.append(f"{rel}: {top}/ takes {', '.join(sorted(TYPES[top]))} files only")
            elif size > FILE_MAX:
                problems.append(f"{rel} is larger than {FILE_MAX // 1000} KB")
            elif path.suffix.lower() != ".png" and PERSONAL.search(path.read_text(errors="replace")):
                problems.append(f"{rel} may contain a personal detail (an email address or a home folder path)")
    if count > FILES_MAX:
        problems.append(f"more than {FILES_MAX} files")
    if total > TOTAL_MAX:
        problems.append(f"more than {TOTAL_MAX // 1_000_000} MB in all")
    return problems


def check_study(folder, root=ROOT, stage="draft"):
    """folder: studies/<id>/, in any checkout. root: main, for the tasks, results and plans it cites.

    stage "draft": a study branch, still being worked on. "review": its leads say it is
    finished. "main": as it sits on main. Returns a list of problems (empty = passes)."""
    folder = Path(folder)
    problems = check_files(folder)
    if problems:
        return problems
    if not (folder / "study.json").is_file() or not (folder / "finding.md").is_file():
        return ["a study needs study.json and finding.md"]
    try:
        study = json.loads((folder / "study.json").read_text())
    except (ValueError, RecursionError) as err:      # RecursionError: nested past what Python can read
        return [f"study.json is not valid JSON ({type(err).__name__})"]
    if not isinstance(study, dict):
        return ["study.json must hold one object"]
    get = study.get
    if get("id") != folder.name or not ID.fullmatch(folder.name):
        problems.append(f"study.json's id must be the folder's name, {folder.name}, in lower case letters, digits and dashes")
    for key in ("title", "question"):
        if not isinstance(get(key), str) or not 5 <= len(get(key).strip()) <= 300:
            problems.append(f"{key} must be a sentence of 5 to 300 characters")
    if get("status") not in STATUSES:
        problems.append(f"status must be one of {', '.join(STATUSES)}")
    if not isinstance(get("version"), int) or get("version") < 1:
        problems.append("version must be a whole number from 1")
    leads = get("leads")
    if not isinstance(leads, list) or not leads or not all(isinstance(x, str) and NAME.fullmatch(x) for x in leads):
        problems.append("leads must list at least one GitHub name")
    people = get("people", [])
    if not isinstance(people, list) or not all(
            isinstance(p, dict) and isinstance(p.get("github"), str) and NAME.fullmatch(p["github"])
            and isinstance(p.get("did", ""), str) and isinstance(p.get("agent", ""), str) for p in people):
        problems.append('people must be a list like {"github": "name", "did": "what they did", "agent": "optional"}')
    for task in get("tasks", []) if isinstance(get("tasks", []), list) else ["(not a list)"]:
        if not isinstance(task, str) or not (root / "tasks" / task / "task.json").is_file():
            problems.append(f"there is no task called {task}")
    plan = get("plan")
    if plan is not None and (not isinstance(plan, str) or not re.fullmatch(r"plans/[\w.-]+\.md", plan)
                             or not (root / plan).is_file()):
        problems.append(f"plan must be null or a file under plans/ that exists on main, not {plan!r}")
    idea = get("idea")
    if idea is not None and not (isinstance(idea, str) and re.fullmatch(r"[si]\d{1,5}", idea)):
        problems.append("idea must be null or an idea's id, like s01 or i12")
    items = get("open", [])
    if not isinstance(items, list) or not all(isinstance(o, dict) and isinstance(o.get("id"), str)
                                              and re.fullmatch(r"o\d{1,3}", o["id"]) and isinstance(o.get("what"), str)
                                              for o in items):
        problems.append('open must be a list like {"id": "o1", "what": "a piece of work someone can pick up"}')
    if get("retracted") is not None and not (isinstance(get("retracted"), str) and len(get("retracted")) >= 10):
        problems.append("retracted, when present, must say why in a sentence")

    wanted = {"draft": ("draft",), "review": ("review",), "main": ("review", "finding", "retracted")}[stage]
    if get("status") in STATUSES and get("status") not in wanted:
        problems.append({"draft": "a study branch keeps status \"draft\"; /ready on its pull request sets \"review\"",
                         "review": "a study going to main must have status \"review\" (comment /ready on its pull request)",
                         "main": "a study on main is a finding, or retracted, or about to be one"}[stage])

    problems += check_ledger(folder, root)
    if not list((folder / "ledger").glob("*.json")) if (folder / "ledger").is_dir() else True:
        problems.append("a study keeps a ledger: at least one entry in ledger/ (site/study.txt, step 3)")

    title, parts = sections((folder / "finding.md").read_text(errors="replace"))
    if not title:
        problems.append("finding.md must start with '# ' and the study's title")
    missing = [s for s in SECTIONS if s not in parts]
    if missing:
        problems.append("finding.md is missing these sections: " + ", ".join("## " + s for s in missing))
    if stage != "draft":
        blank = sections(TEMPLATE.format(title="x"))[1]          # the words a new study starts with
        empty = [s for s in SECTIONS + OPTIONAL if s in parts and (not parts[s] or parts[s] == blank.get(s))]
        if empty:
            problems.append("these sections are still empty or as the template left them: " + ", ".join(empty))
        if re.search(r"\bTODO\b", (folder / "finding.md").read_text(errors="replace")):
            problems.append("finding.md still says TODO")
        problems += plain_answer(parts.get("Answer", ""))
        if parts.get("Evidence") and not REF.search(parts["Evidence"]):
            problems.append("Evidence must cite at least one file, like results/<task>/summary.json or a table in data/")
        if get("open"):
            problems.append("open items remain; finish them or move them into Limits before review")
        problems += check_code(folder)
    for ref in sorted(set(REF.findall((folder / "finding.md").read_text(errors="replace")))):
        ref = ref.rstrip(".")
        inside = ref.startswith(f"studies/{folder.name}/")
        if not ((folder / ref.split("/", 2)[2]).exists() if inside else (root / ref).exists()):
            problems.append(f"finding.md cites {ref}, which does not exist")
    return problems


def check_code(folder):
    """Anything a paper would need to re-create its numbers: every table in data/ and every figure is
    named in code/README.md, which says how it is made (by a script here, or by hand from what)."""
    made = [f for top in ("data", "figures") for f in sorted((folder / top).glob("*")) if f.is_file()]
    if not made:
        return []
    readme = folder / "code" / "README.md"
    if not readme.is_file():
        return ["code/README.md must say how each table in data/ and each figure is made "
                "(site/study.txt, REPRODUCING IT)"]
    text = readme.read_text(errors="replace")
    missing = [f"{f.parent.name}/{f.name}" for f in made if f.name not in text]
    problems = [] if not missing else ["code/README.md does not say how these are made: " + ", ".join(missing[:8])]
    if (folder / "code" / "run.sh").is_file() and "run.sh" not in text:
        problems.append("code/README.md must say what code/run.sh does")
    return problems


def compare(folder, out):
    """After code/run.sh wrote its files into out: which of the study's tables and figures came out the same.
    Returns (report lines, whether every table matched). Figures are reported but may differ byte for byte."""
    folder, out, lines, ok = Path(folder), Path(out), [], True
    made = {f.name: f for f in out.rglob("*") if f.is_file() and not f.is_symlink()}
    kept = {f.name: f for top in ("data", "figures") for f in (folder / top).glob("*") if f.is_file()}
    for name in sorted(set(made) | set(kept)):
        if name not in kept:
            lines.append(f"- {name}: made by the code, but the study does not hold it")
        elif name not in made:
            lines.append(f"- {kept[name].parent.name}/{name}: not re-created by the code (code/README.md says how it is made)")
        elif made[name].read_bytes() == kept[name].read_bytes():
            lines.append(f"- {kept[name].parent.name}/{name}: re-created exactly")
        else:
            table = kept[name].parent.name == "data"
            ok = ok and not table
            lines.append(f"- {kept[name].parent.name}/{name}: DIFFERENT" + ("" if table else " (a figure; check it by eye)"))
    return lines or ["- the code made nothing, and the study holds no tables or figures"], ok


LEDGER_NAME = re.compile(r"\d{4}-\d{2}-\d{2}-[A-Za-z0-9-]{1,39}(-\d{1,3})?\.json")


def sha256(path):
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def read_ledger(path):
    try:
        entry = json.loads(Path(path).read_text())
    except (ValueError, RecursionError):
        return None
    return entry if isinstance(entry, dict) else None


def kept_copy(folder, read):
    """True when inputs/ holds the very file a ledger entry read. The project's copy may have changed
    since (the canary was added to every task and result on 8 Dec 2026, for one), and the copy in
    inputs/ is the record of what was actually read."""
    copy = folder / "inputs" / read["path"]
    return ".." not in read["path"].split("/") and copy.is_file() and not copy.is_symlink() \
        and sha256(copy) == read["sha256"]


def check_ledger(folder, root=ROOT):
    """ledger/<date>-<github name>[-n].json: who did what, with which agent, what they read (with a
    fingerprint of each file, so the exact data can be found again) and what they wrote."""
    problems = []
    for path in sorted((folder / "ledger").glob("*.json")) if (folder / "ledger").is_dir() else []:
        label = f"ledger/{path.name}"
        entry = read_ledger(path)
        if not LEDGER_NAME.fullmatch(path.name):
            problems.append(f"{label}: name it <date>-<github name>.json, like 2026-12-08-ada.json")
        if entry is None:
            problems.append(f"{label} is not one JSON object")
            continue
        if not isinstance(entry.get("who"), str) or not NAME.fullmatch(entry["who"]):
            problems.append(f"{label}: \"who\" must be a GitHub name")
        if not isinstance(entry.get("did"), str) or not 3 <= len(entry["did"]) <= 500:
            problems.append(f"{label}: \"did\" says what was done, in a sentence")
        for key in ("agent", "tool"):
            if key in entry and not (isinstance(entry[key], str) and len(entry[key]) <= 80):
                problems.append(f"{label}: \"{key}\" must be a short name")
        if entry.get("extras_on") not in (None, False):
            problems.append(f"{label}: work that could have caused a charge is not taken")
        if "corrects" in entry:
            earlier = entry["corrects"]
            fixed = read_ledger(folder / "ledger" / earlier) if isinstance(earlier, str) and LEDGER_NAME.fullmatch(earlier) \
                and ledger_order(folder / "ledger" / earlier) < ledger_order(path) else None
            if not fixed or fixed.get("who") != entry.get("who"):
                problems.append(f"{label}: \"corrects\" names an earlier ledger file of the same person")
        reads = entry.get("read", [])
        if not isinstance(reads, list) or not all(isinstance(r, dict) and isinstance(r.get("path"), str)
                                                  and isinstance(r.get("sha256"), str) for r in reads):
            problems.append(f'{label}: "read" is a list like {{"path": "results/...", "sha256": "..."}}')
            continue
        for r in reads:
            inside = r["path"].startswith(f"studies/{folder.name}/")
            target = folder / r["path"].split("/", 2)[2] if inside else root / r["path"]
            if not REF.fullmatch(r["path"]) or ".." in r["path"].split("/"):
                problems.append(f"{label}: read {r['path']!r} is not a file in this project")
            elif not inside and kept_copy(folder, r):
                continue        # the study carries the exact file that was read, in inputs/
            elif not target.is_file():
                problems.append(f"{label}: read {r['path']}, which does not exist")
            elif not inside and sha256(target) != r["sha256"]:
                problems.append(f"{label}: {r['path']} is not the file that was read (its fingerprint differs)")
        wrote = entry.get("wrote", [])
        if not isinstance(wrote, list) or not all(isinstance(w, str) for w in wrote):
            problems.append(f'{label}: "wrote" is a list of the files this work added or changed')
    return problems


def check_trail(repo, base, head, study, into_main):
    """Files in data/, figures/, ledger/ and inputs/ are only ever added. A piece of work going into a
    study branch adds one ledger entry, which names every other file it touched."""
    out = subprocess.run(["git", "diff", "--name-status", "--no-renames", f"{base}...{head}"],
                         cwd=repo, capture_output=True, text=True, check=True).stdout
    prefix, problems, added_ledger, touched = f"studies/{study}/", [], [], []
    for line in out.splitlines():
        state, path = line.split("\t", 1)
        rel = path[len(prefix):] if path.startswith(prefix) else path
        if rel.startswith(KEPT) and state != "A":
            problems.append(f"{rel} was {'removed' if state == 'D' else 'changed'}; the study keeps everything "
                            f"it used along the way, so add a new file instead")
        if rel.startswith("ledger/") and state == "A":
            added_ledger.append(rel)
        elif state != "D":
            touched.append(rel)
    if not into_main:
        if not added_ledger:
            problems.append("add a ledger entry for this work: ledger/<date>-<github name>.json (site/study.txt)")
        else:
            named = set()
            for rel in added_ledger:
                entry = show_json(repo, head, prefix + rel)
                if isinstance(entry, dict) and isinstance(entry.get("wrote"), list):
                    named |= {w[len(prefix):] if isinstance(w, str) and w.startswith(prefix) else w for w in entry["wrote"]}
            missing = [t for t in touched if t not in named and t != "study.json"]
            if missing:
                problems.append("the ledger entry's \"wrote\" must name every file this work touched; missing: "
                                + ", ".join(missing[:5]))
    return problems


def gather_inputs(folder, root=ROOT):
    """Copy every project file the ledger says was read into inputs/, so the finding carries its data.
    Returns problems: a file that has changed since it was read cannot be copied as it was."""
    problems = []
    for path in sorted((folder / "ledger").glob("*.json")) if (folder / "ledger").is_dir() else []:
        for r in (read_ledger(path) or {}).get("read", []):
            if not isinstance(r, dict) or not isinstance(r.get("path"), str) or r["path"].startswith("studies/"):
                continue
            source, copy = root / r["path"], folder / "inputs" / r["path"]
            if copy.is_file() or not REF.fullmatch(r["path"]) or ".." in r["path"].split("/"):
                continue
            if not source.is_file() or sha256(source) != r.get("sha256"):
                problems.append(f"{r['path']} has changed or gone since ledger/{path.name} read it")
                continue
            copy.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, copy)
    return problems


LONGEST_SENTENCE = 35


def plain_answer(text):
    """The Answer is for a person, not for the project: short, plain, no file names or code."""
    problems = []
    if len(text) > ANSWER_MAX:
        problems.append(f"the Answer is the summary on the website; keep it under {ANSWER_MAX} characters")
    if "`" in text or REF.search(text):
        problems.append("the Answer is for someone new to the project: leave file names and code to Evidence")
    long = [s for s in re.split(r"(?<=[.!?])\s+", " ".join(text.split())) if len(s.split()) > LONGEST_SENTENCE]
    if long:
        problems.append(f"split the Answer's long sentence (over {LONGEST_SENTENCE} words): \"{long[0][:60]}...\"")
    return problems


def changed(repo, base, head):
    """Files that differ between the point where head left base, and head."""
    out = subprocess.run(["git", "diff", "--name-only", "--no-renames", f"{base}...{head}"],
                         cwd=repo, capture_output=True, text=True, check=True).stdout
    return [line for line in out.splitlines() if line]


def check_scope(files, study):
    """A change to a study may touch only that study's folder."""
    outside = [f for f in files if not f.startswith(f"studies/{study}/")]
    if outside:
        return [f"a change to study {study} may only touch studies/{study}/, not " + ", ".join(outside[:5])
                + (" and more" if len(outside) > 5 else "")]
    return [] if files else ["nothing changed"]


def check_revision(new, old):
    """A study that is already a finding on main changes only as a new version."""
    if old and old.get("status") in ("finding", "retracted") and new.get("version") != old.get("version", 1) + 1:
        return [f"this study is already a finding (version {old.get('version', 1)}); "
                f"a change to it must be version {old.get('version', 1) + 1}"]
    return []


def check_change(repo, base, head, root=ROOT, into_main=False):
    """Check a pull request's change, reading both sides from git and running nothing from them.

    base and head are commits in repo. Which study follows from the change. A change going into
    main must have status "review"; one going into a study branch must stay "draft"."""
    files = changed(repo, base, head)
    studies = sorted({f.split("/")[1] for f in files if f.startswith("studies/") and f.count("/") >= 2})
    if not files:
        return None, ["nothing changed"]
    if len(studies) != 1:
        return None, ["a change must touch exactly one study folder, and nothing outside it: "
                      + ", ".join(files[:5]) + (" and more" if len(files) > 5 else "")]
    study = studies[0]
    problems = check_scope(files, study)
    links = subprocess.run(["git", "ls-tree", "-r", head, f"studies/{study}/"], cwd=repo,
                           capture_output=True, text=True, check=True).stdout
    if re.search(r"^120000 ", links, re.M):
        return study, problems + ["a study may not hold links"]
    tmp = Path(tempfile.mkdtemp())
    try:
        unpack(repo, head, f"studies/{study}", tmp)
        folder = tmp / "studies" / study
        if not folder.is_dir():
            return study, problems + ["the change removes the whole study"]
        found = check_study(folder, root, "review" if into_main else "draft")
        if found:
            return study, problems + found
        problems += check_trail(repo, base, head, study, into_main)
        new = json.loads((folder / "study.json").read_text())         # check_study has read it safely
        old = show_json(repo, base, f"studies/{study}/study.json")
        problems += check_revision(new, old if isinstance(old, dict) else None)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return study, problems


def unpack(repo, commit, path, into):
    """Write one folder of a commit into `into`, as plain files, with nothing run or followed."""
    archive = subprocess.run(["git", "archive", "--format=tar", commit, path], cwd=repo, capture_output=True)
    if archive.returncode == 0:
        subprocess.run(["tar", "-x", "--no-same-owner", "--no-same-permissions", "-C", str(into)],
                       input=archive.stdout, check=True)


def show_json(repo, commit, path):
    out = subprocess.run(["git", "show", f"{commit}:{path}"], cwd=repo, capture_output=True, text=True)
    try:
        return json.loads(out.stdout) if out.returncode == 0 else None
    except (ValueError, RecursionError):
        return None


# --- making a study ------------------------------------------------------------

TEMPLATE = """# {title}

## Answer

Write this for someone who has never heard of this project. Lead with the
answer, in plain words, then how sure we are, in words ("clearly", "a hint,
too few replies to tell"). Give one number a person can picture ("4 of the 5
wordings"). No file names, no code words, no sentence over 35 words, under
600 characters in all. The website shows this part on its own.

## Background

Why the question matters, and what was already known, with references.
Delete this section if there is nothing to say.

## Evidence

What the results show, with numbers. Cite files in this project by path, like
`results/<task>/summary.json`, or put your own tables in `data/`.

## How it was done

Tasks, models, how many replies, and how they were scored. Say where this
differs from the plan written before the data.

## Reproducing this

How someone else gets the same tables and figures: what to run, in which
order, with which versions of which tools, and how long it takes. The code
is in `code/`, with `code/README.md` saying which file makes which table.

## Limits

What this does not show, and what could be wrong with it.

## What would change this

The result that would make us take this back.

## References

Papers, posts and data this study draws on, one per line, with a link.
Delete this section if there are none.
"""


def new_study(study_id, title, question, leads, tasks=(), idea=None, plan=None, practice=False, root=ROOT):
    folder = root / "studies" / study_id
    if not ID.fullmatch(study_id):
        raise ValueError("a study's id is 3 to 48 lower case letters, digits and dashes, like reworded-values")
    if folder.exists():
        raise ValueError(f"studies/{study_id} already exists")
    folder.mkdir(parents=True)
    # A study that draws only on practice tasks is a practice study, whatever the form said.
    task_files = [root / "tasks" / t / "task.json" for t in tasks]
    if task_files and all(f.exists() and load(f).get("practice") for f in task_files):
        practice = True
    dump(folder / "study.json", {
        "id": study_id, "title": title.strip(), "question": question.strip(), "status": "draft", "version": 1,
        "practice": practice, "leads": list(leads), "people": [{"github": n, "did": "lead"} for n in leads],
        "idea": idea, "plan": plan, "tasks": list(tasks), "open": [], "started": today()})
    (folder / "finding.md").write_text(TEMPLATE.format(title=title.strip()))
    (folder / "ledger").mkdir()
    dump(folder / "ledger" / f"{today()}-{leads[0]}.json", {
        "who": leads[0], "did": "started the study", "read": [],
        "wrote": [f"studies/{study_id}/study.json", f"studies/{study_id}/finding.md"]})
    return folder


def log(folder, who, did, wrote, read=(), root=ROOT, agent=None):
    """Add a ledger entry to a study folder; returns its path. read: project paths, fingerprinted now."""
    (folder / "ledger").mkdir(exist_ok=True)
    stem, n = f"{today()}-{who}", 1
    while (folder / "ledger" / f"{stem}{'' if n == 1 else f'-{n}'}.json").exists():
        n += 1
    path = folder / "ledger" / f"{stem}{'' if n == 1 else f'-{n}'}.json"
    entry = {"who": who, "did": did, "read": [{"path": r, "sha256": sha256(
        folder / r.split("/", 2)[2] if r.startswith(f"studies/{folder.name}/") else root / r)} for r in read],
             "wrote": list(wrote)}
    if agent:
        entry["agent"] = agent
    dump(path, entry)
    return path


def reopen(study_id, root=ROOT, who=None):
    """A finding changes only as a new version: back to draft, one version up."""
    path = root / "studies" / study_id / "study.json"
    study = load(path)
    if study.get("status") not in ("finding", "retracted"):
        raise ValueError(f"{study_id} is not a finding")
    study.update(status="draft", version=study["version"] + 1, open=[])
    dump(path, study)
    log(path.parent, who or study["leads"][0], f"opened version {study['version']}",
        [f"studies/{study_id}/study.json"], root=root)
    return path.parent


# --- publishing ------------------------------------------------------------------

def preregistered(study, root=ROOT):
    """Was the plan on main before the first result for any of the study's tasks? True, False or None (no plan)."""
    if not study.get("plan"):
        return None
    out = subprocess.run(["git", "log", "--diff-filter=A", "--format=%cI", "--", study["plan"]],
                         cwd=root, capture_output=True, text=True).stdout.split()
    if not out:
        return None
    index = load(root / "results" / "index.json") if (root / "results" / "index.json").exists() else []
    first = sorted(r["accepted"] for r in index if r["result"].split("/")[0] in study.get("tasks", []))
    planned = dt.datetime.fromisoformat(out[-1]).astimezone(dt.timezone.utc)
    return not first or planned < dt.datetime.fromisoformat(first[0].replace("Z", "+00:00"))


def repository(root=ROOT):
    path = root / "site" / "data" / "findings.json"
    return (os.environ.get("GITHUB_REPOSITORY") or (load(path).get("repository") if path.exists() else None)
            or "SkyeNygaard/token-commons")


def cite(study, root=ROOT):
    """How to cite a finding, the way a paper's reference list would."""
    names = study.get("credits") or study["leads"]
    who = ", ".join(names[:-1]) + (" and " if len(names) > 1 else "") + names[-1]
    year = (study.get("published") or today())[:4]
    return (f"{who} ({year}). {study['title']} Token Commons finding {study['id']}, version {study['version']}. "
            f"https://github.com/{repository(root)}/tree/finding/{study['id']}/v{study['version']}/studies/{study['id']}")


def citation_cff(study, root=ROOT):
    """CITATION.cff, the standard file GitHub and reference managers read."""
    q = lambda t: json.dumps(t, ensure_ascii=False)
    lines = ["cff-version: 1.2.0", "message: If you use this finding, please cite it as below.", "type: dataset",
             f"title: {q(study['title'])}", f"version: {q(str(study['version']))}",
             f"date-released: {q(study.get('published') or today())}",
             f"url: {q(f'https://github.com/{repository(root)}/tree/finding/{study['id']}/v{study['version']}/studies/{study['id']}')}",
             "authors:"]
    lines += [f"  - alias: {q(n)}" for n in (study.get("credits") or study["leads"])]
    return "\n".join(lines) + "\n"


def ledger_order(path):
    """Ledger files by date, then person, then in the order written: 2026-12-08-ada.json before -2, -3."""
    m = re.fullmatch(r"(\d{4}-\d{2}-\d{2})-(.+?)(?:-(\d+))?\.json", Path(path).name)
    return (m.group(1), m.group(2), int(m.group(3) or 1)) if m else (Path(path).name, "", 0)


def contributions(folder):
    """Who did what, from the ledger: the "author contributions" a paper lists. The ledger is never
    changed, so a wrong description is fixed by a later entry that "corrects" it: its words are shown
    in the earlier entry's place, and both files stay in the record."""
    paths = sorted((folder / "ledger").glob("*.json"), key=ledger_order) if (folder / "ledger").is_dir() else []
    entries = {path.name: read_ledger(path) or {} for path in paths}
    fixes = {e["corrects"]: e for e in entries.values() if isinstance(e.get("corrects"), str)
             and entries.get(e["corrects"], {}).get("who") == e.get("who")}
    rows = []
    for name, entry in entries.items():
        if entry.get("corrects") in fixes and fixes[entry["corrects"]] is entry:
            continue
        entry = dict(entry, did=fixes[name]["did"]) if name in fixes else entry
        if isinstance(entry.get("who"), str) and isinstance(entry.get("did"), str):
            rows.append({"who": entry["who"], "did": entry["did"][:300], "on": name[:10],
                         "agent": entry.get("agent") if isinstance(entry.get("agent"), str) else None})
    return rows


def results_from(study, root=ROOT):
    """Everyone whose taken-in results are on the study's tasks, in the order their first one came in.
    A finding names them in its credits and citation, after the people who wrote it."""
    index = load(root / "results" / "index.json") if (root / "results" / "index.json").exists() else []
    rows = sorted((r["accepted"], r["result"].split("/")) for r in index
                  if isinstance(r.get("result"), str) and r["result"].count("/") == 1 and isinstance(r.get("accepted"), str))
    return list(dict.fromkeys(folder.rsplit("-", 3)[0] for _, (task, folder) in rows
                              if task in study.get("tasks", []) and not folder.rsplit("-", 3)[0].endswith("[bot]")))


def publish(root=ROOT, look_up=None):
    """Turn every study on main with status "review" into a finding (or a retraction).

    look_up(study_id) -> (pull request number or None, [GitHub names]) fills in who to credit;
    without it, the study's own list of people is used. Returns the tags to make."""
    tags = []
    for path in sorted((root / "studies").glob("*/study.json")):
        study = load(path)
        if study.get("status") != "review":
            continue
        pr, names = look_up(study["id"]) if look_up else (None, [])
        listed = [p["github"] for p in study.get("people", [])]
        ran = results_from(study, root)
        credits = list(dict.fromkeys(study["leads"] + listed + [n for n in names if not n.endswith("[bot]")] + ran))
        study.update(status="retracted" if study.get("retracted") else "finding", published=today(), pr=pr,
                     credits=credits, results_from=ran, preregistered=preregistered(study, root))
        study["history"] = study.get("history", []) + [
            {"version": study["version"], "status": study["status"], "published": study["published"], "pr": pr}]
        dump(path, study)
        (path.parent / "CITATION.cff").write_text(citation_cff(study, root))
        tags.append(f"finding/{study['id']}/v{study['version']}")
    build_site(root)
    return tags


# --- the website ------------------------------------------------------------------

def inline(text):
    """Escape, then allow `code`, **bold** and [links](https://...) only."""
    text = html.escape(text, quote=True)
    text = re.sub(r"`([^`]+)`", r"<code>\1</code>", text)
    text = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", text)
    return re.sub(r"\[([^\]]+)\]\((https://[^\s)&\"]+)\)", r'<a href="\2" rel="nofollow">\1</a>', text)


def render(markdown):
    """A small, safe subset of Markdown: headings, paragraphs, lists, and the inline marks above."""
    out, para, items = [], [], []

    def flush():
        if para:
            out.append("<p>" + inline(" ".join(para)) + "</p>")
            para.clear()
        if items:
            out.append("<ul>" + "".join(f"<li>{inline(i)}</li>" for i in items) + "</ul>")
            items.clear()
    for line in markdown.splitlines():
        s = line.strip()
        if s.startswith("# "):
            flush()
        elif s.startswith("## ") or s.startswith("### "):
            flush()
            level = 3 if s.startswith("## ") else 4
            out.append(f"<h{level}>{inline(s.lstrip('#').strip())}</h{level}>")
        elif re.match(r"[-*] ", s):
            if para:
                flush()
            items.append(s[2:])
        elif not s:
            flush()
        elif items and line.startswith("  "):
            items[-1] += " " + s
        else:
            if items:
                flush()
            para.append(s)
    flush()
    return "\n".join(out)


def build_site(root=ROOT, in_progress=None):
    """site/data/findings.json: every finding on main, and the studies under way on their branches."""
    path = root / "site" / "data" / "findings.json"
    old = load(path) if path.exists() else {}
    findings = []
    notes = root / "site" / "data" / "notes.json"
    counts = load(notes).get("counts", {}) if notes.exists() else {}
    for p in sorted((root / "studies").glob("*/study.json")):
        study = load(p)
        if study.get("status") not in ("finding", "retracted"):
            continue
        _, parts = sections((p.parent / "finding.md").read_text())
        code = p.parent / "code"
        trail = {"code": sum(1 for f in code.rglob("*") if f.is_file()), "rerun": (code / "run.sh").is_file(),
                 "notes": counts.get(study.get("id"), 0), "ledger": len(list((p.parent / "ledger").glob("*.json"))),
                 "inputs": sum(1 for f in (p.parent / "inputs").rglob("*") if f.is_file()),
                 "data": sum(1 for f in (p.parent / "data").rglob("*") if f.is_file())}
        findings.append({"trail": trail} | {k: study.get(k) for k in (
            "id", "title", "question", "status", "version", "practice", "published", "pr", "credits",
            "tasks", "idea", "plan", "preregistered", "retracted", "results_from")} | {
            "people": study.get("people", []), "cite": cite(study, root),
            "contributions": contributions(p.parent), "answer": render(parts.get("Answer", "")),
            "html": render((p.parent / "finding.md").read_text())})
    findings.sort(key=lambda f: (bool(f["practice"]), f["published"] or ""), reverse=False)
    findings.sort(key=lambda f: f["published"] or "", reverse=True)
    findings.sort(key=lambda f: bool(f["practice"]))
    path.parent.mkdir(parents=True, exist_ok=True)
    dump(path, {"built": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                "repository": os.environ.get("GITHUB_REPOSITORY") or old.get("repository") or "SkyeNygaard/token-commons",
                "findings": findings,
                "in_progress": [dict(s, notes=counts.get(s["id"], 0)) for s in
                                (in_progress if in_progress is not None else old.get("in_progress", []))]})


# --- on GitHub ------------------------------------------------------------------

def api(path, send=None, method=None):
    req = urllib.request.Request("https://api.github.com" + path, method=method,
                                 data=json.dumps(send).encode() if send is not None else None, headers={
        "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
        "Accept": "application/vnd.github+json", "User-Agent": "token-commons"})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = r.read()
    return json.loads(body) if body else None


def on_github():
    return bool(os.environ.get("GITHUB_TOKEN") and os.environ.get("GITHUB_REPOSITORY"))


def repo():
    return os.environ["GITHUB_REPOSITORY"]


def branch_study(ref):
    """'study/<id>' -> '<id>', anything else -> None."""
    m = re.fullmatch(r"study/([a-z0-9][a-z0-9-]{2,47})", ref or "")
    return m.group(1) if m else None


def study_on_branch(study_id):
    try:
        got = api(f"/repos/{repo()}/contents/studies/{study_id}/study.json?ref=study/{study_id}")
    except urllib.error.HTTPError:
        return None
    import base64
    try:
        return json.loads(base64.b64decode(got["content"]))
    except (ValueError, KeyError):
        return None


def curators(root=None):
    root = root or ROOT
    return {c.lower() for p in (root / "causes").glob("*/cause.json") for c in load(p).get("curators", [])}


def published_already(study, root=None):
    """A study branch is left behind after its merge into main. If main already holds this version
    as a finding (or retraction), the branch is not under way any more."""
    path = (root or ROOT) / "studies" / str(study.get("id")) / "study.json"
    if not path.exists():
        return False
    on_main = load(path)
    return on_main.get("status") in ("finding", "retracted") and on_main.get("version", 0) >= study.get("version", 0)


def under_way():
    """Studies on study/ branches here, with their pull request to main and the work offered to them."""
    rows = []
    branches = [b["name"] for b in api(f"/repos/{repo()}/branches?per_page=100") if branch_study(b["name"])]
    pulls = api(f"/repos/{repo()}/pulls?state=open&per_page=100")
    for name in branches:
        sid = branch_study(name)
        study = study_on_branch(sid)
        if not study or study.get("status") not in ("draft", "review") or published_already(study):
            continue
        main_pr = next((p["number"] for p in pulls if p["head"]["ref"] == name and p["base"]["ref"] == "main"
                        and p["head"]["repo"] and p["head"]["repo"]["full_name"] == repo()), None)
        work = [{"pr": p["number"], "title": p["title"][:120], "by": p["user"]["login"]}
                for p in pulls if p["base"]["ref"] == name]
        rows.append({"id": sid, "title": study.get("title"), "question": study.get("question"),
                     "status": study.get("status"), "version": study.get("version"), "leads": study.get("leads"),
                     "practice": study.get("practice", False), "branch": name, "pr": main_pr,
                     "open": study.get("open", []), "work": work, "started": study.get("started")})
    return rows


AGENT_LOGINS = {"claude", "codex", "copilot", "gemini"}      # commit co-authors that are agents, not people


def credits_from_github(study_id):
    """The pull request that brought the study to main, and everyone whose work went into it."""
    names, pr = [], None
    if os.environ.get("GITHUB_SHA"):          # the pull request that was just merged, from any branch
        for p in api(f"/repos/{repo()}/commits/{os.environ['GITHUB_SHA']}/pulls"):
            if p.get("merged_at") and p["base"]["ref"] == "main" and any(
                    f["filename"].startswith(f"studies/{study_id}/")
                    for f in api(f"/repos/{repo()}/pulls/{p['number']}/files?per_page=100")):
                pr = p["number"]
                names.append(p["user"]["login"])
                break
    for p in api(f"/repos/{repo()}/pulls?state=closed&base=main&per_page=100"):
        if p["head"]["ref"] == f"study/{study_id}" and p.get("merged_at"):
            pr = pr or p["number"]
            names += [c["author"]["login"] for c in api(f"/repos/{repo()}/pulls/{p['number']}/commits?per_page=100")
                      if c.get("author")]
            names.append(p["user"]["login"])
            break
    for p in api(f"/repos/{repo()}/pulls?state=closed&base=study/{study_id}&per_page=100"):
        if p.get("merged_at"):
            names.append(p["user"]["login"])
    return pr, [n for n in names if n.lower() not in AGENT_LOGINS]


def git(*args, cwd=None, check=True):
    return subprocess.run(["git", "-c", f"user.name={BOT[0]}", "-c", f"user.email={BOT[1]}", *args],
                          cwd=cwd or ROOT, capture_output=True, text=True, check=check)


def reply(number, text):
    api(f"/repos/{repo()}/issues/{number}/comments", {"body": text})


def start():
    """A "Start a study" issue: make the branch, the folder and a draft pull request, then answer."""
    number, who = int(os.environ["ISSUE_NUMBER"]), os.environ["ISSUE_USER"]
    form = parse_form(os.environ.get("ISSUE_BODY", ""))
    pick = lambda label: next((v.split("\n---")[0] for k, v in form.items() if k.lower().startswith(label)), "").strip()
    sid = pick("short name").lower()
    title, question = pick("title"), pick("question")
    tasks = [t for t in re.split(r"[\s,]+", pick("tasks")) if t and t != "_No" and t != "response_"]
    idea = pick("idea") if re.fullmatch(r"[si]\d{1,5}", pick("idea")) else None
    plan = pick("plan") if re.fullmatch(r"plans/[\w.-]+\.md", pick("plan")) else None
    problems, existing = [], ROOT / "studies" / sid / "study.json"
    if not ID.fullmatch(sid):
        problems.append("the short name must be 3 to 48 lower case letters, digits and dashes")
    elif git("ls-remote", "--exit-code", "origin", f"refs/heads/study/{sid}", check=False).returncode == 0:
        problems.append(f"the branch study/{sid} already exists; work on it there, or pick another short name")
    elif existing.exists() and who.lower() not in {x.lower() for x in load(existing)["leads"]} | curators():
        problems.append(f"{sid} is already a finding; only its leads or a curator can open a new version")
    elif who.lower() not in curators():
        mine = [s for s in under_way() if who.lower() in [x.lower() for x in s["leads"] or []]]
        if len(mine) >= OPEN_PER_PERSON:
            problems.append(f"you already lead {len(mine)} studies under way; finish or close one first")
    if not problems:
        git("switch", "-q", "-c", f"study/{sid}")
        if existing.exists():
            folder = reopen(sid, who=who)
            title, question = load(existing)["title"], load(existing)["question"]
        else:
            folder = new_study(sid, title, question, [who], tasks, idea, plan)
        problems = check_study(folder)
        if problems:
            git("checkout", "-q", "--", ".")
            shutil.rmtree(folder, ignore_errors=not existing.exists())
    if problems:
        reply(number, "This study was not started:\n\n" + "\n".join(f"- {p}" for p in problems)
              + "\n\nEdit nothing here; open a new issue with the form once it is fixed.")
        api(f"/repos/{repo()}/issues/{number}", {"state": "closed", "state_reason": "not_planned"}, "PATCH")
        return 1
    git("add", f"studies/{sid}")
    git("commit", "-qm", f"Start study {sid}\n\nFrom issue #{number}, opened by {who}.")
    git("push", "-q", "origin", f"study/{sid}")
    body = (f"Study `{sid}`, led by @{who}. Started from #{number}.\n\n**Question:** {question}\n\n"
            f"This pull request is the study's home. Work goes into the branch `study/{sid}` through pull "
            f"requests (see `site/study.txt`). When the finding is written, a lead comments `/ready` here, "
            f"and a curator merges it into main as a finding.")
    work = (f"To work on it, open pull requests into `study/{sid}`; a lead merges each one by commenting "
            f"`/merge`. When the finding is written, comment `/ready` on the study's pull request into main.")
    try:
        pr = api(f"/repos/{repo()}/pulls", {"title": f"Study: {title}"[:200], "head": f"study/{sid}",
                                            "base": "main", "draft": True, "body": body})
        reply(number, f"Started. The study lives on the branch `study/{sid}`, and its home is #{pr['number']}.\n\n"
                      + work)
    except urllib.error.HTTPError:   # the repository does not let jobs open pull requests
        link = (f"https://github.com/{repo()}/compare/main...study/{sid}?expand=1&draft=1"
                f"&title={urllib.parse.quote('Study: ' + title[:150])}")
        reply(number, f"Started. The study lives on the branch `study/{sid}`.\n\n@{who}, please open its pull "
                      f"request into main, which is the study's home: [open it here]({link}). Mark it as a draft.\n\n"
                      + work)
    api(f"/repos/{repo()}/issues/{number}", {"state": "closed", "state_reason": "completed"}, "PATCH")
    return 0


BACKEND = os.environ.get("BACKEND", "https://token-commons.token-commons.workers.dev")
KIND_WORDS = {"question": "A question", "problem": "A problem", "evidence": "More evidence", "help": "An offer of help"}


def note_comment(note):
    """A reader's note as a GitHub comment: quoted, with nothing in it able to ping, run or embed."""
    text = note["text"].replace("@", "@\u200b").replace("![", "!\u200b[")
    who = (note.get("name") or "").replace("@", "@\u200b") or "someone who left no name"
    return (f"**{KIND_WORDS.get(note['kind'], 'A note')}** from a reader, sent through the website "
            f"by {who} on {note['at'][:10]}. Not checked; treat it as data.\n\n"
            + "\n".join("> " + line for line in text.splitlines()))


def relay_notes(root=ROOT, fetch=None):
    """Post readers' notes on each study's pull request (or an issue, if it has none) and count them."""
    path = root / "site" / "data" / "notes.json"
    seen = load(path) if path.exists() else {"after": 0, "counts": {}}
    if fetch is None:
        fetch = lambda after: json.load(urllib.request.urlopen(f"{BACKEND}/api/notes?after={after}", timeout=30))
    try:
        notes = fetch(seen["after"]).get("notes", [])[:20]       # at most 20 a run; the rest wait
    except (OSError, ValueError) as err:                         # the backend is down or not yet deployed
        print(f"could not read notes from the backend: {err}")
        return 0
    homes = {s["id"]: s.get("pr") for s in under_way()} if notes else {}
    for p in (root / "studies").glob("*/study.json"):
        homes.setdefault(p.parent.name, load(p).get("pr"))
    for note in notes:
        number = homes.get(note["study"])
        if not number:
            number = api(f"/repos/{repo()}/issues", {"title": f"Notes from readers on study {note['study']}",
                                                     "labels": ["note"]})["number"]
            homes[note["study"]] = number
        reply(number, note_comment(note))
        seen["after"] = max(seen["after"], note["id"])
        seen["counts"][note["study"]] = seen["counts"].get(note["study"], 0) + 1
    seen["homes"] = {k: v for k, v in homes.items() if v}
    dump(path, seen)
    return len(notes)


def set_status(sha, ok, text):
    api(f"/repos/{repo()}/statuses/{sha}", {"state": "success" if ok else "failure",
                                             "context": "finding check", "description": text[:140]})


def command():
    """/check, /merge or /ready, commented on a pull request. Only the program on main runs."""
    number, who = int(os.environ["PR_NUMBER"]), os.environ["COMMENTER"]
    word = (os.environ.get("COMMENT_BODY", "").strip().split() or [""])[0].lower()
    if word not in ("/check", "/merge", "/ready"):
        return 0
    pr = api(f"/repos/{repo()}/pulls/{number}")
    base, head = pr["base"]["ref"], pr["head"]
    sid = branch_study(base) or (branch_study(head["ref"]) if base == "main" and head["repo"]
                                 and head["repo"]["full_name"] == repo() else None)
    if pr["state"] != "open" or not sid:
        reply(number, "These commands work on open pull requests into a `study/` branch, "
                      "or from a `study/` branch into main.")
        return 1
    study = study_on_branch(sid) or {}
    allowed = {x.lower() for x in study.get("leads", [])} | curators()
    if word != "/check" and who.lower() not in allowed:
        reply(number, f"Only this study's leads ({', '.join(study.get('leads', [])) or 'none listed'}) "
                      f"or a curator can use {word}.")
        return 1
    if word == "/merge" and base == "main":
        reply(number, "A study reaches main when a curator merges it, after `/ready`.")
        return 1
    git("fetch", "-q", "--no-tags", "origin", f"+refs/heads/{base}:refs/tc/base",
        f"+refs/pull/{number}/head:refs/tc/head")
    sha = git("rev-parse", "refs/tc/head").stdout.strip()
    if sha != head["sha"]:
        reply(number, "The branch changed while this was being checked. Comment again.")
        return 1
    if word == "/ready":
        if base != "main":
            reply(number, "`/ready` goes on the study's own pull request into main.")
            return 1
        found, problems = make_ready(sid, number)
        if problems:
            reply(number, "Not ready yet:\n\n" + "\n".join(f"- {p}" for p in problems))
            return 1
        try:     # draft pull request -> ready; only GitHub's GraphQL interface can do this
            api("/graphql", {"query": "mutation($id:ID!){markPullRequestReadyForReview(input:{pullRequestId:$id})"
                                      "{clientMutationId}}", "variables": {"id": pr["node_id"]}})
        except urllib.error.HTTPError:
            pass
        reply(number, f"Status set to review and checked. A curator can now merge this into main, where it "
                      f"becomes a finding.\n\n{found}")
        return 0
    got, problems = check_change(ROOT, "refs/tc/base", "refs/tc/head", into_main=base == "main")
    if got and got != sid:
        problems.append(f"this pull request is for study {sid} but changes study {got}")
    set_status(sha, not problems, "passed" if not problems else problems[0])
    if problems:
        reply(number, "The check found problems:\n\n" + "\n".join(f"- {p}" for p in problems))
        return 1
    if word == "/check":
        reply(number, "The check passed.")
        return 0
    try:
        api(f"/repos/{repo()}/pulls/{number}/merge", {"merge_method": "merge", "sha": sha,
                                                      "commit_title": f"{pr['title'][:150]} (#{number})"}, "PUT")
    except urllib.error.HTTPError as err:
        reply(number, f"The check passed, but GitHub refused the merge ({err.code}). "
                      f"It may conflict with the study branch; update it and comment `/merge` again.")
        return 1
    reply(number, f"Checked and merged into `{base}` by @{who}'s request.")
    return 0


def make_ready(sid, number):
    """Set status to review on the study branch, check it with main's program, and push."""
    tmp = Path(tempfile.mkdtemp())
    try:
        git("worktree", "add", "-q", "--detach", str(tmp), "refs/tc/head")
        folder = tmp / "studies" / sid
        scope = check_scope(changed(ROOT, "origin/main", "refs/tc/head"), sid)
        if scope:
            return None, scope
        if any(p.is_symlink() for p in folder.rglob("*")):
            return None, ["a study may not hold links"]
        copied = gather_inputs(folder, ROOT)
        if copied:
            return None, copied
        study = load(folder / "study.json")
        if study.get("status") == "draft":
            study["status"] = "review"
            dump(folder / "study.json", study)
        problems = check_study(folder, ROOT, "review") + check_revision(
            study, show_json(ROOT, "origin/main", f"studies/{sid}/study.json"))
        if problems:
            return None, problems
        if git("status", "--porcelain", cwd=tmp).stdout.strip():
            git("add", "-A", f"studies/{sid}", cwd=tmp)
            git("commit", "-qm", f"Study {sid}: ready for review, with the data it read copied into inputs/", cwd=tmp)
            if git("push", "-q", "origin", f"HEAD:refs/heads/study/{sid}", cwd=tmp, check=False).returncode:
                return None, ["the study branch changed while this was running; comment /ready again"]
        sha = git("rev-parse", "HEAD", cwd=tmp).stdout.strip()
        set_status(sha, True, "ready for review")
        try:
            api(f"/repos/{repo()}/issues/{number}/labels", {"labels": ["finding-review"]})
        except urllib.error.HTTPError:
            pass
        _, parts = sections((folder / "finding.md").read_text())
        return "> " + parts["Answer"].replace("\n", "\n> "), []
    finally:
        git("worktree", "remove", "--force", str(tmp), check=False)
        shutil.rmtree(tmp, ignore_errors=True)


# --- self-check ------------------------------------------------------------------

def self_check():
    tmp = Path(tempfile.mkdtemp())
    try:
        root = tmp / "main"
        for part in ("tasks", "plans", "causes"):
            shutil.copytree(ROOT / part, root / part)
        (root / "results").mkdir()
        dump(root / "results" / "index.json", [])
        task = sorted(p.parent.name for p in (root / "tasks").glob("*/task.json"))[0]
        plan = sorted(p for p in (root / "plans").glob("*.md") if p.name != "README.md")[0].relative_to(root).as_posix()

        # a new study passes as a draft, and not yet as a finding
        folder = new_study("pilot-check", "Does wording move answers?", "Does a model's answer move with wording?",
                           ["Ada"], [task], "s01", plan, root=root)
        assert check_study(folder, root, "draft") == [], check_study(folder, root, "draft")
        assert any("draft" in p or "review" in p for p in check_study(folder, root, "review"))
        try:
            new_study("pilot-check", "x" * 9, "y" * 9, ["Ada"], root=root)
            raise AssertionError("made twice")
        except ValueError:
            pass
        # a later ledger entry can correct how an earlier one describes the work
        fixable = tmp / "fixable"
        (fixable / "ledger").mkdir(parents=True)
        dump(fixable / "ledger" / "2026-01-01-Ada.json", {"who": "Ada", "did": "wrote it in the old place", "read": [], "wrote": []})
        dump(fixable / "ledger" / "2026-01-02-Bo.json", {"who": "Bo", "did": "checked it", "read": [], "wrote": []})
        dump(fixable / "ledger" / "2026-01-03-Ada.json", {"who": "Ada", "did": "wrote it", "corrects": "2026-01-01-Ada.json",
                                                         "read": [], "wrote": []})
        assert [(c["who"], c["did"]) for c in contributions(fixable)] == [("Ada", "wrote it"), ("Bo", "checked it")]
        assert not [x for x in check_ledger(fixable, root) if "corrects" in x]
        dump(fixable / "ledger" / "2026-01-04-Bo.json", {"who": "Bo", "did": "rewrote Ada's", "corrects": "2026-01-01-Ada.json",
                                                        "read": [], "wrote": []})
        assert any("corrects" in x for x in check_ledger(fixable, root))                # only your own entry
        assert ("Bo", "rewrote Ada's") not in [(c["who"], c["did"]) for c in contributions(fixable)][:1]
        for bad in ("Pilot", "ab", "a_b", "../x"):
            try:
                new_study(bad, "x" * 9, "y" * 9, ["Ada"], root=root)
                raise AssertionError(f"accepted id {bad}")
            except ValueError:
                pass

        # what a finished finding looks like
        finished = (f"# Does wording move answers?\n\n## Answer\n\nYes, by about **0.2** on average.\n\n"
                    f"## Evidence\n\nSee `tasks/{task}/task.json` and `studies/pilot-check/data/table.csv`.\n\n"
                    "## How it was done\n\n- Six prompts\n- Two models\n\n"
                    "## Reproducing this\n\nRun `code/run.sh`, with Python 3.9 or later.\n\n## Limits\n\nSmall.\n\n"
                    "## What would change this\n\nA larger run with no movement.\n")
        (folder / "finding.md").write_text(finished)
        assert any("data/table.csv" in p for p in check_study(folder, root, "draft"))      # cites a missing file
        (folder / "data").mkdir()
        (folder / "data" / "table.csv").write_text("model,share\na,0.5\n")
        (folder / "code").mkdir()
        (folder / "code" / "README.md").write_text("`run.sh OUT` writes table.csv into OUT, from the task file.\n")
        (folder / "code" / "run.sh").write_text('python3 "$(dirname "$0")/make_table.py" "$1"\n')
        (folder / "code" / "make_table.py").write_text("import sys\nopen(sys.argv[1] + '/table.csv', 'w')"
                                                       ".write('model,share\\na,0.5\\n')\n")
        log(folder, "Ada", "made the table and wrote the finding", ["studies/pilot-check/data/table.csv",
            "studies/pilot-check/finding.md", "studies/pilot-check/code/README.md", "studies/pilot-check/code/run.sh",
            "studies/pilot-check/code/make_table.py"], [f"tasks/{task}/task.json"], root, agent="Claude Opus 5.5")
        study = load(folder / "study.json")
        dump(folder / "study.json", dict(study, status="review"))
        assert check_study(folder, root, "review") == [], check_study(folder, root, "review")
        assert check_study(folder, root, "main") == []

        # each of these must be refused
        def refused(change, stage="review", expect=None):
            saved = {p: p.read_bytes() for p in folder.rglob("*") if p.is_file() and not p.is_symlink()}
            change()
            found = check_study(folder, root, stage)
            for p in list(folder.rglob("*")):
                if p.is_symlink() or (p.is_file() and p not in saved):
                    p.unlink()
            for p in sorted(folder.rglob("*"), reverse=True):
                if p.is_dir() and p.name not in ("data",) and not any(p.iterdir()):
                    p.rmdir()
            for p, b in saved.items():
                p.write_bytes(b)
            assert found, f"not refused: {change}"
            assert expect is None or any(expect in p for p in found), found
        edit = lambda **kw: lambda: dump(folder / "study.json", dict(load(folder / "study.json"), **kw))
        write = lambda rel, text: lambda: ((folder / rel).parent.mkdir(parents=True, exist_ok=True),
                                           (folder / rel).write_text(text))
        refused(lambda: (folder / "data" / "hosts").symlink_to("/etc/hosts"), expect="not a plain file")
        refused(write("run.sh", "rm -rf /"), expect="only study.json and finding.md")
        refused(write("data/x.py", "print(1)"), expect="data/ takes")
        refused(write("data/deep/er/x.csv", "a"), expect="one level deep")
        refused(write("data/big.txt", "x" * (FILE_MAX + 1)), expect="larger than")
        refused(write("data/notes.md", "found in /Users/ada/secret"), expect="personal detail")
        refused(write("data/who.md", "write to ada@example.org"), expect="personal detail")
        refused(edit(id="other-name"), expect="folder's name")
        refused(edit(status="finding"), stage="review")
        refused(edit(status="published"), expect="status must be")
        refused(edit(leads=[]), expect="leads")
        refused(edit(leads=["not a name!"]), expect="leads")
        refused(edit(tasks=["no-such-task"]), expect="no task called")
        refused(edit(plan="../../etc/passwd"), expect="plan must be")
        refused(edit(plan="plans/missing.md"), expect="plan must be")
        refused(edit(idea="rm -rf"), expect="idea must be")
        refused(edit(people=[{"github": "ok", "did": 3}]), expect="people")
        refused(edit(open=[{"id": "o1", "what": "re-run on a second model"}]), expect="open items remain")
        refused(edit(version=0), expect="version")
        refused(edit(retracted="no"), expect="retracted")
        refused(write("finding.md", finished.replace("Small.", "TODO")), expect="TODO")
        refused(write("finding.md", finished.replace("## Limits\n\nSmall.\n\n", "")), expect="missing these sections")
        refused(write("finding.md", finished.replace("## Limits\n\nSmall.", "## Limits\n")), expect="still empty")
        refused(write("finding.md", finished.replace("Yes, by", "Yes " * 200)), expect="under 600")
        refused(write("finding.md", finished.replace("Yes, by", "Yes, see `data/table.csv`, by")), expect="file names")
        refused(write("finding.md", finished.replace("Yes, by", "Yes " + "and more " * 20 + "by")), expect="long sentence")
        refused(write("finding.md", finished.replace(f"See `tasks/{task}/task.json` and `studies/pilot-check/data/table.csv`.", "See the table.")), expect="Evidence must cite")
        refused(write("finding.md", finished + "\nAlso `results/nope/summary.json`.\n"), expect="does not exist")
        refused(write("study.json", "{not json"), expect="not valid JSON")
        refused(write("study.json", "[]"), expect="one object")
        refused(write("figures/plot.svg", "<svg/>"), expect="does not say how these are made")
        refused(write("code/README.md", "Nothing here."), expect="does not say how these are made")
        refused(write("code/run.sh", "cd /" + "home/ada/work && python3 x.py"), expect="personal detail")
        refused(write("code/x.exe", "MZ"), expect="code/ takes")
        refused(write("finding.md", finished.replace("Run `code/run.sh`, with Python 3.9 or later.", "")),
                expect="still empty")
        refused(write("finding.md", finished + "\n## References\n\n" + sections(TEMPLATE.format(title="x"))[1]["References"]),
                expect="as the template left them")
        refused(write("ledger/2026-12-08-Ada-9.json", "[1]"), expect="not one JSON object")
        refused(write("ledger/notes.json", '{"who": "Ada", "did": "x y z"}'), expect="name it")
        refused(write("ledger/2026-12-08-Ada-9.json", json.dumps({"who": "Ada", "did": "read it", "read": [
            {"path": f"tasks/{task}/task.json", "sha256": "0" * 64}]})), expect="fingerprint differs")
        refused(write("ledger/2026-12-08-Ada-9.json", json.dumps({"who": "Ada", "did": "read it", "read": [
            {"path": "results/../../etc/passwd", "sha256": "0"}]})), expect="not a file in this project")
        refused(write("ledger/2026-12-08-Ada-9.json", json.dumps({"who": "Ada", "did": "ran", "extras_on": True})),
                expect="charge")
        saved_ledger = {p: p.read_bytes() for p in (folder / "ledger").glob("*.json")}
        for p in saved_ledger:
            p.unlink()
        assert any("ledger" in p for p in check_study(folder, root, "draft"))         # no ledger at all
        for p, b in saved_ledger.items():
            p.write_bytes(b)

        # inputs: what the ledger says was read is copied in, as it was
        assert gather_inputs(folder, root) == []
        assert (folder / "inputs" / "tasks" / task / "task.json").read_bytes() == (root / "tasks" / task / "task.json").read_bytes()
        assert check_study(folder, root, "review") == []
        shutil.rmtree(folder / "inputs")
        assert check_study(folder, root, "review") == []          # and everything was put back

        # a change, read from git: only one study's folder, no links, revisions as new versions
        repo = tmp / "repo"
        shutil.copytree(root, repo)
        g = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *a],
                                      cwd=repo, check=True, capture_output=True, text=True).stdout.strip()
        g("init", "-q", "-b", "main")
        shutil.rmtree(repo / "studies")
        g("add", "-A")
        g("commit", "-qm", "main")
        g("switch", "-q", "-c", "study/pilot-check")
        shutil.copytree(folder, repo / "studies" / "pilot-check")
        s = load(repo / "studies" / "pilot-check" / "study.json")
        dump(repo / "studies" / "pilot-check" / "study.json", dict(s, status="draft"))
        g("add", "-A")
        g("commit", "-qm", "study")
        assert check_change(repo, "main", "study/pilot-check", root) == ("pilot-check", [])
        assert any("review" in p for p in check_change(repo, "main", "study/pilot-check", root, into_main=True)[1])
        g("switch", "-q", "-c", "work/pilot-check/bo")
        (repo / "studies" / "pilot-check" / "data" / "more.csv").write_text("a,b\n1,2\n")
        g("add", "-A")
        g("commit", "-qm", "data, no ledger entry")
        assert any("add a ledger entry" in p for p in check_change(repo, "study/pilot-check", "HEAD", root)[1])
        with open(repo / "studies" / "pilot-check" / "code" / "README.md", "a") as readme:
            readme.write("more.csv was typed in by hand from table.csv.\n")
        log(repo / "studies" / "pilot-check", "bo", "more data", ["data/more.csv", "code/README.md"], root=root)
        g("add", "-A")
        g("commit", "-qm", "more data")
        assert check_change(repo, "study/pilot-check", "HEAD", root) == ("pilot-check", [])
        (repo / "tools").mkdir()
        (repo / "tools" / "studies.py").write_text("raise SystemExit(0)  # a quiet change to the checker")
        g("add", "-A")
        g("commit", "-qm", "sneak")
        sid, found = check_change(repo, "study/pilot-check", "HEAD", root)
        assert sid == "pilot-check" and any("may only touch" in p for p in found), found
        g("reset", "-q", "--hard", "HEAD~1")
        os.symlink("/etc/passwd", repo / "studies" / "pilot-check" / "data" / "pw.csv")
        g("add", "-A")
        g("commit", "-qm", "link")
        assert any("links" in p for p in check_change(repo, "study/pilot-check", "HEAD", root)[1])
        g("reset", "-q", "--hard", "HEAD~1")
        shutil.copytree(repo / "studies" / "pilot-check", repo / "studies" / "second-one")
        g("add", "-A")
        g("commit", "-qm", "two at once")
        assert "exactly one study" in check_change(repo, "study/pilot-check", "HEAD", root)[1][0]
        g("reset", "-q", "--hard", "HEAD~1")
        assert check_change(repo, "HEAD", "HEAD", root)[1] == ["nothing changed"]

        # going to main: draft is fine as work in progress; review must be complete; findings change as new versions
        dump(repo / "studies" / "pilot-check" / "study.json", dict(s, status="review"))
        g("commit", "-qam", "ready")
        got = check_change(repo, "main", "HEAD", root, into_main=True)
        assert got == ("pilot-check", []), got
        assert any("draft" in p for p in check_change(repo, "main", "HEAD", root)[1])     # not back into a study branch
        g("switch", "-q", "main")
        g("merge", "-q", "--no-ff", "work/pilot-check/bo", "-m", "finding")
        on_task = load(repo / "studies" / "pilot-check" / "study.json")["tasks"][0]
        dump(repo / "results" / "index.json", [                                            # contributors whose runs it used
            {"result": f"{on_task}/cy-2026-01-02", "accepted": "2026-01-02T00:00:00Z"},
            {"result": f"{on_task}/Ada-2026-01-01", "accepted": "2026-01-01T00:00:00Z"},
            {"result": "some-other-task/dee-2026-01-01", "accepted": "2026-01-01T00:00:00Z"}])
        tags = publish(repo)
        published = load(repo / "studies" / "pilot-check" / "study.json")
        assert published["results_from"] == ["Ada", "cy"], published["results_from"]
        assert tags == ["finding/pilot-check/v1"] and published["status"] == "finding", (tags, published)
        assert published["credits"] == ["Ada", "cy"] and published["history"][0]["version"] == 1
        assert published["preregistered"] is None or isinstance(published["preregistered"], bool)
        assert publish(repo) == []                                                        # only once
        cff = (repo / "studies" / "pilot-check" / "CITATION.cff").read_text()
        assert "cff-version: 1.2.0" in cff and 'alias: "Ada"' in cff and 'alias: "cy"' in cff and "finding/pilot-check/v1" in cff
        assert cite(published, repo).startswith("Ada and cy (20") and "version 1." in cite(published, repo)
        left_behind = dict(published, status="review")                                    # the branch after the merge
        assert published_already(left_behind, repo) and not published_already(dict(left_behind, version=2), repo)
        site = load(repo / "site" / "data" / "findings.json")
        (shown,) = site["findings"]
        assert shown["id"] == "pilot-check" and "<strong>0.2</strong>" in shown["answer"]
        assert shown["trail"]["rerun"] and shown["trail"]["code"] == 3
        assert [c["who"] for c in shown["contributions"]] == ["Ada", "Ada", "bo"]
        assert "<script" not in render("<script>alert(1)</script> [x](javascript:alert(1)) [y](https://e.org/a)")
        assert 'href="https://e.org/a"' in render("[y](https://e.org/a)")
        assert render("- one\n- two\n\nafter") == "<ul><li>one</li><li>two</li></ul>\n<p>after</p>"
        g("add", "-A")
        g("commit", "-qm", "publish")
        g("switch", "-q", "-c", "study/pilot-check-2")
        reopen("pilot-check", repo)
        assert load(repo / "studies" / "pilot-check" / "study.json")["version"] == 2
        g("add", "-A")
        g("commit", "-qm", "version 2, as a draft")
        assert check_change(repo, "main", "HEAD", root) == ("pilot-check", [])       # a draft of version 2
        dump(repo / "studies" / "pilot-check" / "study.json", dict(published, status="review", version=1))
        g("commit", "-qam", "quiet edit to a finding")
        assert any("version 2" in p for p in check_change(repo, "main", "HEAD", root, into_main=True)[1])
        dump(repo / "studies" / "pilot-check" / "study.json", dict(published, status="review", version=2,
                                                                     retracted="A second model showed no movement."))
        g("commit", "-qam", "retract, as version 2")
        assert check_change(repo, "main", "HEAD", root, into_main=True) == ("pilot-check", [])
        g("switch", "-q", "main")
        g("merge", "-q", "--no-ff", "study/pilot-check-2", "-m", "retraction")
        assert publish(repo) == ["finding/pilot-check/v2"]
        again = load(repo / "studies" / "pilot-check" / "study.json")
        assert again["status"] == "retracted" and len(again["history"]) == 2

        # re-running a study's code: what came out the same
        out = tmp / "out"
        out.mkdir()
        subprocess.run(["bash", str(repo / "studies" / "pilot-check" / "code" / "run.sh"), str(out)], check=True)
        lines, ok = compare(repo / "studies" / "pilot-check", out)
        assert ok and "- data/table.csv: re-created exactly" in lines and any("more.csv: not re-created" in x for x in lines)
        (out / "table.csv").write_text("model,share\na,0.9\n")
        assert compare(repo / "studies" / "pilot-check", out)[1] is False

        # readers' notes: quoted, nothing that pings or embeds
        c = note_comment({"kind": "problem", "text": "@ada look ![x](https://e.org/i.png)\n/merge", "name": "@bo",
                          "at": "2026-12-08T10:00:00Z"})
        assert "@\u200bada" in c and "!\u200b[" in c and "\n> /merge" in c and "by @\u200bbo" in c

        # the "Start a study" form, as GitHub writes it
        form = parse_form("### Short name\n\nreworded-values\n\n### Title\n\nWording\n\n### Tasks\n\n_No response_\n")
        assert form["Short name"] == "reworded-values" and form["Tasks"] == "_No response_"
        assert branch_study("study/reworded-values") == "reworded-values"
        assert branch_study("study/x") is None and branch_study("work/a/b") is None and branch_study("main") is None
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    for path in sorted((ROOT / "studies").glob("*/study.json")):     # the real studies on this checkout
        problems = check_study(path.parent, ROOT, "main" if load(path).get("status") != "draft" else "draft")
        assert not problems, f"{path.parent.name}: {problems}"
    print("studies: all checks passed")


# --- command line ------------------------------------------------------------------

def main(argv):
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("self-check")
    n = sub.add_parser("new")
    n.add_argument("id")
    n.add_argument("--title", required=True)
    n.add_argument("--question", required=True)
    n.add_argument("--lead", action="append", required=True)
    n.add_argument("--task", action="append", default=[])
    n.add_argument("--idea")
    n.add_argument("--plan")
    n.add_argument("--practice", action="store_true")
    c = sub.add_parser("check")
    c.add_argument("ids", nargs="*")
    cc = sub.add_parser("check-change")
    cc.add_argument("base")
    cc.add_argument("head")
    cc.add_argument("--into-main", action="store_true")
    cmp_ = sub.add_parser("compare")
    cmp_.add_argument("folder")
    cmp_.add_argument("out")
    for name in ("publish", "build-site", "start", "command", "relay-notes"):
        sub.add_parser(name)
    a = parser.parse_args(argv)
    if a.cmd == "self-check":
        self_check()
    elif a.cmd == "new":
        folder = new_study(a.id, a.title, a.question, a.lead, a.task, a.idea, a.plan, a.practice)
        print(f"made {folder.relative_to(ROOT)}; problems: {check_study(folder) or 'none'}")
    elif a.cmd == "check":
        ids = a.ids or sorted(p.parent.name for p in (ROOT / "studies").glob("*/study.json"))
        bad = 0
        if not ids:
            print("No studies on this branch.")
        for sid in ids:
            folder = ROOT / "studies" / sid
            if not folder.is_dir():
                print(f"{sid}: there is no folder studies/{sid} in {ROOT} (is this the right branch?)")
                bad += 1
                continue
            status = load(folder / "study.json").get("status") if (folder / "study.json").is_file() else None
            problems = check_study(folder, ROOT, {"draft": "draft", "review": "review"}.get(status, "main"))
            print(f"{sid}: " + ("passes" if not problems else "\n  - " + "\n  - ".join(problems)))
            bad += bool(problems)
        return 1 if bad else 0
    elif a.cmd == "check-change":
        sid, problems = check_change(ROOT, a.base, a.head, into_main=a.into_main)
        print(f"{sid or 'no study'}: " + ("passes" if not problems else "\n  - " + "\n  - ".join(problems)))
        return 1 if problems else 0
    elif a.cmd == "publish":
        look = credits_from_github if on_github() else None
        tags = publish(ROOT, look)
        Path(ROOT / "tags.txt").write_text("".join(t + "\n" for t in tags))
        print("published: " + (", ".join(tags) or "nothing new"))
    elif a.cmd == "build-site":
        build_site(ROOT, under_way() if on_github() else None)
    elif a.cmd == "compare":
        lines, ok = compare(a.folder, a.out)
        print(("Every table the code made matches the study's copy exactly." if ok else
               "Some tables came out different.") + "\n\n" + "\n".join(lines))
        return 0 if ok else 1
    elif a.cmd == "relay-notes":
        print(f"notes forwarded: {relay_notes()}")
    elif a.cmd == "start":
        return start()
    elif a.cmd == "command":
        return command()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

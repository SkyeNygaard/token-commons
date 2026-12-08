#!/usr/bin/env python3
"""Checking stages 2 and 3: does a second result agree, and has a person reviewed the task.

    python3 tools/checking.py self-check
    python3 tools/checking.py sync-reviews     "Review a task" issues -> reviews.json (on GitHub)

Stage 2. A result agrees when a different contributor sent a full result for the same task
(and the same piece), with models from the same maker, and for every question both asked the
two shares of the counted answer could be the same: their 95% ranges overlap. Ranges are
Wilson intervals, which stay honest when every reply gave the same answer. Tasks without
counted questions (evidence tables, idea pairs) are checked word for word or by form at stage
1, so there a second passing result from someone else counts as agreeing. Two results that
differ are both kept, and the task asks for one more result (build_queue in commons.py).
Results from different makers are never compared: models really do differ.

Stage 3. One review per task, not per result. If the task has owners (/own on its issue),
an owner's review is what counts. If nobody owns it, two different members must review it.
A reviewer must be a member (or a curator) and must not have sent a result for the task. A
review is taken only once the task has passed stage 2. Reviews are public: the issue stays.
"""
from __future__ import annotations

import json
import math
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(Path(__file__).resolve().parent))
import commons  # noqa: E402

Z = 1.96


def wilson(hits, n):
    """The 95% range for a share of `hits` out of `n`."""
    if not n:
        return (0.0, 1.0)
    p = hits / n
    mid = (p + Z * Z / (2 * n)) / (1 + Z * Z / n)
    half = Z * math.sqrt(p * (1 - p) / n + Z * Z / (4 * n * n)) / (1 + Z * Z / n)
    return (max(0.0, mid - half), min(1.0, mid + half))


def shares(task, folder):
    """{question: (hits, counted)} for one result folder of an ask-the-model task."""
    replies = {}
    path = folder / "replies.jsonl"
    if path.exists():
        for line in path.read_text().splitlines():
            if line.strip():
                row = json.loads(line)
                replies.setdefault(str(row.get("id")), []).append(str(row.get("reply", "")))
    out = {}
    for q in task.get("questions") or []:
        got = [commons.answer(q, r) for w in q["wordings"] for r in replies.get(w, [])]
        got = [a for a in got if a is not None]
        if got:
            out[q["id"]] = (sum(a == q["answers"][0] for a in got), len(got))
    return out


def compare(task, a, b):
    """(agrees, questions that differ) for two result folders of the same task."""
    import experiments
    if task.get("scoring") in experiments.SCORERS + ("judge-pairs",) and task.get("scoring") != "literature":
        sa, sb = experiments.measures(task, a), experiments.measures(task, b)
    elif task.get("type") != "ask-the-model" or not task.get("questions"):
        return True, []
    else:
        sa, sb = shares(task, a), shares(task, b)
    differ = []
    for q in sorted(set(sa) & set(sb)):
        lo1, hi1 = wilson(*sa[q])
        lo2, hi2 = wilson(*sb[q])
        if hi1 < lo2 or hi2 < lo1:
            differ.append(q)
    return not differ, differ


def contributor(folder):
    m = commons.FOLDER.fullmatch(folder.name)
    return (m.group("name") if m else folder.name).lower()


def repeat_status(root=ROOT):
    """Stage 2 for every filed result and every task.

    Returns {"results": {"task/folder": {"stage2": "agrees"|"differs"|"waiting", "with": [...],
    "differ_on": [...]}}, "tasks": {task: {"stage2": "passed"|"differs"|"waiting", "pieces_differ": [...]}}}."""
    results, tasks = {}, {}
    for path in sorted((root / "tasks").glob("*/task.json")):
        task = commons.load(path)
        got = commons.result_dirs(root, task["id"])
        if not got:
            continue
        groups = {}
        for d, led in got:
            groups.setdefault((led.get("piece", "all"), commons.family_of(led)), []).append(d)
        piece_ok, piece_differs = {}, set()
        for (piece, _family), folders in groups.items():
            for d in folders:
                others = [o for o in folders if contributor(o) != contributor(d)]
                agree, differ_on = [], set()
                for o in others:
                    ok, qs = compare(task, d, o)
                    if ok:
                        agree.append(o)
                    differ_on.update(qs)
                key = f"{task['id']}/{d.name}"
                if agree:
                    results[key] = {"stage2": "agrees", "with": sorted(contributor(o) for o in agree)}
                    piece_ok[piece] = True
                elif others:
                    results[key] = {"stage2": "differs", "with": sorted(contributor(o) for o in others),
                                    "differ_on": sorted(differ_on)}
                    piece_differs.add(piece)
                else:
                    results[key] = {"stage2": "waiting"}
        pieces = [p["id"] for p in commons.task_pieces(task)]
        stuck = sorted(p for p in piece_differs if not piece_ok.get(p))
        state = "passed" if all(piece_ok.get(p) for p in pieces) else "differs" if stuck else "waiting"
        tasks[task["id"]] = {"stage2": state, "pieces_differ": stuck}
    return {"results": results, "tasks": tasks}


# --- stage 3 ---------------------------------------------------------------

FIELDS = {"task": "Task short name", "scoring": "Did the program score the 20 replies right?",
          "leading": "Does any wording lead the model, or leak the answer?",
          "answers": "Does the result answer the question the task asks?"}
GOOD = {"scoring": "all right", "leading": "no", "answers": "yes"}
CHOICES = {"scoring": ("all right", "some wrong"), "leading": ("no", "yes"), "answers": ("yes", "partly", "no")}


def parse_review(body):
    """The fixed answers of a "Review a task" form, or (None, problem)."""
    form = commons.parse_form(body or "")
    out = {}
    for key, label in FIELDS.items():
        value = (form.get(label) or "").strip()
        if key == "task":
            value = value.strip("`").lower()
            if not commons.PIECE.fullmatch(value):
                return None, "the task short name is missing or not in the form a-z, 0-9 and dashes"
        elif value.lower() not in CHOICES[key]:
            return None, f'"{label}" needs one of: ' + ", ".join(CHOICES[key])
        out[key] = value.lower() if key != "task" else value
    return out, None


def judge(review, by, root=ROOT, stage2=None, counted=None):
    """Whether a review can count, and as whose: ("owner"|"member", None) or (None, reason)."""
    path = root / "tasks" / review["task"] / "task.json"
    if not path.exists():
        return None, f"there is no task called {review['task']}"
    task = commons.load(path)
    stage2 = stage2 if stage2 is not None else repeat_status(root)
    if stage2["tasks"].get(task["id"], {}).get("stage2") != "passed":
        return None, "this task hasn't passed stage 2 yet (a second result that agrees); review it once it has"
    who = by.lower()
    if who in {contributor(d) for d, _ in commons.result_dirs(root, task["id"])}:
        return None, "you sent a result for this task, so your review wouldn't be independent"
    counted = counted if counted is not None else commons.counted_names(root)
    if who not in counted:
        return None, ("only members' reviews count: a GitHub account at least six months old, "
                      "or one that has had a result taken in")
    owners = {o.lower() for o in task.get("owners", [])}
    return ("owner" if who in owners else "member"), None


def review_status(task, reviews):
    """Stage 3 for one task: "passed", "problems", or "waiting" with what it still needs."""
    mine = [r for r in reviews if r["task"] == task["id"]]
    owners = {o.lower() for o in task.get("owners", [])}
    if owners:
        counting = [r for r in mine if r["as"] == "owner"]
        need = "a review by the owner (" + ", ".join(sorted(owners)) + ")"
    else:
        seen, counting = set(), []
        for r in mine:
            if r["by"].lower() not in seen:
                seen.add(r["by"].lower())
                counting.append(r)
        if len(counting) < 2:
            need = f"{2 - len(counting)} more review" + ("s" if len(counting) == 0 else "") + " by members"
            counting = []
        else:
            counting = counting[:2]
    if not counting:
        return {"stage3": "waiting", "needs": need, "by": sorted({r["by"] for r in mine})}
    fine = all(all(r[k] == v for k, v in GOOD.items()) for r in counting)
    return {"stage3": "passed" if fine else "problems", "by": sorted({r["by"] for r in counting})}


def read_reviews(root=ROOT):
    path = root / "reviews.json"
    return commons.load(path) if path.exists() else []


def sync_reviews(root=ROOT):
    """Read every "Review a task" issue, keep those that count in reviews.json, and answer the one
    that triggered the run. Issue text is data: it is parsed into fixed choices, never run."""
    repo = os.environ["GITHUB_REPOSITORY"]
    stage2, counted = repeat_status(root), commons.counted_names(root)
    kept, answers = [], {}
    for issue in sorted(commons.github_all(f"/repos/{repo}/issues?labels=review&state=all"), key=lambda i: i["number"]):
        if "pull_request" in issue:
            continue
        by = issue["user"]["login"]
        review, problem = parse_review(issue.get("body"))
        role = None
        if review:
            role, problem = judge(review, by, root, stage2, counted)
        if role:
            kept.append({"task": review["task"], "by": by, "as": role, "issue": issue["number"],
                         "at": issue["created_at"], **{k: review[k] for k in GOOD}})
        answers[issue["number"]] = (review, role, problem)
    commons.dump(root / "reviews.json", kept)
    commons.build_state(root)
    number = int(os.environ.get("ISSUE_NUMBER") or 0)
    if number in answers and os.environ.get("ISSUE_ACTION") in ("opened", "edited", "reopened"):
        review, role, problem = answers[number]
        if role:
            task = commons.load(root / "tasks" / review["task"] / "task.json")
            state = review_status(task, kept)
            text = (f"Thanks. Your review of `{review['task']}` counts, as {'its owner' if role == 'owner' else 'a member'}. "
                    + {"passed": "The task has now passed stage 3.",
                       "problems": "A review raised a problem, so the task is marked \"problems raised\" until it's fixed.",
                       "waiting": f"It still needs {state.get('needs', 'more reviews')}."}[state["stage3"]])
        else:
            text = f"This review can't count yet: {problem}. Edit the issue to fix it, and it will be read again."
        commons.github(f"/repos/{repo}/issues/{number}/comments", {"body": text})


def self_check():
    import shutil
    import tempfile
    lo, hi = wilson(30, 30)
    assert hi == 1.0 and 0.87 < lo < 0.9, (lo, hi)
    assert wilson(0, 0) == (0.0, 1.0)
    root = Path(tempfile.mkdtemp())
    try:
        (root / "causes" / "ai-safety").mkdir(parents=True)
        commons.dump(root / "causes" / "ai-safety" / "cause.json", {"curators": ["cur"]})
        commons.dump(root / "members.json", [{"github": n, "votes_count_from": "2026-01-01T00:00:00Z"}
                                             for n in ("ada", "ben", "cy", "dee", "eve")])
        task = {"id": "t", "type": "ask-the-model", "status": "open", "wants": 2, "practice": True, "cause": "ai-safety", "title": "T",
                "questions": [{"id": "q", "wordings": ["w1", "w2"], "answers": ["yes", "no"]}]}
        (root / "tasks" / "t").mkdir(parents=True)
        commons.dump(root / "tasks" / "t" / "task.json", task)

        def result(name, yes, n=30, family="claude"):
            d = root / "results" / "t" / f"{name}-2026-12-08"
            d.mkdir(parents=True)
            commons.dump(d / "ledger.json", {"family": family})
            rows = [{"id": "w1" if i % 2 else "w2", "reply": "yes" if i < yes else "no"} for i in range(n)]
            (d / "replies.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))

        result("ada", 30)
        s = repeat_status(root)
        assert s["results"]["t/ada-2026-12-08"]["stage2"] == "waiting" and s["tasks"]["t"]["stage2"] == "waiting"
        result("ben", 5)                     # 100% against 17%: these differ
        s = repeat_status(root)
        assert s["results"]["t/ben-2026-12-08"] == {"stage2": "differs", "with": ["ada"], "differ_on": ["q"]}
        assert s["tasks"]["t"] == {"stage2": "differs", "pieces_differ": ["all"]}
        q = commons.build_queue(root)["tasks"]
        assert q and q[0]["pieces"][0]["left"] == 1, q   # two results differ: ask for a third
        result("cy", 28)                      # 93%: agrees with ada, not with ben
        result("dee", 25, family="gpt")       # another maker is never compared
        s = repeat_status(root)
        assert s["results"]["t/cy-2026-12-08"] == {"stage2": "agrees", "with": ["ada"]}
        assert s["results"]["t/dee-2026-12-08"]["stage2"] == "waiting"
        assert s["tasks"]["t"]["stage2"] == "passed"

        # stage 3
        body = ("### Task short name\n\nt\n\n### Did the program score the 20 replies right?\n\nall right\n\n"
                "### Does any wording lead the model, or leak the answer?\n\nNo\n\n"
                "### Does the result answer the question the task asks?\n\nyes\n")
        r, problem = parse_review(body)
        assert r == {"task": "t", "scoring": "all right", "leading": "no", "answers": "yes"} and not problem
        assert parse_review(body.replace("\nyes\n", "\nmaybe\n"))[0] is None
        assert judge(r, "ada", root)[1].startswith("you sent a result")
        assert judge(r, "zed", root)[1].startswith("only members")
        assert judge(r, "eve", root) == ("member", None)
        assert judge(dict(r, task="nope"), "eve", root)[0] is None
        one = dict(r, by="eve", **{"as": "member"})
        assert review_status(task, [one]) == {"stage3": "waiting", "needs": "1 more review by members", "by": ["eve"]}
        assert review_status(task, [one, one])["stage3"] == "waiting"      # the same person twice is one review
        two = dict(one, by="cur", answers="partly")
        assert review_status(task, [one, two]) == {"stage3": "problems", "by": ["cur", "eve"]}
        owned = dict(task, owners=["Eve"])
        commons.dump(root / "tasks" / "t" / "task.json", owned)
        assert judge(r, "eve", root) == ("owner", None)
        assert review_status(owned, [dict(two, **{"as": "member"})])["stage3"] == "waiting"
        assert review_status(owned, [dict(one, **{"as": "owner"})]) == {"stage3": "passed", "by": ["eve"]}
        commons.dump(root / "tasks" / "t" / "task.json", dict(task, id="t"))
        shutil.rmtree(root / "results" / "t" / "cy-2026-12-08")
        assert judge(r, "eve", root)[1].startswith("this task hasn't passed")
    finally:
        shutil.rmtree(root)
    print("checking: all checks pass")


if __name__ == "__main__":
    job = sys.argv[1] if len(sys.argv) > 1 else ""
    if job == "self-check":
        self_check()
    elif job == "sync-reviews":
        sync_reviews()
    else:
        sys.exit(__doc__)

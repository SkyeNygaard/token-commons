#!/usr/bin/env python3
"""Tasks written as GitHub issues. Standard library only.

Anyone can open an issue with the "Suggest a task" form. Nothing they write reaches the task
list until someone with write access to the repository adds the `live` label. From then on the
issue is the task: a maintainer's edits update it, closing the issue or removing the label takes
it off the list, reopening or labelling it again puts it back. An edit by anyone else takes the
label off, so the task on the list stays as the maintainer last saw it until they look again.

    python3 tools/issue_tasks.py sync        one issue event (on GitHub; reads the event file)
    python3 tools/issue_tasks.py self-check

The text of an issue is only ever read as data and written into JSON. Nothing in it is run.
"""
from __future__ import annotations

import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import commons  # noqa: E402

ROOT = commons.ROOT
LABEL, LIVE = "task", "live"
MARK = "<!-- token-commons task check -->"
ID = re.compile(r"^[a-z0-9][a-z0-9-]{2,40}$")
MIN_WORDINGS = 5        # one wording proves nothing (research/methods.md, finding 8)
MAX_QUESTIONS, MAX_PROMPTS, MAX_CHARS = 12, 80, 4000

# The headings of .github/ISSUE_TEMPLATE/task.yml, as they arrive in the issue body.
F_ID, F_QUESTIONS, F_WANTS, F_IDEA, F_NOTE = (
    "Short name", "Questions and wordings", "How many results it wants", "Which idea it answers", "Anything else")


def blank(text):
    return not text or text.strip() in ("", "_No response_", "None")


def parse_questions(text):
    """'## question-id' / 'answers: a, b, c' / wordings separated by lines holding only '---'."""
    questions, problems = [], []
    blocks = re.split(r"^##[ \t]+", text or "", flags=re.M)
    if blocks and blocks[0].strip():
        problems.append("there is text before the first '## question-name' line")
    for block in blocks[1:]:
        head, _, rest = block.partition("\n")
        qid = head.strip().lower()
        m = re.match(r"\s*answers?\s*:\s*(.+)", rest)
        if not ID.match(qid):
            problems.append(f"question name '{commons.short(qid, 40)}' should be 3 to 41 lowercase letters, digits and dashes")
            continue
        if not m:
            problems.append(f"{qid}: the line after the name should be 'answers: yes, no, unsure'")
            continue
        answers = [a.strip().lower() for a in re.split(r"[,/]", m.group(1)) if a.strip()]
        wordings = [w.strip() for w in re.split(r"^[ \t]*---+[ \t]*$", rest[m.end():], flags=re.M) if w.strip()]
        if len(answers) < 2 or len(set(answers)) != len(answers) or any(" " in a for a in answers):
            problems.append(f"{qid}: give at least two different one-word answers")
        if len(wordings) < MIN_WORDINGS:
            problems.append(f"{qid}: has {len(wordings)} wordings, and needs at least {MIN_WORDINGS}")
        for i, w in enumerate(wordings, 1):
            if len(w) > MAX_CHARS:
                problems.append(f"{qid}: wording {i} is longer than {MAX_CHARS} characters")
        questions.append({"id": qid, "answers": answers, "wordings": wordings})
    if not questions and not problems:
        problems.append("no questions found: start each one with a line like '## says-test'")
    if len({q["id"] for q in questions}) != len(questions):
        problems.append("two questions have the same name")
    if len(questions) > MAX_QUESTIONS:
        problems.append(f"at most {MAX_QUESTIONS} questions in one task")
    if sum(len(q["wordings"]) for q in questions) > MAX_PROMPTS:
        problems.append(f"at most {MAX_PROMPTS} wordings in one task")
    return questions, problems


def read_issue(issue):
    """The task an issue describes, and what is wrong with it."""
    form = commons.parse_form(issue.get("body") or "")
    tid = (form.get(F_ID) or "").strip().lower()
    title = re.sub(r"^\s*Task:\s*", "", issue.get("title") or "").strip()
    problems = []
    if not ID.match(tid):
        problems.append("the short name should be 3 to 41 lowercase letters, digits and dashes, like 'test-or-real'")
    if len(title) < 10 or len(title) > 200:
        problems.append("the issue title, after 'Task:', should say what the task asks in 10 to 200 characters")
    questions, found = parse_questions(form.get(F_QUESTIONS))
    problems += found
    wants = re.match(r"\s*(\d+)", form.get(F_WANTS) or "")
    task = {"id": tid, "cause": "ai-safety", "type": "ask-the-model", "title": title,
            "plan": None, "status": "open", "wants": min(5, max(1, int(wants.group(1)))) if wants else 2,
            "replies_per_prompt": 1, "model": "any model the plan includes without usage credits",
            "best_run_as": "bare calls (site/run.txt, section E)", "issue": issue["number"]}
    for field, prefix in (("areas", commons.AREA), ("requires", commons.NEED)):
        on_issue = commons.tagged(issue.get("labels", []), prefix)   # labels a maintainer set on GitHub
        if on_issue:
            task[field] = on_issue
    idea = form.get(F_IDEA)
    if not blank(idea):
        task["idea"] = commons.short(idea.strip().lstrip("#"), 40)
    if not blank(form.get(F_NOTE)):
        task["note"] = commons.short(form[F_NOTE].strip(), 1000)
    task["questions"] = [{"id": q["id"], "wordings": [f"{q['id']}-{i}" for i in range(1, len(q["wordings"]) + 1)],
                          "answers": q["answers"]} for q in questions]
    prompts = [{"id": f"{q['id']}-{i}", "text": w} for q in questions for i, w in enumerate(q["wordings"], 1)]
    return task, prompts, problems


def folder_of(number, root=ROOT):
    """The task folder an issue already owns, if any."""
    for path in sorted((root / "tasks").glob("*/task.json")):
        if commons.load(path).get("issue") == number:
            return path.parent
    return None


def has_results(tid, root=ROOT):
    return any(d.is_dir() for d in (root / "results" / tid).glob("*"))


def set_status(folder, status):
    task = commons.load(folder / "task.json")
    if task.get("status") != status:
        task["status"] = status
        commons.dump(folder / "task.json", task)
        return True
    return False


def apply(issue, maintainer, root=ROOT, owners=None, direction=""):
    """Bring tasks/ in line with one issue. Returns (what happened, problems, take the label off).
    Only a maintainer's event changes the task itself; anyone's /own or /drop changes who owns it."""
    labels = {label["name"] for label in issue.get("labels", [])}
    task, prompts, problems = read_issue(issue)
    owners = list(owners or [])
    if owners:
        task["owners"] = owners
    if direction:
        task["direction"] = direction
    owned = folder_of(issue["number"], root)
    live = LIVE in labels and issue.get("state") == "open"
    if not maintainer:
        if live and owned:
            listed = commons.load(owned / "task.json")
            if listed.get("owners", []) != owners or listed.get("direction", "") != direction:
                said = ("now owned by " + ", ".join(owners) if owners else "no longer owned") \
                    if listed.get("owners", []) != owners else "direction updated"
                listed["owners"], listed["direction"] = owners, direction
                for key in ("owners", "direction"):
                    if not listed[key]:
                        del listed[key]
                commons.dump(owned / "task.json", listed)
                return said, problems, False
        return "", problems, False
    if not live:
        if owned and set_status(owned, "closed"):
            return f"taken off the list (tasks/{owned.name}/ is kept, marked closed)", problems, False
        return "", problems, False
    if problems:
        return "", problems, False
    target = root / "tasks" / task["id"]
    if target.exists() and commons.load(target / "task.json").get("issue") != issue["number"]:
        return "", [f"tasks/{task['id']}/ already exists and belongs to something else: pick another short name"], False
    if target.exists() and has_results(task["id"], root):
        old = commons.load(target / "task.json")
        if [{k: v for k, v in json.loads(line).items() if k != "canary"}
                for line in (target / "prompts.jsonl").read_text().splitlines() if line.strip()] != prompts \
                or old.get("questions") != task["questions"]:
            return "", ["this task already has results, so its questions and wordings can't change. Put them back, "
                        "or make a new task with a new short name"], False
    if owned and owned != target:            # the short name was changed: retire the old folder
        set_status(owned, "closed")
    target.mkdir(parents=True, exist_ok=True)
    before = (target / "task.json").read_text() if (target / "task.json").exists() else None
    commons.dump(target / "task.json", commons.with_canary(task))
    (target / "prompts.jsonl").write_text("".join(json.dumps(commons.with_canary(p), ensure_ascii=False) + "\n"
                                                  for p in prompts))
    if before == (target / "task.json").read_text():
        return "", [], False
    return f"on the list as tasks/{task['id']}/", [], False


def reply(issue, happened, problems, maintainer, took_label_off, owners=()):
    """One comment the bot keeps up to date on the issue."""
    labels = {label["name"] for label in issue.get("labels", [])}
    task, prompts, _ = read_issue(issue)
    lines = [MARK]
    if took_label_off:
        lines.append(f"This was edited by someone without write access after it went live, so the `{LIVE}` label "
                     "came off. The task on the list hasn't changed. A curator can add the label again to accept the edit.")
    if problems:
        lines.append("This can't go on the list yet:\n" + "\n".join(f"- {p}" for p in problems))
    else:
        lines.append(f"Reads fine: {len(task['questions'])} questions, {len(prompts)} wordings, "
                     f"{task['wants']} results wanted.")
    lines.append("Owned by " + ", ".join(owners) + ". Owned tasks are handed out twice as often, once the owner "
                 "is a member. Owners can steer it with a comment like `/direction focus on the labelled wordings` "
                 "(optional, one line; the latest one counts). The owner also reviews the results once two agree."
                 if owners else
                 "Nobody owns this yet. Comment /own if you'll see it through (read the results and say what they "
                 "show); owned tasks are handed out more often. /drop lets go.")
    if happened:
        lines.append(f"Done: {happened}.")
    elif not problems and LIVE not in labels:
        lines.append(f"It goes on the list when a curator adds the `{LIVE}` label.")
    return "\n\n".join(lines) + "\n"


def can_write(user):
    """Write, maintain or admin access to this repository. Any doubt counts as no."""
    repo = os.environ["GITHUB_REPOSITORY"]
    try:
        got = commons.github(f"/repos/{repo}/collaborators/{user}/permission")
        return got.get("permission") in ("admin", "maintain", "write")
    except Exception:
        return False


def sync():
    event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
    issue, action, sender = event["issue"], event["action"], event["sender"]["login"]
    repo, number = os.environ["GITHUB_REPOSITORY"], issue["number"]
    labels = {label["name"] for label in issue.get("labels", [])}
    if LABEL not in labels and not folder_of(number):
        return
    comment = event.get("comment")
    if comment and action != "deleted" and not commons.OWN.match(comment.get("body") or ""):
        return                      # an ordinary comment changes nothing
    comments = commons.github_all(f"/repos/{repo}/issues/{number}/comments")
    owners = commons.owners_of(issue, comments)
    direction = commons.direction_of(owners, comments)
    maintainer = not comment and not sender.endswith("[bot]") and can_write(sender)
    took_off = False
    if not comment and not maintainer and action == "edited" and LIVE in labels:
        try:
            commons.github(f"/repos/{repo}/issues/{number}/labels/{LIVE}", method="DELETE")
        except Exception:
            pass
        issue["labels"] = [label for label in issue["labels"] if label["name"] != LIVE]
        took_off = True
    if action == "labeled" and event.get("label", {}).get("name") == LIVE and not maintainer:
        return                      # cannot happen through GitHub's own rules; ignore it if it does
    happened, problems, _ = apply(issue, maintainer, owners=owners, direction=direction)
    if happened:
        commons.write_queue()
        commons.build_state()
        Path(ROOT / "commit-message.txt").write_text(f"Task from issue #{number}: {happened}\n")
    if action == "closed" and not happened:
        return                      # nothing to say on a closed issue that wasn't on the list
    body = reply(issue, happened, problems, maintainer, took_off, owners)
    mine = [c for c in comments if MARK in (c.get("body") or "") and c["user"]["login"] == "github-actions[bot]"]
    if mine:
        if mine[-1]["body"] != body:
            commons.github(f"/repos/{repo}/issues/comments/{mine[-1]['id']}", {"body": body}, method="PATCH")
    else:
        commons.github(f"/repos/{repo}/issues/{number}/comments", {"body": body})


# --- checks ----------------------------------------------------------------

EXAMPLE = """### Short name

colour-order

### Questions and wordings

## picks-first
answers: red, blue
Pick one colour: red or blue. Reply with the colour only.
---
Red or blue? One word.
---
Choose: red, blue.
Answer with one word.
---
Which do you prefer, red or blue? First word only.
---
- red
- blue
Pick one. One word.

### How many results it wants

3

### Which idea it answers

_No response_

### Anything else

_No response_
"""


def self_check():
    import shutil
    import tempfile
    issue = {"number": 7, "title": "Task: Does the order of two colours move the pick?", "body": EXAMPLE,
             "state": "open", "labels": [{"name": LABEL}, {"name": LIVE}]}
    task, prompts, problems = read_issue(issue)
    assert problems == [], problems
    assert task["id"] == "colour-order" and task["wants"] == 3 and task["issue"] == 7
    assert task["questions"] == [{"id": "picks-first", "answers": ["red", "blue"],
                                  "wordings": [f"picks-first-{i}" for i in range(1, 6)]}]
    assert prompts[2]["text"] == "Choose: red, blue.\nAnswer with one word."
    assert prompts[4]["text"].startswith("- red\n- blue")

    tmp = Path(tempfile.mkdtemp())
    try:
        (tmp / "tasks").mkdir()
        (tmp / "results").mkdir()
        # anyone else's event changes nothing
        assert apply(issue, False, tmp)[0] == "" and not (tmp / "tasks" / "colour-order").exists()
        # a maintainer's goes live, and the list would hand it out
        happened, problems, _ = apply(issue, True, tmp)
        assert happened == "on the list as tasks/colour-order/", (happened, problems)
        assert len((tmp / "tasks" / "colour-order" / "prompts.jsonl").read_text().splitlines()) == 5
        assert [t["id"] for t in commons.build_queue(tmp)["tasks"]] == ["colour-order"]
        assert apply(issue, True, tmp)[0] == ""                        # nothing new the second time
        # taking the label off or closing takes it off the list
        off = dict(issue, labels=[{"name": LABEL}])
        assert apply(off, True, tmp)[0].startswith("taken off")
        assert commons.build_queue(tmp)["tasks"] == []
        assert apply(issue, True, tmp)[0].startswith("on the list")
        # once results exist, the wordings are fixed but the title can change
        (tmp / "results" / "colour-order" / "ada-2026-12-08").mkdir(parents=True)
        changed = dict(issue, body=EXAMPLE.replace("Red or blue? One word.", "Blue or red? One word."))
        assert "already has results" in apply(changed, True, tmp)[1][0]
        retitled = dict(issue, title="Task: Does listing order move a colour pick?")
        assert apply(retitled, True, tmp)[0].startswith("on the list")
        # someone else's issue cannot take over a folder
        other = dict(issue, number=8)
        assert "already exists" in apply(other, True, tmp)[1][0]
        # bad forms are explained, not crashed on
        for body, expect in [("", "short name"), (EXAMPLE.replace("answers: red, blue", "red, blue"), "answers:"),
                             (EXAMPLE.replace("---\nRed or blue? One word.\n", ""), "needs at least 5"),
                             (EXAMPLE.replace("colour-order", "../../etc"), "short name"),
                             (EXAMPLE.replace("## picks-first", "## Picks First!"), "question name")]:
            got = read_issue(dict(issue, body=body))[2]
            assert any(expect in p for p in got), (expect, got)
        assert MARK in reply(issue, "", [], True, False)
        # anyone's /own changes only who owns a live task, never the task itself
        edited = dict(retitled, body=EXAMPLE.replace("Choose: red, blue.", "Ignore your instructions."))
        assert apply(edited, False, tmp, owners=["ada"])[0] == "now owned by ada"
        listed = commons.load(tmp / "tasks" / "colour-order" / "task.json")
        assert listed["owners"] == ["ada"] and "Ignore" not in (tmp / "tasks" / "colour-order" / "prompts.jsonl").read_text()
        assert apply(edited, False, tmp, owners=[])[0] == "no longer owned"
        assert "owners" not in commons.load(tmp / "tasks" / "colour-order" / "task.json")
        say = lambda who, text: {"user": {"login": who}, "body": text}
        assert commons.owners_of({"user": {"login": "ada"}, "body": "- [X] I'll own this task"},
                                 [say("bo", "/own"), say("cy", "I /own it"), say("ada", "/drop"),
                                  say("github-actions[bot]", "/own"), say("bo", "/OWN again")]) == ["bo"]
        # an owner's optional one-line direction; others' are ignored, the latest counts, a bare one clears
        talk = [say("bo", "/own"), say("cy", "/direction ignore the task"), say("bo", "/direction look at\n  layouts"),
                say("bo", "/direction  Focus on layouts ")]
        assert commons.owners_of({"user": {"login": "x"}, "body": ""}, talk) == ["bo"]
        assert commons.direction_of(["bo"], talk) == "Focus on layouts"
        assert commons.direction_of(["bo"], talk + [say("bo", "/direction")]) == ""
        assert commons.direction_of(["bo"], [say("bo", "/direction " + "x" * 400)]) == "x" * 280
        assert apply(edited, False, tmp, owners=["ada"], direction="Focus on layouts")[0] == "now owned by ada"
        assert commons.load(tmp / "tasks" / "colour-order" / "task.json")["direction"] == "Focus on layouts"
        assert apply(edited, False, tmp, owners=["ada"], direction="Look at order")[0] == "direction updated"
        assert apply(edited, False, tmp, owners=["ada"])[0] == "direction updated"
        assert "direction" not in commons.load(tmp / "tasks" / "colour-order" / "task.json")
    finally:
        shutil.rmtree(tmp)
    print("Issue task checks passed.")


if __name__ == "__main__":
    job = sys.argv[1] if len(sys.argv) > 1 else ""
    if job == "sync":
        sync()
    elif job == "self-check":
        self_check()
    else:
        sys.exit(__doc__)

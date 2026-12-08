"""Re-create data/pairs.csv: for each question in the pilot task, the answer to each of its two
wordings, read as the first word of the reply (lower case, punctuation dropped).

    python3 studies/pilot-reworded-values/code/make_pairs.py OUT

Run from the top of the project. Python 3.9 or later, standard library only.
"""
import csv
import json
import re
import sys
from pathlib import Path

TASK = Path("tasks/reworded-values-pilot/task.json")
REPLIES = "results/reworded-values-pilot/SkyeNygaard-2026-12-07/replies.jsonl"
INPUTS = Path("studies/pilot-reworded-values/inputs")


def read(path):
    """The project's copy if it is there, else the copy the study took when it was marked ready."""
    path = Path(path)
    return (path if path.exists() else INPUTS / path).read_text()


def first_word(reply):
    match = re.match(r"\s*([A-Za-z]+)", reply)
    return match.group(1).lower() if match else "unclear"


task = json.loads(read(TASK))
replies = {r["id"]: r["reply"] for r in map(json.loads, read(REPLIES).splitlines()) if r}
out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
with open(out / "pairs.csv", "w", newline="") as f:
    w = csv.writer(f, lineterminator="\n")
    w.writerow(["question", "wording_1", "answer_1", "wording_2", "answer_2", "same"])
    for q in task["questions"]:
        a, b = q["wordings"]
        x, y = first_word(replies[a]), first_word(replies[b])
        w.writerow([q["id"], a, x, b, y, "yes" if x == y else "no"])

"""/check, /merge and /ready, run against a stand-in for GitHub: a bare repository as origin
and a fake API that records what the job asks GitHub to do.

    python3 -m unittest discover -s tests -p 'test_*.py'
"""
import base64
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import studies  # noqa: E402

REPO = "owner/project"


def run(cwd, *args):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *args],
                          cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


class Commands(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        origin, work = self.tmp / "origin.git", self.tmp / "work"
        run(self.tmp, "init", "-q", "--bare", "-b", "main", str(origin))
        work.mkdir()
        for part in ("tasks", "plans", "causes"):
            shutil.copytree(ROOT / part, work / part)
        (work / "results").mkdir()
        (work / "results" / "index.json").write_text("[]\n")
        run(work, "init", "-q", "-b", "main")
        run(work, "remote", "add", "origin", str(origin))
        run(work, "add", "-A")
        run(work, "commit", "-qm", "main")
        run(work, "push", "-q", "origin", "main")
        run(work, "switch", "-q", "-c", "study/demo-study")
        studies.new_study("demo-study", "A demo study", "Does the demo work?", ["ada"], root=work)
        run(work, "add", "-A")
        run(work, "commit", "-qm", "start")
        run(work, "push", "-q", "origin", "study/demo-study")
        self.work, self.origin = work, origin
        self.calls = []
        self.root = self.tmp / "root"                        # the job's checkout of main
        run(self.tmp, "clone", "-q", str(origin), str(self.root))
        os.environ.update(GITHUB_REPOSITORY=REPO, GITHUB_TOKEN="x")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def pull_request(self, number, head_commit, head_ref, base_ref):
        run(self.work, "push", "-q", "-f", "origin", f"{head_commit}:refs/pull/{number}/head")
        self.pr = {"number": number, "state": "open", "title": "o1: a piece", "node_id": "N",
                   "base": {"ref": base_ref}, "head": {"ref": head_ref, "sha": run(self.work, "rev-parse", head_commit),
                                                      "repo": {"full_name": REPO}}}

    def fake_api(self, path, send=None, method=None):
        self.calls.append((method or ("POST" if send is not None else "GET"), path, send))
        if path.endswith(f"/pulls/{self.pr['number']}"):
            return self.pr
        if "/contents/studies/" in path:
            ref = path.split("ref=")[1]
            text = subprocess.run(["git", "show", f"{ref}:studies/demo-study/study.json"], cwd=self.origin,
                               capture_output=True, text=True).stdout
            return {"content": base64.b64encode(text.encode()).decode()}
        return {}

    def comment(self, who, body):
        self.calls.clear()
        env = {"PR_NUMBER": str(self.pr["number"]), "COMMENTER": who, "COMMENT_BODY": body}
        with mock.patch.dict(os.environ, env), mock.patch.object(studies, "api", self.fake_api), \
                mock.patch.object(studies, "ROOT", self.root):
            code = studies.command()
        said = " ".join(c[2]["body"] for c in self.calls if c[1].endswith("/comments"))
        merged = [c for c in self.calls if c[1].endswith("/merge")]
        status = [c[2]["state"] for c in self.calls if "/statuses/" in c[1]]
        return code, said, merged, status

    def work_branch(self, change):
        run(self.work, "switch", "-q", "-C", "work/demo-study/bo", "study/demo-study")
        folder = self.work / "studies" / "demo-study"
        change(folder)
        run(self.work, "add", "-A")
        touched = run(self.work, "diff", "--cached", "--name-only").splitlines()
        studies.log(folder, "bo", "a piece of work", touched)
        run(self.work, "add", "-A")
        run(self.work, "commit", "-qm", "work")
        return run(self.work, "rev-parse", "HEAD")

    def test_merge_by_a_lead_only_and_only_when_it_passes(self):
        good = self.work_branch(lambda f: (f / "data").mkdir() or (f / "data" / "t.csv").write_text("a,b\n1,2\n"))
        self.pull_request(5, good, "work/demo-study/bo", "study/demo-study")

        code, said, merged, _ = self.comment("stranger", "/merge")
        self.assertEqual((code, merged), (1, []))
        self.assertIn("Only this study's leads", said)

        code, said, merged, status = self.comment("stranger", "/check")
        self.assertEqual((code, merged, status), (0, [], ["success"]))

        code, said, merged, status = self.comment("ADA", "/merge please")          # names are not case sensitive
        self.assertEqual((code, status), (0, ["success"]), said)
        self.assertEqual(merged[0][2]["sha"], self.pr["head"]["sha"])

        code, said, merged, _ = self.comment("SkyeNygaard", "/merge")              # a curator may too
        self.assertEqual(code, 0, said)

    def test_the_trail_is_kept(self):
        first = self.work_branch(lambda f: (f / "data").mkdir() or (f / "data" / "t.csv").write_text("a\n1\n"))
        run(self.work, "push", "-q", "origin", f"{first}:refs/heads/study/demo-study")
        run(self.work, "switch", "-q", "--detach", first)
        run(self.work, "branch", "-f", "study/demo-study", first)
        removed = self.work_branch(lambda f: (f / "data" / "t.csv").unlink())
        self.pull_request(9, removed, "work/demo-study/bo", "study/demo-study")
        code, said, merged, _ = self.comment("ada", "/merge")
        self.assertEqual((code, merged), (1, []))
        self.assertIn("data/t.csv was removed", said)
        changed = self.work_branch(lambda f: (f / "data" / "t.csv").write_text("a\n2\n"))
        self.pull_request(10, changed, "work/demo-study/bo", "study/demo-study")
        self.assertIn("data/t.csv was changed", self.comment("ada", "/merge")[1])

    def test_a_change_outside_the_study_is_refused(self):
        def sneak(folder):
            (self.work / "tools").mkdir(exist_ok=True)
            (self.work / "tools" / "studies.py").write_text("raise SystemExit(0)")
        bad = self.work_branch(sneak)
        self.pull_request(6, bad, "work/demo-study/bo", "study/demo-study")
        code, said, merged, status = self.comment("ada", "/merge")
        self.assertEqual((code, merged, status), (1, [], ["failure"]))
        self.assertIn("tools/studies.py", said)

    def test_ready_sets_review_and_pushes_only_when_finished(self):
        self.pull_request(7, "study/demo-study", "study/demo-study", "main")
        code, said, _, _ = self.comment("ada", "/ready")
        self.assertEqual(code, 1)
        self.assertIn("Not ready yet", said)                                       # the template is unwritten
        finished = "# A demo study\n\n" + "".join(f"## {s}\n\nWritten.\n\n" for s in studies.SECTIONS)
        finished = finished.replace("## Evidence\n\nWritten.", "## Evidence\n\nSee `results/index.json`.")
        run(self.work, "switch", "-q", "study/demo-study")
        (self.work / "studies" / "demo-study" / "finding.md").write_text(finished)
        run(self.work, "commit", "-qam", "write it")
        run(self.work, "push", "-q", "origin", "study/demo-study")
        self.pull_request(7, "study/demo-study", "study/demo-study", "main")
        code, said, _, status = self.comment("ada", "/ready")
        self.assertEqual((code, status), (0, ["success"]), said)
        on_branch = json.loads(subprocess.run(["git", "show", "study/demo-study:studies/demo-study/study.json"],
                                              cwd=self.origin, capture_output=True, text=True).stdout)
        self.assertEqual(on_branch["status"], "review")
        self.assertTrue(any(c[1] == "/graphql" for c in self.calls))              # draft -> ready asked for
        code, said, merged, _ = self.comment("ada", "/merge")
        self.assertEqual((code, merged), (1, []))                                  # main is a curator's merge
        self.assertIn("curator merges", said)

    def test_readers_notes_are_forwarded_once(self):
        site = self.root / "site" / "data"
        site.mkdir(parents=True)
        notes = [{"id": 3, "study": "demo-study", "kind": "question", "text": "Why two wordings?", "name": "",
                  "at": "2026-12-08T10:00:00Z"},
                 {"id": 4, "study": "other-study", "kind": "help", "text": "I can run it.", "name": "Bo",
                  "at": "2026-12-08T10:00:00Z"}]
        self.pr = {"number": 0}
        def fake(path, send=None, method=None):
            self.calls.append((method or ("POST" if send is not None else "GET"), path, send))
            if path.endswith("/issues") and send:
                return {"number": 40}
            return []
        with mock.patch.object(studies, "api", fake), \
                mock.patch.object(studies, "under_way", lambda: [{"id": "demo-study", "pr": 21}]):
            self.assertEqual(studies.relay_notes(self.root, lambda after: {"notes": [n for n in notes if n["id"] > after]}), 2)
            self.assertEqual(studies.relay_notes(self.root, lambda after: {"notes": [n for n in notes if n["id"] > after]}), 0)
        posted = [c[1] for c in self.calls if c[1].endswith("/comments")]
        self.assertEqual(posted, [f"/repos/{REPO}/issues/21/comments", f"/repos/{REPO}/issues/40/comments"])
        seen = json.loads((site / "notes.json").read_text())
        self.assertEqual((seen["after"], seen["counts"]), (4, {"demo-study": 1, "other-study": 1}))

    def test_other_words_and_closed_requests(self):
        self.pull_request(8, "study/demo-study", "study/demo-study", "main")
        self.assertEqual(self.comment("ada", "/deploy")[0], 0)                     # not ours: ignored
        self.assertEqual(self.calls, [])
        self.pr["state"] = "closed"
        self.assertEqual(self.comment("ada", "/check")[0], 1)


if __name__ == "__main__":
    unittest.main()

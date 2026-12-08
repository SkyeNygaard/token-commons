"""Studies sent by strangers: the checks must refuse them with a reason, never crash, and never
read outside the study's folder.

    python3 -m unittest discover -s tests -p 'test_*.py'
"""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import studies  # noqa: E402

FINDING = studies.TEMPLATE.format(title="A title")
GOOD = {"id": "a-study", "title": "A title here", "question": "A question here?", "status": "draft",
        "version": 1, "leads": ["ada"], "people": [], "idea": None, "plan": None, "tasks": [], "open": []}

BAD_STUDY_JSON = {
    "deeply nested": "[" * 100_000,
    "a list": "[1, 2]",
    "null": "null",
    "a title that is a list": json.dumps(dict(GOOD, title=["x"])),
    "tasks as an object": json.dumps(dict(GOOD, tasks={"../../etc": 1})),
    "a task that climbs out": json.dumps(dict(GOOD, tasks=["../../tools"])),
    "a plan that climbs out": json.dumps(dict(GOOD, plan="plans/../../README.md")),
    "people as strings": json.dumps(dict(GOOD, people=["ada"])),
    "open as a string": json.dumps(dict(GOOD, open="o1")),
    "version as text": json.dumps(dict(GOOD, version="1")),
    "leads not a list": json.dumps(dict(GOOD, leads="ada")),
    "not UTF-8": b"\xff\xfe{",
}


class HostileStudies(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.folder = self.tmp / "studies" / "a-study"
        self.folder.mkdir(parents=True)
        (self.folder / "finding.md").write_text(FINDING)
        studies.log(self.folder, "ada", "started it", ["studies/a-study/finding.md"])

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_good_one_passes(self):
        (self.folder / "study.json").write_text(json.dumps(GOOD))
        self.assertEqual(studies.check_study(self.folder, ROOT, "draft"), [])

    def test_ledger_read_kept_in_inputs(self):
        """A project file that changed after it was read passes only if inputs/ holds the exact copy read."""
        root = self.tmp
        (root / "results" / "t").mkdir(parents=True)
        (root / "results" / "t" / "r.json").write_text('{"a": 1, "canary": "x"}')
        old = b'{"a": 1}'
        import hashlib
        entry = {"who": "ada", "did": "read the result", "read": [
            {"path": "results/t/r.json", "sha256": hashlib.sha256(old).hexdigest()}], "wrote": []}
        (self.folder / "ledger" / "2026-12-08-ada-9.json").write_text(json.dumps(entry))
        self.assertTrue(any("fingerprint" in p for p in studies.check_ledger(self.folder, root)))
        (self.folder / "inputs" / "results" / "t").mkdir(parents=True)
        (self.folder / "inputs" / "results" / "t" / "r.json").write_bytes(b'{"a": 2}')
        self.assertTrue(any("fingerprint" in p for p in studies.check_ledger(self.folder, root)))
        (self.folder / "inputs" / "results" / "t" / "r.json").write_bytes(old)
        self.assertEqual(studies.check_ledger(self.folder, root), [])

    def test_bad_study_json_is_refused_not_crashed(self):
        for name, text in BAD_STUDY_JSON.items():
            with self.subTest(name):
                path = self.folder / "study.json"
                path.write_bytes(text if isinstance(text, bytes) else text.encode())
                self.assertTrue(studies.check_study(self.folder, ROOT, "draft"), name)

    def test_binary_finding_is_refused_not_crashed(self):
        (self.folder / "study.json").write_text(json.dumps(GOOD))
        (self.folder / "finding.md").write_bytes(b"\x00\xff" * 1000)
        self.assertTrue(studies.check_study(self.folder, ROOT, "draft"))

    def test_hostile_change_in_git(self):
        repo = self.tmp / "repo"
        repo.mkdir()
        g = lambda *a: subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.org", *a],
                                      cwd=repo, check=True, capture_output=True)
        g("init", "-q", "-b", "main")
        (repo / "README.md").write_text("x")
        g("add", "-A")
        g("commit", "-qm", "base")
        for name, text in BAD_STUDY_JSON.items():
            with self.subTest(name):
                g("switch", "-q", "-C", "try", "main")
                (repo / "studies" / "a-study").mkdir(parents=True, exist_ok=True)
                (repo / "studies" / "a-study" / "finding.md").write_text(FINDING)
                data = text if isinstance(text, bytes) else text.encode()
                (repo / "studies" / "a-study" / "study.json").write_bytes(data)
                g("add", "-A")
                g("commit", "-qm", name)
                sid, problems = studies.check_change(repo, "main", "HEAD", ROOT)
                self.assertTrue(problems, name)
                shutil.rmtree(repo / "studies")


if __name__ == "__main__":
    unittest.main()

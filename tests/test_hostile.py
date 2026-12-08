"""Results and choices sent by strangers: the checks must refuse them, never crash, and never
read or write outside the folders they are given.

    python3 -m unittest discover -s tests -p 'test_*.py'
"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import commons  # noqa: E402

GOOD_LEDGER = {"extras_on": False, "model": "m", "readings": []}
DEEP = "[" * 100_000          # deep enough to overflow Python's JSON parser

BAD_LEDGERS = {
    "deeply nested": DEEP,
    "a list": "[1, 2]",
    "a string": '"x"',
    "null": "null",
    "unknown time zone": json.dumps(dict(GOOD_LEDGER, settings={
        "timezone": "Mars/Base", "pace": 1, "week_pace": 1, "awake": ["08:00", "23:30"]})),
    "short awake": json.dumps(dict(GOOD_LEDGER, settings={
        "timezone": "UTC", "pace": "x", "week_pace": 1, "awake": [1]},
        readings=[{"at": "x", "when": "before"}])),
    "readings not objects": json.dumps(dict(GOOD_LEDGER, readings=[1, "x", None])),
    "weekly junk": json.dumps(dict(GOOD_LEDGER, readings=[{
        "at": "2026-12-08T07:00:00Z", "when": "before",
        "weekly": [{"name": 1, "used": "a", "resets_at": "b"}], "five_hour": 3}])),
    "NaN usage": '{"extras_on": false, "model": "m", "readings": [{"at": "2026-12-08T07:00:00Z",'
                 ' "when": "before", "five_hour": {"used": NaN, "resets_at": "2026-12-08T09:00:00Z"}}]}',
    "huge numbers": '{"extras_on": false, "model": "m", "readings": [{"at": "2026-12-08T07:00:00Z",'
                    ' "when": "before", "five_hour": {"used": 1e400, "resets_at": "9999-12-31T23:59:59Z"}}]}',
}
BAD_REPLIES = [DEEP, "[1]\n", '"x"\n', "{}\n", '{"id": [1], "reply": 2}\n', b"\xff\xfe\x00"]
BAD_TABLES = [DEEP, '{"a": 1}', '["x"]', '[{"claim": 1, "source": ["a"], "quote": null}]',
              '[{"claim": "c1", "source": "../../../../etc/passwd", "quote": "root:x:0:0:root:/root:/bin/bash"}]']


class Hostile(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def folder(self, task, files, name="ada-2026-12-08"):
        out = self.tmp / "results" / task / name
        out.mkdir(parents=True, exist_ok=True)
        for fname, content in files.items():
            data = content if isinstance(content, bytes) else content.encode()
            (out / fname).write_bytes(data)
        return out

    def refused(self, out):
        try:
            problems = commons.check_result(out, ROOT)
        except BaseException as err:     # a crash would stop the intake job for everyone
            self.fail(f"check_result crashed: {type(err).__name__}: {err}")
        self.assertTrue(problems, f"{out} passed but should not")

    def test_bad_ledgers(self):
        for label, text in BAD_LEDGERS.items():
            with self.subTest(label):
                self.refused(self.folder("quote-check-toy", {"ledger.json": text, "table.json": "[]"}, label.replace(" ", "")))

    def test_bad_replies(self):
        for i, text in enumerate(BAD_REPLIES):
            with self.subTest(i):
                self.refused(self.folder("reworded-values-pilot", {
                    "ledger.json": json.dumps(GOOD_LEDGER), "replies.jsonl": text}, f"r{i}"))

    def test_bad_tables(self):
        for i, text in enumerate(BAD_TABLES):
            with self.subTest(i):
                self.refused(self.folder("quote-check-toy", {
                    "ledger.json": json.dumps(GOOD_LEDGER), "table.json": text}, f"t{i}"))

    def test_extra_and_nested_files(self):
        out = self.folder("quote-check-toy", {"ledger.json": json.dumps(GOOD_LEDGER), "table.json": "[]",
                                              ".hidden": "x"})
        self.refused(out)
        (out / ".hidden").unlink()
        (out / "sub").mkdir()
        self.refused(out)

    def test_oversized_file(self):
        self.refused(self.folder("quote-check-toy", {"ledger.json": json.dumps(GOOD_LEDGER),
                                                     "table.json": " " * 300_000}))

    def test_unknown_task(self):
        self.refused(self.folder("no-such-task", {"ledger.json": json.dumps(GOOD_LEDGER)}))

    def test_personal_detail(self):
        self.refused(self.folder("reworded-values-pilot", {"ledger.json": json.dumps(GOOD_LEDGER),
                                                           "replies.jsonl": '{"id": "x", "reply": "/Users/ada"}\n'}))

    def test_intake_ignores_links_out_of_the_branch(self):
        """A branch whose result folder is a link to somewhere else on the checking computer."""
        project = self.tmp / "project"
        shutil.copytree(ROOT / "tasks", project / "tasks")
        outside = self.tmp / "outside" / "ada-2026-12-08"
        outside.mkdir(parents=True)
        (outside / "ledger.json").write_text(json.dumps(GOOD_LEDGER))
        theirs = self.tmp / "theirs" / "results" / "quote-check-toy"
        theirs.mkdir(parents=True)
        (theirs / "ada-2026-12-08").symlink_to(outside, target_is_directory=True)
        (self.tmp / "theirs" / "results" / "quote-check-toy-2").symlink_to(outside.parent, target_is_directory=True)
        accepted, _ = commons.intake(self.tmp / "theirs", "ada", project)
        self.assertEqual(accepted, [])
        self.assertFalse((project / "results").exists())

    def test_choices_junk(self):
        project = self.tmp / "project"
        (project / "site").mkdir(parents=True)
        (project / "site" / "ideas.json").write_text(json.dumps({"ideas": [{"id": "s01"}, {"id": "s02"}]}))
        sent = self.tmp / "theirs" / "choices"
        sent.mkdir(parents=True)
        (sent / "ada-2026-12-08.json").write_text(DEEP)
        (sent / "ada-2026-12-09.json").write_text('{"choices": [1, null, "s01 > s99", "s01 > s02"]}')
        (sent / "bo-2026-12-08.json").write_text('{"choices": ["s01 > s02"]}')
        taken, problems = commons.take_choices(self.tmp / "theirs", "ada", project)
        self.assertEqual(taken, ["choices/ada-2026-12-09.json (1 choices)"])
        self.assertEqual(len(problems), 2)
        rows = [json.loads(line) for line in (project / "choices.jsonl").read_text().splitlines()]
        self.assertEqual([(r["win"], r["lose"]) for r in rows], [("s01", "s02")])


    def test_branch_cannot_claim_hours_were_checked(self):
        led = dict(GOOD_LEDGER, hours_checked="2026-12-08T00:00:00Z")
        out = self.folder("quote-check-toy", {"ledger.json": json.dumps(led), "table.json": "[]"})
        self.assertIn("hours_checked", " ".join(commons.check_result(out, ROOT, from_branch=True)))


class Filing(unittest.TestCase):
    """What intake files in public: no time zone or waking hours, and the canary everywhere."""

    def test_intake_drops_hours_and_adds_canary(self):
        tmp = Path(tempfile.mkdtemp())
        try:
            project = tmp / "project"
            shutil.copytree(ROOT / "tasks", project / "tasks")
            src = ROOT / "results" / "quote-check-toy" / "SkyeNygaard-2026-12-08"
            theirs = tmp / "theirs" / "results" / "quote-check-toy" / "ada-2026-12-08"
            shutil.copytree(src, theirs)
            led = json.loads((src / "ledger.json").read_text())
            for k in ("hours_checked", "canary"):
                led.pop(k, None)
            led["settings"] = dict(led.get("settings") or {}, timezone="America/New_York", awake=["08:00", "23:30"])
            (theirs / "ledger.json").write_text(json.dumps(led))
            table = [{k: v for k, v in row.items() if k != "canary"}
                     for row in json.loads((src / "table.json").read_text())]
            (theirs / "table.json").write_text(json.dumps(table))
            accepted, problems = commons.intake(tmp / "theirs", "ada", project)
            self.assertEqual(accepted, ["quote-check-toy/ada-2026-12-08"], problems)
            filed = project / "results" / "quote-check-toy" / "ada-2026-12-08"
            text = (filed / "ledger.json").read_text()
            self.assertNotIn("America/New_York", text)
            self.assertNotIn("23:30", text)
            self.assertIn("hours_checked", text)
            for f in filed.iterdir():
                self.assertIn(commons.CANARY, f.read_text(), f.name)
            self.assertEqual(commons.check_result(filed, project), [])     # still passes the Checks job
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_every_task_and_result_carries_the_canary(self):
        files = list((ROOT / "tasks").glob("*/*.json*")) + list((ROOT / "results").glob("*/*/*.json*"))
        missing = [str(f.relative_to(ROOT)) for f in files if commons.CANARY not in f.read_text()]
        self.assertEqual(missing, [], "run: python3 tools/commons.py stamp-canary")

    def test_filed_results_hold_no_waking_hours(self):
        for f in (ROOT / "results").glob("*/*/ledger.json"):
            settings = json.loads(f.read_text()).get("settings") or {}
            with self.subTest(str(f)):
                self.assertFalse(set(settings) & set(commons.PRIVATE_SETTINGS))


if __name__ == "__main__":
    unittest.main()


def _ledger(**reading):
    """A watched sitting with one reading, so only the reading itself is judged."""
    first = {"at": "2026-12-08T07:00:00Z", "when": "before",
             "five_hour": {"used": 10, "resets_at": "2026-12-08T09:00:00Z"},
             "weekly": [{"name": "all models", "used": 20, "resets_at": "2026-12-10T05:00:00Z"}]}
    first.update(reading)
    return {"extras_on": False, "model": "m", "watched": True, "readings": [first]}


class ImpossibleReadings(unittest.TestCase):
    """A usage reading that cannot be real is refused, so a made-up record stands out."""

    def test_a_sound_reading_passes(self):
        self.assertEqual(commons.inspect_ledger(_ledger()), [])
        self.assertEqual(commons.inspect_ledger(_ledger(at="2026-12-08T02:00:00-05:00")), [])
        no_window_yet = dict(five_hour={"used": 0, "resets_at": None})      # the pacing rule allows this
        self.assertEqual(commons.inspect_ledger(_ledger(**no_window_yet)), [])

    def test_impossible_readings_are_refused(self):
        cases = {
            "reset already past": dict(five_hour={"used": 10, "resets_at": "2026-12-08T06:00:00Z"}),
            "5-hour reset too far off": dict(five_hour={"used": 10, "resets_at": "2026-12-08T19:00:00Z"}),
            "weekly reset too far off": dict(weekly=[{"name": "w", "used": 1, "resets_at": "2026-12-30T05:00:00Z"}]),
            "negative share": dict(five_hour={"used": -5, "resets_at": "2026-12-08T09:00:00Z"}),
            "share over 100": dict(five_hour={"used": 101, "resets_at": "2026-12-08T09:00:00Z"}),
            "share as text": dict(five_hour={"used": "10", "resets_at": "2026-12-08T09:00:00Z"}),
            "share as true": dict(five_hour={"used": True, "resets_at": "2026-12-08T09:00:00Z"}),
            "time with no zone": dict(at="2026-12-08T07:00:00"),
            "reset with no zone": dict(five_hour={"used": 10, "resets_at": "2026-12-08T09:00:00"}),
            "no window at all": dict(five_hour=None, weekly=[]),
        }
        for label, reading in cases.items():
            with self.subTest(label):
                try:
                    problems = commons.inspect_ledger(_ledger(**reading))
                except Exception:       # check_result turns an exception into a refusal too
                    continue
                self.assertTrue(problems, label)

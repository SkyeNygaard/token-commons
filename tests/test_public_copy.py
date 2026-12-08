"""The scan that keeps main ready to publish (tools/public_copy.py)."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import public_copy as pc  # noqa: E402


class Scan(unittest.TestCase):
    def test_catches(self):
        for line in ["mail me at someone@gmail.com", "/Users/someone/Programming", "C:\\Users\\bob\\x",
                     "token ghp_" + "a" * 36, "github_pat_" + "a" * 50, "sk-ant-" + "b" * 40,
                     "AKIA" + "A" * 16, "-----BEGIN OPENSSH PRIVATE KEY-----", "xoxb-1234567890-abc"] :
            with self.subTest(line):
                self.assertTrue(pc.scan("x.md", line), line)

    def test_allows(self):
        for line in ["41898282+github-actions[bot]@users.noreply.github.com", "t@example.org",
                     "noreply@anthropic.com", "/home/runner/work", "/Users/ada/notes",
                     "plugins/synced/.../node_modules", "account_id 6d3fae7f062e11521ea9b5fc4e035de2"]:
            with self.subTest(line):
                self.assertEqual(pc.scan("x.md", line), [], line)

    def test_links_to_private_notes_become_text(self):
        text = "See the evidence and probe."
        self.assertEqual(pc.rewrite(text, None), "See the evidence and probe.")

    def test_owner_is_replaced(self):
        self.assertEqual(pc.rewrite("github.com/SkyeNygaard/token-commons/issues", "org/tc"),
                         "github.com/org/tc/issues")

    def test_private_folders_are_left_out(self):
        kept = pc.public(["research/a.md", "posts/b.md", "tests/cloud-probe/report.md", "site/index.html"])
        self.assertEqual(kept, ["site/index.html"])

    def test_main_is_ready(self):
        self.assertEqual(pc.main(["--check"]), 0)


if __name__ == "__main__":
    unittest.main()

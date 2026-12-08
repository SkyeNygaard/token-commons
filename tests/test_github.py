"""Paging and retries for the GitHub calls in tools/commons.py, without the network."""
import io
import sys
import unittest
import urllib.error
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
import commons  # noqa: E402


class GitHub(unittest.TestCase):
    def test_pages_until_a_short_page(self):
        pages = {1: list(range(100)), 2: list(range(100, 200)), 3: [200]}
        asked = []
        def fake(path):
            page = int(path.rsplit("page=", 1)[1])
            asked.append(path)
            return pages[page]
        with mock.patch.object(commons, "github", side_effect=fake):
            self.assertEqual(len(commons.github_all("/repos/a/b/forks")), 201)
        self.assertEqual(asked[0], "/repos/a/b/forks?per_page=100&page=1")
        asked.clear()
        with mock.patch.object(commons, "github", side_effect=fake):
            commons.github_all("/x?state=open")
        self.assertEqual(asked[0], "/x?state=open&per_page=100&page=1")

    def test_stops_at_the_page_cap(self):
        with mock.patch.object(commons, "github", return_value=list(range(100))) as g:
            self.assertEqual(len(commons.github_all("/x", pages=3)), 300)
            self.assertEqual(g.call_count, 3)

    def test_retries_server_errors_then_succeeds(self):
        err = urllib.error.HTTPError("u", 502, "bad gateway", {}, io.BytesIO(b""))
        ok = io.BytesIO(b'[1, 2]')
        with mock.patch.dict("os.environ", {"GITHUB_TOKEN": "t"}), \
             mock.patch("urllib.request.urlopen", side_effect=[err, ok]), mock.patch("time.sleep") as nap:
            self.assertEqual(commons.github("/x"), [1, 2])
            self.assertEqual(nap.call_count, 1)

    def test_does_not_retry_not_found(self):
        err = urllib.error.HTTPError("u", 404, "missing", {}, io.BytesIO(b""))
        with mock.patch.dict("os.environ", {"GITHUB_TOKEN": "t"}), \
             mock.patch("urllib.request.urlopen", side_effect=[err]), mock.patch("time.sleep"):
            with self.assertRaises(urllib.error.HTTPError):
                commons.github("/x")


if __name__ == "__main__":
    unittest.main()

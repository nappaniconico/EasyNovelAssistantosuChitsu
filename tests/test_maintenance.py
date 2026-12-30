import hashlib
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch

import requests
import git_controll
from maintenance import kobold
from maintenance.downloads import fetch, model_path


def response(data, status=200, **headers):
    result = MagicMock()
    result.__enter__.return_value = result
    result.status_code = status
    result.headers = {"Content-Length": str(len(data)), "ETag": '"v1"', **headers}
    result.iter_content.return_value = [data]
    return result


class MaintenanceTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / "test.gguf"
        self.url = "https://example.org/test.gguf?download=true"

    @patch("maintenance.downloads.time.sleep")
    @patch("maintenance.downloads.requests.get")
    def test_resume(self, get, sleep):
        def interrupted():
            yield b"GGUF"
            raise requests.ConnectionError("offline")
        first = response(b"GGUF123")
        first.iter_content.return_value = interrupted()
        get.side_effect = [first, response(b"123", 206, **{"Content-Range": "bytes 4-6/7"})]
        fetch(self.url, self.path, b"GGUF")
        self.assertEqual(get.call_args.kwargs["headers"]["Range"], "bytes=4-")
        self.assertEqual(self.path.read_bytes(), b"GGUF123")
        self.assertEqual(model_path(self.url).name, "test.gguf")

    @patch("maintenance.downloads.requests.get")
    def test_bad_content(self, get):
        self.path.write_bytes(b"original")
        for data in (b"<html>", b"GGUFbad"):
            get.return_value = response(data)
            with self.assertRaises(ValueError):
                fetch(self.url, self.path, b"GGUF", digest="0" * 64)
            self.assertEqual(self.path.read_bytes(), b"original")

    @patch("maintenance.downloads.requests.get")
    @patch("maintenance.kobold.latest")
    def test_upgrade(self, latest, get):
        data = b"MZnew" if kobold.os.name == "nt" else b"\x7fELFnew"
        get.return_value = response(data)
        latest.return_value = ("v2", dict(digest="sha256:" + hashlib.sha256(data).hexdigest(),
                                         size=len(data), browser_download_url=self.url))
        self.path.write_bytes(b"old")
        with patch.object(kobold, "TARGET", self.path), patch.object(kobold, "META", self.path.with_suffix(".json")):
            kobold.install()
            self.assertEqual(kobold.installed(), "v2")
            self.assertEqual(self.path.read_bytes(), data)
            if kobold.os.name == "posix":
                self.assertTrue(self.path.stat().st_mode & 0o100)
            self.assertEqual(self.path.with_suffix(".gguf.bak").read_bytes(), b"old")
            kobold.install()
            get.assert_called_once()

    @patch("git_controll.Path.exists", return_value=True)
    @patch("git_controll.git")
    def test_git(self, git, exists):
        git.return_value = " M main.py"
        self.assertIn("未コミット", git_controll.update_enacchi())
        git.assert_called_once()
        git.side_effect = ["", "abc", "", "abc"]
        self.assertIn("更新はありません", git_controll.update_enacchi())
        self.assertEqual(git.call_args_list[-2].args, ("pull", "--ff-only"))

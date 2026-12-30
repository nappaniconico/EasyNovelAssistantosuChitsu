import tempfile
import os
import sys
import unittest
from unittest.mock import Mock
from pathlib import Path
import time

from novel.projects import Projects, blank
from novel.writing import Target, prompt, generate
from backend import KoboldCppBackend


class TestWriting(unittest.TestCase):
    def test_projects(self):
        with tempfile.TemporaryDirectory() as directory:
            repo = Projects(directory)
            first = repo.save(blank())
            second = repo.save(dict(first, title="改稿", chapters=[["章", "原稿"]]))
            self.assertEqual(repo.read(first["id"]), second)
            self.assertEqual(repo.save(second), second)
            self.assertTrue(list(Path(directory).glob("*.bak")))
            with self.assertRaises(ValueError):
                repo.save(first)
            with self.assertRaises(ValueError):
                repo.read("../other")

    def test_prompt_and_rewrite(self):
        settings = dict(blank(), title="題", genre="伝奇", characters="太郎",
                        lore=[["人物", "葵", "あおい", "私"], ["世界", "村", "", "秘境"],
                              ["人物", "別人", "", "不要"]])
        target = Target("a", 0, "🌸あおいが村へ", 1, 4)
        header, before = prompt(settings, target, "短く")
        for value in ["【タイトル】/\n題", "【ジャンル】/\n伝奇", "【登場人物】/\n太郎",
                      "葵：私", "村：秘境", "対象：あおい", "短く"]:
            self.assertIn(value, header)
        self.assertNotIn("別人", header)
        self.assertEqual(before, "🌸")
        self.assertEqual(target.apply("a", 0, target.body, "彼女"), "🌸彼女が村へ")
        with self.assertRaises(ValueError):
            target.apply("a", 0, "変更", "彼女")

    def test_applied_lore(self):
        settings = dict(blank(), lore=[["人物", "葵", "あおい", "私"],
                                       ["世界", "村", "", "秘境", True],
                                       ["人物", "別人", "", "不要", False],
                                       ["世界", "", "", "未入力", True]])
        applied = []
        header, _ = prompt(settings, Target("a", 0, "あおい", 3, 3), applied=applied)
        self.assertEqual(applied, ["人物・葵（一致「あおい」）", "世界・村（常時）"])
        self.assertIn("村：秘境", header)
        self.assertNotIn("不要", header)
        self.assertNotIn("未入力", header)

    @unittest.skipUnless(os.name == "posix", "POSIX sessions")
    def test_linux_processes(self):
        from backend import _launch_server
        backend = object.__new__(KoboldCppBackend)
        for attr, stop in [("_proc", backend.stop), ("comp_proc", backend.stop_aicompesser)]:
            proc = _launch_server([sys.executable, "-c", "import time; time.sleep(30)"])
            setattr(backend, attr, proc)
            try:
                self.assertEqual(os.getpgid(proc.pid), proc.pid)
            finally:
                stop()
            self.assertIsNotNone(proc.poll())
            self.assertIsNone(getattr(backend, attr))

    def test_stream(self):
        backend = object.__new__(KoboldCppBackend)
        backend.temps = Mock(templates={"chatml": "{}"}, temp_name={})
        backend._get_none = Mock(return_value={"result": "test"})
        backend.check_over_tokens = Mock(return_value=-2048)
        for delay in [0, 5.2]:
            def post(path, payload):
                if path.endswith("check"):
                    return {"text": "前回の応答"}
                time.sleep(delay)
                return {"text": "先頭【緊急警報】"}

            backend._post_json = post
            result = list(generate(backend, blank(), Target("a", 0, "前", 1, 1),
                                   "", {"max_new_tokens": 10}, "シンプル", "", None))
            self.assertEqual(result[-1], "先頭【緊急警報】")

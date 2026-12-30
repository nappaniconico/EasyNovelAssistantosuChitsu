import os
import tempfile
from pathlib import Path
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from api import server


class ReactTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        store = patch.object(server, "store", server.Projects(folder.name))
        store.start()
        self.addCleanup(store.stop)
        self.client = TestClient(server.app, base_url="http://127.0.0.1",
                                 headers={"x-editor": "local"})

    def test_portable_only(self):
        self.assertEqual(self.client.get("/api/portable/check").status_code, 404)
        with patch.object(server.portable, "available", return_value=True), patch.object(
                server.portable, "PREFS", server.store.root / "settings-test.json"):
            prefs = {"automatic": True, "preview": False}
            self.assertEqual(self.client.post("/api/portable/settings", json=prefs).json(), prefs)
            self.assertEqual(server.portable.settings(), prefs)
            with patch.object(server.portable, "latest", return_value=None):
                self.assertIsNone(self.client.get("/api/portable/check").json())

    def test_project(self):
        data = self.client.get("/api/init").json()
        p = data["project"]
        text = "本文"
        p["chapters"][0][1] = text
        saved = self.client.post("/api/projects", json=p).json()
        self.assertEqual(saved["revision"], 2)
        self.assertEqual(server.store.read(saved["id"])["chapters"][0][1], text)
        self.assertEqual(self.client.post("/api/projects", json=p).status_code, 409)
        self.assertEqual(self.client.get("/api/init", headers={"x-editor":""}).status_code, 403)
        self.assertEqual(self.client.get("/").status_code, 200)

    def test_script(self):
        rules = {"空": ["青空", "曇天"]}
        converted = self.client.post("/api/script/export", json=rules).json()
        self.assertNotEqual(converted, rules)
        self.assertEqual(self.client.post("/api/script/import", json=converted).json(), rules)

    @unittest.skipUnless(os.name == "posix", "Linux executable permissions")
    def test_unix_engine(self):
        with tempfile.TemporaryDirectory() as folder:
            exe = Path(folder) / "koboldcpp-linux-x64"
            exe.touch(0o600)
            engine = server.Engine(exe=str(exe))
            with self.assertRaisesRegex(ValueError, "実行権限"):
                engine.configure()
            exe.chmod(0o755)
            with patch.object(server.runtime, "config"):
                self.assertEqual(engine.configure(), (str(exe), 5001))

    def test_external(self):
        with patch.object(server, "ensure_model") as download, patch("requests.get") as get:
            get.return_value.json.return_value = {"result": "test"}
            res = self.client.post("/api/runtime/start", json={"exe": ""})
            self.assertEqual(res.status_code, 200)
            download.assert_not_called()

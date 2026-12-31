import hashlib
import json
from pathlib import Path
import tempfile
from unittest import TestCase
from unittest.mock import patch
from zipfile import ZipFile

from maintenance import portable


def release(tag, preview=False):
    return dict(tag_name=tag, prerelease=preview, body="changes", assets=[
        dict(name=f"osuChitsu-{tag}-windows-x64.zip", state="uploaded",
             digest="sha256:"+"1"*64, size=2048)])


class PortableTest(TestCase):
    def test_channels(self):
        items = [release("v0.1.9"), release("v0.1.10"), release("v0.2.0-rc.1", True),
                 dict(release("v9.0.0"), draft=True), dict(release("v2.0.1"), assets=[])]
        self.assertEqual(portable.select(items, "0.1.1", False).tag, "v0.1.10")
        self.assertEqual(portable.select(items, "0.1.1", True).tag, "v0.2.0-rc.1")
        self.assertIsNone(portable.select(items, "0.1.10", False))
        self.assertIsNone(portable.select([release("v0.3.0rc1")], "0.1.1", False))
        items[1]["assets"][0]["digest"] = None
        with self.assertRaises(ValueError):
            portable.select(items, "0.1.1", False)

    def test_zip(self):
        item = portable.select([release("v0.2.0")], "0.1.1", False)
        with tempfile.TemporaryDirectory() as name, patch.object(portable, "fetch") as fetch:
            folder = Path(name)
            with ZipFile(folder / "release.zip", "w") as z:
                z.writestr(item.stem+"/osuChitsu.exe", b"MZsample")
                z.writestr(item.stem+"/projects/work.json", "unwanted")
            digest = portable.stage(item, folder, None)
            self.assertEqual(digest, hashlib.sha256(b"MZsample").hexdigest())
            self.assertFalse((folder / item.stem).exists())
            self.assertEqual(fetch.call_args.kwargs["digest"], "1"*64)
            self.assertEqual(fetch.call_args.args[0],
                             "https://github.com/nappaniconico/EasyNovelAssistantosuChitsu/releases/download/v0.2.0/osuChitsu-v0.2.0-windows-x64.zip")

    def test_changed_release(self):
        with patch.object(portable, "latest", return_value=portable.select(
                [release("v0.2.0")], "0.1.1", False)), patch.object(portable, "stage") as stage:
            with self.assertRaises(ValueError):
                portable.prepare("v0.2.0", "wrong", None)
            stage.assert_not_called()

    def test_catalog(self):
        with tempfile.TemporaryDirectory() as name:
            root = Path(name)
            bundled = root / "package"
            (root / "models").mkdir()
            (bundled / "models").mkdir(parents=True)
            path = root / "models/llm.json"
            source = bundled / "models/llm.json"
            portable.write_json(path, {"custom": 1, "modified": 2, "unchanged": 3})
            portable.write_json(source, {"modified": 1, "unchanged": 3})
            portable.refresh_catalog(bundled, root)
            portable.write_json(source, {"modified": 4, "unchanged": 5, "added": 6})
            portable.refresh_catalog(bundled, root)
            self.assertEqual(json.loads(path.read_text()),
                             {"custom": 1, "modified": 2, "unchanged": 5, "added": 6})

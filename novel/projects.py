import json
from pathlib import Path
from threading import RLock
from uuid import uuid4

_lock = RLock()


def blank():
    return dict(title="", genre="", characters="", background="", additional="",
                free_instr="", lore=[], chapters=[["第1章", ""]], active=0)


class Projects:
    def __init__(self, root="projects"):
        self.root = Path(root)

    def titles(self):
        result = []
        for path in sorted(self.root.glob("*.json"), key=lambda p: -p.stat().st_mtime):
            try:
                result.append((self.read(path.stem)["title"] or "無題", path.stem))
            except (ValueError, KeyError, OSError):
                continue
        return [(f"{name} · {key[:6]}", key) for name, key in result]

    def path(self, key):
        if len(key) != 32 or not all(c in "0123456789abcdef" for c in key):
            raise ValueError("作品IDが不正です")
        return self.root / (key + ".json")

    def read(self, key):
        return json.loads(self.path(key).read_text(encoding="utf8"))

    def save(self, data):
        with _lock:
            self.root.mkdir(parents=True, exist_ok=True)
            key = data.get("id") or uuid4().hex
            path = self.path(key)
            if "id" in data:
                old = self.read(key)
                if old == data:
                    return data
                if old["revision"] != data["revision"]:
                    raise ValueError("別画面で更新されています。本文を退避してから再読み込みしてください")
            record = dict(data, id=key, revision=data.get("revision", 0) + 1)
            temp = path.with_suffix(".tmp")
            temp.write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf8")
            if path.exists():
                backup = path.with_suffix(".bak.tmp")
                backup.write_bytes(path.read_bytes())
                backup.replace(path.with_suffix(".bak"))
            temp.replace(path)
            return record

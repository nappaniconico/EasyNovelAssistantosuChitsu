from dataclasses import dataclass
from random import choice


@dataclass(frozen=True)
class Target:
    project: str
    chapter: int
    body: str
    start: int
    end: int

    def apply(self, project, chapter, body, replacement):
        if (project, chapter, body) != (self.project, self.chapter, self.body):
            raise ValueError("本文または章が変わりました。候補を生成し直してください")
        return body[:self.start] + replacement + body[self.end:]


def prompt(settings, target, instruction="", applied=None):
    instruction = instruction or ""
    people, world = [settings["characters"]], [settings["background"]]
    body = target.body
    context = body + settings["additional"] + instruction
    for row in settings["lore"]:
        kind, name, aliases, description = (list(row) + [""] * 4)[:4]
        if not name or not name.strip():
            continue
        keys = [name, *(aliases or "").replace("、", ",").split(",")]
        always = len(row) > 4 and row[4] is True
        match = next((k.strip() for k in keys if k.strip() and k.strip() in context), None)
        if always or match:
            if applied is not None:
                reason = "常時" if always else f"一致「{match}」"
                applied.append(f"{kind}・{name}（{reason}）")
            entries = people if kind == "人物" else world
            entries.append(f"{name}：{description}")

    task = settings["free_instr"].strip()
    if target.start != target.end:
        selected = body[target.start:target.end]
        after = body[target.end:target.end + 400]
        task += (f"\n次の対象だけを書き直し、置換する文章だけを出力。{instruction}"
                 f"\n対象：{selected}\n後続（出力不要）：{after}\n本文は対象直前まで。")
    fields = [
        ("指示", task or "以下の設定に従って文章の続きを生成せよ"),
        ("タイトル", settings["title"]), ("ジャンル", settings["genre"]),
        ("登場人物", "\n".join(people)), ("舞台背景", "\n".join(world)),
        ("続きのストーリー展開", settings["additional"].strip() or "自由に展開せよ"),
    ]
    header = "".join(f"/【{key}】/\n{value.strip() or '特になし'}\n" for key, value in fields)
    return header + "/【本文】/\n", body[:target.start]


def generate(backend, settings, target, instruction, params, mode, exe, replacements, applied=None):
    header, prefix = prompt(settings, target, instruction, applied)
    last = ""
    for snapshot in backend.generate_polled_stream(
        header + prefix, params, header, prefix, mode, exe, params["max_new_tokens"]
    ):
        last = snapshot
        yield snapshot
    if not last.strip():
        raise ValueError("生成結果が空です")
    if replacements:
        for key, values in replacements.items():
            if key and values:
                last = last.replace(key, choice(values))
        yield last

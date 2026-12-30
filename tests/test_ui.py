import tempfile
import unittest
from unittest.mock import patch
from gradio.state_holder import SessionState
from main import build_ui
from novel.projects import Projects


class EditorTest(unittest.IsolatedAsyncioTestCase):
    async def test_workflow(self):
        with tempfile.TemporaryDirectory() as root, patch("ui.library.Projects", return_value=Projects(root)), patch(
            "backend.KoboldCppBackend.generate_polled_stream", return_value=["候補【一】"]
        ) as model:
            demo = build_ui()
            state = SessionState(demo)
            values = {c: getattr(c, "value", None) for c in demo.blocks.values()}

            async def run(name, index=0):
                fn = [f for f in demo.fns.values() if f.name == name][index]
                inputs = [None if c.stateful else values[c] for c in fn.inputs]
                iterator = None
                while True:
                    result = await demo.process_api(fn, inputs, state=state, iterator=iterator)
                    if iterator is not None and not result["is_generating"]:
                        break
                    for c, val in zip(fn.outputs, result["data"]):
                        if isinstance(val, dict) and val.get("__type__") == "update":
                            val = val.get("value", values[c])
                        if val != "__end__":
                            values[c] = val
                    iterator = result["iterator"]
                    if not result["is_generating"]:
                        break

            def component(label):
                return next(c for c in values if getattr(c, "label", "") == label)

            await run("load")
            body = component("本文")
            values[body] = "原稿"
            values[component("タイトル")] = "作品"
            lore = next(c for c in values if "常時適用" in (getattr(c, "headers", None) or []))
            values[lore]["data"] = [["世界", "村", "", "秘境", True]]
            applied = component("この候補に適用した人物・世界")
            await run("sync")
            await run("stream")
            self.assertIn("村：秘境", model.call_args.args[2])
            self.assertEqual(values[applied], "世界・村（常時）")
            values[lore]["data"][0][4] = False
            self.assertIn("【タイトル】/\n作品", model.call_args.args[2])
            self.assertEqual(values[body], "原稿")
            model.return_value = ["別案"]
            await run("stream")
            self.assertIn("案 2", values[component("生成時の文章")])
            values[component("同じ範囲の候補")] = "0"
            self.assertEqual(values[applied], "なし")
            await run("choose")
            self.assertEqual(values[applied], "世界・村（常時）")
            await run("apply")
            self.assertEqual(values[body], "原稿候補【一】")
            await run("handle", 1)
            self.assertEqual(values[body], "")
            values[component("章")] = "0"
            await run("handle", 3)
            self.assertEqual(values[body], "原稿候補【一】")
            rewrite = [f for f in demo.fns.values() if f.name == "stream"][1]
            values[rewrite.inputs[0]] = "[0,2]"
            await run("stream", 1)
            await run("apply")
            self.assertEqual(values[body], "別案候補【一】")
            await run("on_undo")
            self.assertEqual(values[body], "原稿候補【一】")
            imported = next(f for f in demo.fns.values() if f.name == "import_copy")
            import json
            from pathlib import Path
            old = Path(root, "legacy.txt")
            old.write_text(json.dumps(dict(main="旧作", title="作品名", genre="", characters="",
                background="", add="", inst="", params=dict(temp=.5, top_k=40, top_p=.9, repeat=1, tokens=128),
                koboldcpp=dict(modelname="unknown"), dolist=dict(undo=[], redo=[]))), encoding="utf8")
            result = imported.fn(state[imported.inputs[0]._id], *[
                values[c] if c.get_block_name() != "dataframe" else [["", "", "", ""]]
                for c in imported.inputs[1:-2]], str(old), "")
            self.assertEqual(result[3:5], ("旧作", "作品名"))

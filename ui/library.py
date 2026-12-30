from copy import deepcopy
import time
import gradio as gr
from novel.projects import Projects, blank


def library_panel():
    with gr.Row():
        projects = gr.Dropdown(label="作品", interactive=True, scale=2)
        chapters = gr.Dropdown(label="章", interactive=True)
        name = gr.Textbox(label="章タイトル", value="第1章")
    with gr.Row():
        new = gr.Button("＋ 新しい作品", size="sm")
        add = gr.Button("＋ 章", size="sm")
        save = gr.Button("保存", size="sm")
        status = gr.Markdown("5秒ごとに自動保存")
    return projects, chapters, name, new, add, save, status


def bind_library(demo, panel, fields, body, undo, redo, exit_btn, on_exit,
                 upload, model, params, importer):
    store = Projects()
    projects, chapters, name, new, add, save, status = panel
    state = gr.State(None)
    identity = gr.Textbox(visible=False)
    inputs = [state, identity, name, body, *fields.values()]
    outputs = [state, identity, name, body, *fields.values(), projects, chapters,
               undo, redo, status]
    serial = dict(concurrency_id="library", concurrency_limit=1)

    def render(data):
        active = data["active"]
        names = [(f"{i+1} · {row[0]}", str(i)) for i, row in enumerate(data["chapters"])]
        lore = [row + [False] if len(row) == 4 else row for row in data["lore"]]
        return (data, f"{data['id']}/{active}", *data["chapters"][active],
                *(data[k] if k != "lore" else lore or [["", "", "", "", False]] for k in fields),
                gr.update(choices=store.titles(), value=data["id"]),
                gr.update(choices=names, value=str(active)), [], [], "保存済み")

    def load():
        titles = store.titles()
        return render(store.read(titles[0][1]) if titles else store.save(blank()))

    def persist(current, token, chapter, text, *values):
        if not current or token != f"{current['id']}/{current['active']}":
            raise gr.Error("読み込み完了後に再度お試しください")
        data = deepcopy(current)
        data.update(zip(fields, values))
        data["lore"] = [[str(cell or "") for cell in row[:4]] + ([True] if row[4] is True else []) for row in data["lore"]
                        if any(row)]
        data["chapters"][data["active"]] = [chapter, text]
        if data == current:
            return current
        try:
            return store.save(data)
        except (ValueError, OSError) as exc:
            raise gr.Error(f"保存失敗 {exc}") from exc

    def sync(*args):
        if not args[0]:
            return (gr.skip(),) * 4
        data = persist(*args)
        refresh = data["title"] != args[0]["title"]
        renamed = args[2] != args[0]["chapters"][data["active"]][0]
        choices = render(data)[-5:-3] if refresh or renamed else [gr.skip(), gr.skip()]
        return data, time.strftime("保存済み %H:%M:%S"), *choices

    def switch(action):
        def handle(*args):
            data = deepcopy(persist(*args[:len(inputs)]))
            if action == "new":
                data = store.save(blank())
            elif action == "open":
                data = store.read(args[-1])
            else:
                if action == "add":
                    data["chapters"].append([f"第{len(data['chapters'])+1}章", ""])
                    data["active"] = len(data["chapters"]) - 1
                else:
                    data["active"] = int(args[-1])
                data = store.save(data)
            return render(data)
        return handle

    def import_copy(*args):
        persist(*args[:-2])
        text, *rest = importer(*args[-2:])
        data = blank()
        data.update(zip(fields, rest[:6]))
        data["chapters"][0][1] = text
        result = list(render(store.save(data)))
        result[-3:-1] = rest[-2:]
        return (*result, *rest[6:-2], gr.update(visible="hidden"))

    demo.load(load, outputs=outputs, **serial)
    for event in (gr.Timer(5).tick, save.click):
        event(sync, inputs, [state, status, projects, chapters], show_progress="hidden", **serial)
    new.click(switch("new"), inputs, outputs, **serial)
    add.click(switch("add"), inputs, outputs, **serial)
    projects.input(switch("open"), inputs + [projects], outputs, **serial)
    chapters.input(switch("chapter"), inputs + [chapters], outputs, **serial)
    upload.upload(import_copy, inputs + [upload, model], outputs + params + [upload], **serial)
    exit_btn.click(persist, inputs, state, **serial).success(on_exit, outputs=status)
    return identity

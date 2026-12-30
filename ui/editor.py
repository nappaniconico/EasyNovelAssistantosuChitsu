import json
import gradio as gr
from novel.writing import Target, generate


def editor_panel():
    body = gr.Textbox(label="本文", lines=18, max_lines=32, interactive=True,
                      elem_id="manuscript", placeholder="ここから書き始めてください")
    with gr.Row():
        more = gr.Button("続きを生成", variant="primary")
        undo = gr.Button("採用を戻す")
        redo = gr.Button("やり直す")
        count = gr.Markdown("0 字")
    body.change(lambda text: f"{len(text)} 字", body, count, show_progress="hidden")
    with gr.Row():
        instruction = gr.Textbox(label="書き直しの指示", scale=3,
                                 placeholder="例：会話を残し、情景を詳しく")
        rewrite = gr.Button("選択範囲を書き直す")
    with gr.Row():
        choices = gr.Dropdown(label="同じ範囲の候補", interactive=True)
        discard = gr.Button("候補を破棄")
        adopt = gr.Button("採用", variant="primary")
    preview = gr.Textbox(label="候補 · 編集してから採用できます", lines=5, interactive=True)
    with gr.Accordion("候補一覧を比較", open=False):
        comparison = gr.Textbox(label="生成時の文章", lines=6, interactive=False)
    applied_view = gr.Textbox(label="この候補に適用した人物・世界", interactive=False)
    return body, undo, redo, more, instruction, rewrite, choices, discard, adopt, preview, comparison, applied_view


# JS offsets are UTF-16 code units. Python indexes Unicode code points.
SELECT = """(...args) => {
    const el = document.querySelector('#manuscript textarea');
    const offset = n => Array.from(el.value.slice(0, n)).length;
    args[0] = JSON.stringify([offset(el.selectionStart), offset(el.selectionEnd)]);
    return args;
}"""


def bind_editor(panel, identity, fields, backend, options, undo, redo):
    body, _, _, more, instruction, rewrite, choices, discard, adopt, preview, comparison, applied_view = panel
    history = gr.State((None, []))
    selection = gr.Textbox(visible=False, value="")
    no_selection = gr.Textbox(visible=False, value="")
    outputs = [history, choices, preview, comparison, applied_view]

    def display(target, items, index=-1):
        labels = [(f"{i+1} · {text[:24]}", str(i)) for i, (text, _) in enumerate(items)]
        value = labels[index][1] if labels else None
        listing = "\n\n".join(f"案 {i}\n{text}" for i, (text, _) in enumerate(items, 1))
        return (target, items), gr.update(choices=labels, value=value), items[index][0] if items else "", listing, items[index][1] if items else ""

    def stream(span, token, text, request, previous, *values):
        key, chapter = token.split("/")
        start, end = len(text), len(text)
        if span:
            start, end = json.loads(span)
            if not 0 <= start < end <= len(text):
                raise gr.Error("本文の書き直したい部分を選択してください")
        target = Target(key, int(chapter), text, start, end)
        settings = dict(zip(fields, values))
        temp, k, p, penalty, tokens, mode, exe, replace, rules = values[len(fields):]
        params = dict(temperature=temp, top_k=k, top_p=p, repeat_penalty=penalty,
                      max_new_tokens=tokens)
        items = previous[1] if previous[0] == target else []
        yield display(None, [])
        applied = []
        try:
            for result in generate(backend, settings, target, request if span else "",
                                   params, mode, exe, rules if replace else None, applied):
                yield gr.skip(), gr.skip(), result, gr.skip(), gr.skip()
        except Exception as exc:
            yield display(*previous)
            raise gr.Error(f"生成失敗 {exc}") from exc
        yield display(target, items + [(result, "、".join(applied) or "なし")])

    def choose(previous, index):
        return previous[1][int(index)] if index is not None else ("", "")

    def remove(previous, index):
        target, items = previous
        return display(target, [v for i, v in enumerate(items) if str(i) != index])

    def apply(previous, token, text, candidate, past):
        if not previous[0] or not candidate:
            raise gr.Error("候補を生成してください")
        key, chapter = token.split("/")
        try:
            updated = previous[0].apply(key, int(chapter), text, candidate)
        except ValueError as exc:
            raise gr.Error(str(exc)) from exc
        return updated, (past + [text])[-30:], [], *display(None, [])

    inputs = [selection, identity, body, instruction, history, *fields.values(), *options]
    serial = dict(concurrency_id="generation", concurrency_limit=1)
    more.click(stream, [no_selection, *inputs[1:]], outputs, **serial)
    rewrite.click(stream, inputs, outputs, js=SELECT, **serial)
    choices.input(choose, [history, choices], [preview, applied_view], **serial)
    discard.click(remove, [history, choices], outputs, **serial)
    adopt.click(apply, [history, identity, body, preview, undo], [body, undo, redo, *outputs],
                concurrency_id="library", concurrency_limit=1)

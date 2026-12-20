"""Local listening room. Geometry comes from the rendered samples at 25 Hz."""
import math
import tkinter as tk
from tkinter import ttk
from time import monotonic
from uuid import uuid4

from .language import tr
from .core import POSES
from .comparison import Comparison
from .character import CHARACTERS
from .interference import STRENGTHS as LEVELS

STRENGTHS = {tr(k): v for k, v in LEVELS.items()}


INK = "#292236"
ACCENT = "#913657"
MUTED = "#6C6379"
LIGHT = "#F6EFF4"
PLACES = dict(zip(POSES, ("正面", "正面近く", "正面遠く", "背後", tr('左耳'), tr('右耳'),
                          "左側", "右側", "左隣", "右隣")))
PLACES = {k: tr(v) for k, v in PLACES.items()}
EXAMPLES = {
    tr('内緒話'): ("ここだけの話、実はね、君の分も取ってあるんだ。", ""),
    tr('照れ'): ("えへへ、そんなに褒められると照れちゃうね。", ""),
    tr('喜び'): ("やったね！ 私もすごく嬉しいよ。", ""),
    tr('気遣い'): ("無理しないでね。今日はゆっくり休もう。", ""),
    tr('相づち'): ("うん。", ""),
    tr('続き'): ("うん、私もだよ。", ""),
    tr('左耳へ'): ("うん、そっちに行くね。ここでいいかな。", "左耳に来て"),
    tr('右耳へ'): ("反対側に回るね。今度はこっちだよ。", "背後を回って右耳に来て"),
}


def project(angle, proximity):
    radius = max(34, min(117, 92 - 59*proximity))
    angle = math.radians(angle)
    return 150 + radius*math.sin(angle), 150 - radius*math.cos(angle)


class Studio:
    def __init__(self, app):
        self.app = app
        window = self.window = tk.Toplevel(app.root, bg="white")
        window.title(tr('SASAYAKI   /   定位と試聴'))
        window.resizable(False, False)
        window.protocol("WM_DELETE_WINDOW", self.close)
        self.comparison = Comparison()
        self.selected = app.character.get()
        self.strength = app.cleanup.get()
        self.next_job = None
        self.path = self.playing = None
        self.live = app.relay.server.live_path if app.relay.server else None
        self.frame = None

        def label(parent, text, size=10, color=MUTED, bold=False):
            return tk.Label(parent, bg="white", fg=color, text=text, anchor="w",
                            font=("Yu Gothic UI", size, "bold" if bold else "normal"))

        def button(parent, text, fn, primary=False):
            return tk.Button(parent, text=text, command=fn, bg=ACCENT if primary else LIGHT,
                             fg="white" if primary else ACCENT, relief="flat", borderwidth=0,
                             font=("Yu Gothic UI", 10, "bold"), padx=14, pady=6, cursor="hand2")

        top = tk.Frame(window, bg="white")
        top.pack(fill="x", padx=22, pady=(16, 8))
        label(top, tr('定位と試聴'), 16, INK, True).pack(side="left")
        self.current = label(top, "", 11, ACCENT, True)
        self.current.pack(side="right")
        body = tk.Frame(window, bg="white")
        body.pack(padx=22)
        left = tk.Frame(body, bg="white")
        left.pack(side="left", anchor="n")
        canvas = self.map = tk.Canvas(left, width=300, height=300, bg="#FAF7FA", highlightthickness=0)
        canvas.pack()
        for r in (116, 91, 64, 36):
            canvas.create_oval(150-r, 150-r, 150+r, 150+r, outline="#E8DEE7")
        for coords in [(34, 150, 266, 150), (150, 34, 150, 266)]:
            canvas.create_line(*coords, fill="#E8DEE7", dash=(3, 4))
        for x, y, name in [(150, 16, "正面"), (150, 283, "背後"), (16, 150, tr('左')), (284, 150, tr('右'))]:
            canvas.create_text(x, y, text=tr(name), font=("Yu Gothic UI", 10), fill=MUTED)
        canvas.create_oval(130, 128, 170, 172, fill=INK, outline="")
        for x in (127, 173):
            canvas.create_oval(x-2, 142, x+2, 158, fill=INK, outline="")
        canvas.create_polygon(145, 135, 155, 135, 150, 128, fill="white")
        canvas.create_text(150, 152, text=tr('自分'), fill="white", font=("Yu Gothic UI", 9))
        self.position = label(left, "", 11, INK, True)
        self.position.pack(pady=(7, 0))
        right = tk.Frame(body, bg="white")
        right.pack(side="left", anchor="n", padx=(22, 0))
        line = tk.Frame(right, bg="white")
        line.pack(fill="x")
        label(line, tr('話す台詞'), 11, INK, True).pack(side="left")
        choice = self.example = ttk.Combobox(line, state="readonly", values=tuple(EXAMPLES), width=12)
        choice.pack(side="right")
        choice.bind("<<ComboboxSelected>>", lambda _: self.fill(choice.get()))
        self.text = tk.Text(right, width=37, height=4, wrap="char", font=("Yu Gothic UI", 11),
                            relief="flat", bg="#F7F5F8", fg=INK, padx=10, pady=6, undo=True)
        self.text.pack(fill="x", pady=(6, 10))
        label(right, tr('聞き手の指示  ·  任意、読み上げません')).pack(anchor="w")
        self.request = ttk.Entry(right, width=38)
        self.request.pack(fill="x", pady=(4, 10))
        self.fill(tr('照れ'))
        controls = tk.Frame(right, bg="white")
        controls.pack(fill="x")
        self.listen = button(controls, tr('試聴する'), lambda: app.preview(self), True)
        self.listen.pack(side="left")
        button(controls, tr('停止'), app.silence).pack(side="left", padx=6)
        self.restart = button(controls, tr('正面からやり直す'), self.reset)
        self.restart.pack(side="right")
        label(right, tr('次の台詞に位置と感情を引き継ぎます。')).pack(anchor="w", pady=(10, 0))
        examples = tk.Frame(right, bg="white")
        examples.pack(fill="x", pady=6)
        self.actions = []
        for title, items in ((tr('感情の持続'), (tr('照れ'), tr('相づち'), tr('続き'))),
                             (tr('耳元と背後'), (tr('内緒話'), tr('相づち'), tr('右耳へ')))):
            b = button(examples, title, lambda seq=items: self.series(seq))
            b.pack(side="left", padx=(0, 6))
            self.actions.append(b)

        panel = tk.Frame(window, bg=LIGHT, padx=14, pady=10)
        panel.pack(fill="x", padx=22, pady=(10, 0))
        first = tk.Frame(panel, bg=LIGHT)
        first.pack(fill="x")
        tk.Label(first, text=tr('同じ原音で比較'), bg=LIGHT, fg=INK,
                 font=("Yu Gothic UI", 11, "bold")).pack(side="left", padx=(0, 8))
        self.options = {}
        def option(parent, name, fn):
            b = button(parent, name, fn)
            b.configure(bg="white", padx=8, pady=4)
            b.pack(side="left", padx=3, expand=True, fill="x")
            self.actions.append(b)
            self.options[name] = b
        option(first, tr('原音'), lambda: self.compare(raw=True))
        for key in STRENGTHS:
            option(first, tr('補正') + key, lambda k=key: self.compare(strength=k))
        option(first, tr('作り直す'), self.renew)
        second = tk.Frame(panel, bg=LIGHT)
        second.pack(fill="x", pady=(7, 0))
        for name in CHARACTERS:
            option(second, name, lambda n=name: self.compare(character=n))
        self.result = tk.Label(panel, bg=LIGHT, fg=MUTED, anchor="w",
                               font=("Yu Gothic UI", 10), justify="left")
        self.result.pack(fill="x", pady=(6, 0))
        self.result.configure(text=tr('上の台詞を正面から比較します。中継の設定や会話の続きには影響しません。'))
        self.info = label(window, "", 10, ACCENT, True)
        self.info.configure(wraplength=630)
        self.info.pack(fill="x", padx=22, pady=(12, 2))
        self.note = label(window, tr('試聴は小さめの音量です。会話中の位置には影響しません。'))
        self.note.configure(wraplength=630)
        self.note.pack(fill="x", padx=22, pady=(0, 16))
        self.reset()
        self.poll()

    def series(self, names):
        if self.app.busy or not self.app.relay.server:
            return
        self.reset()
        self.advance(names)

    def advance(self, names):
        self.next_job = None
        self.fill(names[0])
        self.app.preview(self, sequence=names[1:])

    def schedule(self, remaining, seconds):
        if remaining:
            self.next_job = self.window.after(int(seconds*1000)+330, self.advance, remaining)

    def renew(self):
        if not self.app.busy:
            self.comparison.clear()
            self.compare()

    def compare(self, *, character=None, strength=None, raw=False):
        app = self.app
        server = app.relay.server
        if app.busy or not server:
            return
        app.silence()
        app.cancel_preview = False
        self.selected = character or self.selected
        self.strength = strength or self.strength
        line = self.text.get("1.0", "end-1c")
        request = self.request.get()
        def done(result):
            if app.studio is not self or app.cancel_preview:
                return
            wav, path, quality, synthesis, render = result
            app.play_buffer(wav)
            if path:
                self.show(path, True)
            else:
                self.map.delete("marker")
                self.map.delete("route")
                self.position.configure(text=tr('原音   ·   定位処理なし'))
            for name, b in self.options.items():
                on = name == tr('原音') if raw else name in (self.selected, tr('補正')+self.strength)
                b.configure(bg=ACCENT if on else "white", fg="white" if on else ACCENT)
            source = tr('原音を再利用') if synthesis is None else tr('合成 {0:.0f} ms').format(synthesis)
            target = tr('原音') if raw else tr('{0} ・ 補正{1} ・ 処理 {2:.1f} ms').format(self.selected, self.strength, render)
            if quality and quality.get("interior"):
                target += tr(' ・ 高音抑制 {0}件').format(quality['interior'])
            self.result.configure(text=f"{target}    /    {source}")
            app.note(tr('比較再生中です。別のボタンを押すと同じ台詞を最初から再生します。'))

        app.run(lambda: self.comparison.prepare(server, line, request, self.selected,
                                                 STRENGTHS[self.strength], raw=raw), done)
        app.note(tr('比較音声を準備しています…'))

    def fill(self, name):
        text, request = EXAMPLES[name]
        self.example.set(name)
        self.text.delete("1.0", "end")
        self.text.insert("1.0", text)
        self.request.delete(0, "end")
        self.request.insert(0, request)

    def reset(self):
        if self.app.busy:
            return
        self.app.silence()
        self.comparison.clear()
        self.selected = self.app.character.get()
        self.strength = self.app.cleanup.get()
        for button in self.options.values():
            button.configure(bg="white", fg=ACCENT)
        self.session = uuid4().hex
        self.turn = 0
        self.path = None
        self.map.delete("route")
        self.dot(project(0, 0))
        self.position.configure(text=tr('試聴開始位置   ·   正面'))

    def dot(self, xy):
        self.map.delete("marker")
        x, y = xy
        for r, color in [(11, "#F2C8DB"), (7, ACCENT)]:
            self.map.create_oval(x-r, y-r, x+r, y+r, fill=color, outline="white", tags="marker")

    def show(self, path, trial):
        self.stop()
        self.path = path
        self.map.delete("route")
        points = [project(*p) for p in path["points"]]
        if len(points) > 1:
            self.map.create_line(*points, width=2, fill="#D996B6", tags="route")
        self.playing = monotonic()
        self.points = points
        self.source = tr('試聴') if trial else tr('中継の目安')
        self.tick()

    def tick(self):
        elapsed = monotonic() - self.playing
        path = self.path
        end = PLACES[path["end"]]
        done = elapsed >= path["seconds"]
        pos = PLACES[path["start"]]
        label = end if done or pos == end else pos + " → " + end
        self.position.configure(text=tr('{0}   ·   {1}    {2:.1f} 秒').format(self.source, label, min(elapsed, path['seconds'])))
        self.dot(self.points[min(int(elapsed*25), len(self.points)-1)])
        if done:
            self.frame = self.playing = None
        else:
            self.frame = self.window.after(40, self.tick)

    def stop(self):
        if self.next_job is not None:
            self.window.after_cancel(self.next_job)
            self.next_job = None
        if self.frame is not None:
            self.window.after_cancel(self.frame)
            self.frame = self.playing = None
            self.position.configure(text=tr('停止   ·   ') + PLACES[self.path["end"]])

    def refresh_actions(self):
        active = self.app.relay.server is not None and not self.app.busy
        for b in self.actions:
            b.configure(state="normal" if active else "disabled")
        self.listen.configure(state="normal" if active else "disabled",
                              text=tr('次を試聴') if self.turn else tr('試聴する'))
        self.restart.configure(state="disabled" if self.app.busy else "normal")

    def poll(self):
        self.refresh_actions()
        server = self.app.relay.server
        self.current.configure(text=tr('中継停止中'))
        if server:
            acting, motion, character, cleanup = server.settings()
            self.current.configure(text=f"{'Emotion' if acting else 'Standard'}   /   {character}   /   {motion}   /   {cleanup}")
            path = server.live_path
            if path is not self.live:
                self.live = path
                if path and self.playing is None and not self.app.busy:
                    self.show(path, False)
        self.info.configure(text=self.app.delivery.cget("text") + "    " + self.app.quality.cget("text"))
        self.window.after(180, self.poll)

    def close(self):
        self.app.silence()
        self.comparison.clear()
        self.app.studio = None
        self.window.destroy()

"""Local listening room. Geometry comes from the rendered samples at 25 Hz."""
import math
import tkinter as tk
from tkinter import ttk
from time import monotonic
from uuid import uuid4

from .core import POSES


INK = "#292236"
ACCENT = "#913657"
MUTED = "#6C6379"
LIGHT = "#F6EFF4"
PLACES = dict(zip(POSES, ("正面", "正面近く", "正面遠く", "背後", "左耳", "右耳",
                          "左側", "右側", "左隣", "右隣")))
EXAMPLES = {
    "内緒話": ("ここだけの話、実はね、君の分も取ってあるんだ。", ""),
    "照れ": ("えへへ、そんなに褒められると照れちゃうね。", ""),
    "喜び": ("やったね！ 私もすごく嬉しいよ。", ""),
    "気遣い": ("無理しないでね。今日はゆっくり休もう。", ""),
    "相づち": ("うん。", ""),
    "続き": ("うん、私もだよ。", ""),
    "左耳へ": ("うん、そっちに行くね。ここでいいかな。", "左耳に来て"),
    "右耳へ": ("反対側に回るね。今度はこっちだよ。", "背後を回って右耳に来て"),
}


def project(angle, proximity):
    radius = max(34, min(117, 92 - 59*proximity))
    angle = math.radians(angle)
    return 150 + radius*math.sin(angle), 150 - radius*math.cos(angle)


class Studio:
    def __init__(self, app):
        self.app = app
        window = self.window = tk.Toplevel(app.root, bg="white")
        window.title("SASAYAKI   /   定位と試聴")
        window.resizable(False, False)
        window.protocol("WM_DELETE_WINDOW", self.close)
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
        label(top, "定位と試聴", 16, INK, True).pack(side="left")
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
        for x, y, name in [(150, 16, "正面"), (150, 283, "背後"), (16, 150, "左"), (284, 150, "右")]:
            canvas.create_text(x, y, text=name, font=("Yu Gothic UI", 10), fill=MUTED)
        canvas.create_oval(130, 128, 170, 172, fill=INK, outline="")
        for x in (127, 173):
            canvas.create_oval(x-2, 142, x+2, 158, fill=INK, outline="")
        canvas.create_polygon(145, 135, 155, 135, 150, 128, fill="white")
        canvas.create_text(150, 152, text="自分", fill="white", font=("Yu Gothic UI", 9))
        self.position = label(left, "", 11, INK, True)
        self.position.pack(pady=(7, 0))
        right = tk.Frame(body, bg="white")
        right.pack(side="left", anchor="n", padx=(22, 0))
        line = tk.Frame(right, bg="white")
        line.pack(fill="x")
        label(line, "話す台詞", 11, INK, True).pack(side="left")
        choice = self.example = ttk.Combobox(line, state="readonly", values=tuple(EXAMPLES), width=12)
        choice.pack(side="right")
        choice.bind("<<ComboboxSelected>>", lambda _: self.fill(choice.get()))
        self.text = tk.Text(right, width=37, height=4, wrap="char", font=("Yu Gothic UI", 11),
                            relief="flat", bg="#F7F5F8", fg=INK, padx=10, pady=6, undo=True)
        self.text.pack(fill="x", pady=(6, 10))
        label(right, "聞き手の指示  ·  任意、読み上げません").pack(anchor="w")
        self.request = ttk.Entry(right, width=38)
        self.request.pack(fill="x", pady=(4, 10))
        self.fill("照れ")
        controls = tk.Frame(right, bg="white")
        controls.pack(fill="x")
        self.listen = button(controls, "試聴する", lambda: app.preview(self), True)
        self.listen.pack(side="left")
        button(controls, "停止", app.silence).pack(side="left", padx=6)
        self.restart = button(controls, "正面からやり直す", self.reset)
        self.restart.pack(side="right")
        label(right, "次の台詞に位置と感情を引き継ぎます。").pack(anchor="w", pady=(10, 0))
        label(right, "例  「照れ」 → 「相づち」 → 「続き」").pack(anchor="w")
        self.info = label(window, "", 10, ACCENT, True)
        self.info.pack(fill="x", padx=22, pady=(12, 2))
        self.note = label(window, "試聴は小さめの音量です。会話中の位置には影響しません。")
        self.note.pack(fill="x", padx=22, pady=(0, 16))
        self.reset()
        self.poll()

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
        self.session = uuid4().hex
        self.turn = 0
        self.path = None
        self.map.delete("route")
        self.dot(project(0, 0))
        self.position.configure(text="試聴開始位置   ·   正面")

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
        self.source = "試聴" if trial else "中継の目安"
        self.tick()

    def tick(self):
        elapsed = monotonic() - self.playing
        path = self.path
        end = PLACES[path["end"]]
        done = elapsed >= path["seconds"]
        pos = PLACES[path["start"]]
        label = end if done or pos == end else pos + " → " + end
        self.position.configure(text=f"{self.source}   ·   {label}    {min(elapsed, path['seconds']):.1f} 秒")
        self.dot(self.points[min(int(elapsed*25), len(self.points)-1)])
        if done:
            self.frame = self.playing = None
        else:
            self.frame = self.window.after(40, self.tick)

    def stop(self):
        if self.frame is not None:
            self.window.after_cancel(self.frame)
            self.frame = self.playing = None
            self.position.configure(text="停止   ·   " + PLACES[self.path["end"]])

    def poll(self):
        server = self.app.relay.server
        active = server is not None and not self.app.busy
        self.listen.configure(state="normal" if active else "disabled",
                              text="次を試聴" if self.turn else "試聴する")
        self.restart.configure(state="disabled" if self.app.busy else "normal")
        self.current.configure(text="中継停止中")
        if server:
            acting, motion, character = server.settings()
            self.current.configure(text=f"{'Emotion' if acting else 'Standard'}   /   {character}   /   {motion}")
            path = server.live_path
            if path is not self.live:
                self.live = path
                if path and self.playing is None and not self.app.busy:
                    self.show(path, False)
        self.info.configure(text=self.app.delivery.cget("text") + "    " + self.app.quality.cget("text"))
        self.window.after(180, self.poll)

    def close(self):
        self.app.silence()
        self.app.studio = None
        self.window.destroy()

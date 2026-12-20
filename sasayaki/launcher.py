"""SASAYAKI portable launcher. No admin rights or system audio changes."""
from dataclasses import replace
import ctypes
import os
from pathlib import Path
from queue import Queue
import sys
from threading import Thread
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from uuid import uuid4
from .character import CHARACTERS
from .interference import STRENGTHS
from .studio import Studio
from .desktop import read_preset, save_preset, Profile, Relay, discover, link, read_config, restore

BG = "#F6F5F8"
INK = "#201F31"
MUTED = "#635F73"
ACCENT = "#8A3459"
MOVES = {"標準": "normal", "控えめ": "subtle", "積極的": "active", "オフ": "off"}


class App:
    def __init__(self, root, state, auto=True):
        self.root = root
        self.state = state
        self.saved = Profile.load(state)
        self.relay = Relay()
        self.studio = None
        self.cancel_preview = False
        self.busy = False
        root.title("SASAYAKI 0.9.3  •  立体音響")
        root.configure(bg=BG)
        root.resizable(False, False)
        root.protocol("WM_DELETE_WINDOW", self.close)
        style = ttk.Style()
        style.theme_use("clam")
        style.configure(".", font=("Yu Gothic UI", 10), foreground=INK)
        style.configure("TEntry", fieldbackground="white", padding=6)
        style.configure("TCombobox", padding=5, arrowsize=14)
        style.map("TCombobox", fieldbackground=[("readonly", "white")])
        header = tk.Frame(root, bg=BG)
        header.pack(fill="x", padx=24, pady=(10, 6))
        wave = tk.Canvas(header, width=40, height=40, bg=BG, highlightthickness=0)
        wave.pack(side="left")
        for i, height in enumerate([4, 10, 16, 7, 12, 5]):
            wave.create_line(4+i*6, 20-height, 4+i*6, 20+height,
                             fill=ACCENT, width=3, capstyle="round")
        tk.Label(header, text="SASAYAKI", font=("Segoe UI", 18, "bold"),
                 bg=BG, fg=INK).pack(side="left", padx=8)
        self.badge = tk.Label(header, bg="#E8E5EF", fg=MUTED, padx=12, pady=4,
                              font=("Yu Gothic UI", 10, "bold"))
        self.badge.pack(side="right")
        self.buttons = []
        menu = tk.Menu(root)
        presets = tk.Menu(menu, tearoff=False)
        presets.add_command(label="演出設定を保存…", command=lambda: self.preset_file(True))
        presets.add_command(label="演出設定を読み込む…", command=lambda: self.preset_file(False))
        menu.add_cascade(label="プリセット", menu=presets)
        root.configure(menu=menu)

        def panel(title):
            f = tk.Frame(root, bg="white", padx=17, pady=8)
            f.pack(fill="x", padx=24, pady=(0, 10))
            label(f, title, bold=True).pack(anchor="w")
            return f

        def label(frame, text, bold=False):
            return tk.Label(frame, text=text, bg="white", fg=INK if bold else MUTED,
                            font=("Yu Gothic UI", 11 if bold else 10, "bold" if bold else "normal"))

        def button(frame, text, command, primary=False):
            b = tk.Button(frame, text=text, relief="flat", borderwidth=0, cursor="hand2",
                          font=("Yu Gothic UI", 10, "bold"), command=command,
                          bg=ACCENT if primary else "#F1ECF2", fg="white" if primary else ACCENT,
                          activebackground="#EAD4E0", padx=12, pady=5)
            self.buttons.append(b)
            return b

        self.url = tk.StringVar(value=self.saved.original)
        self.port = tk.StringVar(value=str(self.saved.port))
        self.cleanup = tk.StringVar(value=next(k for k,v in STRENGTHS.items() if v == self.saved.cleanup))
        self.character = tk.StringVar(value=self.saved.character)
        self.mode = tk.StringVar(value=self.saved.mode)
        self.motion = tk.StringVar(value=next(k for k,v in MOVES.items() if v == self.saved.motion))
        first = panel("1    今の音声合成先")
        label(first, "Irodori を起動し、会話アプリにある元の URL と同じか確認してください。").pack(anchor="w")
        row = tk.Frame(first, bg="white")
        row.pack(fill="x", pady=(5, 10))
        self.original = ttk.Entry(row, textvariable=self.url, width=50, font=("Segoe UI", 11))
        self.original.pack(side="left", fill="x", expand=True)
        button(row, "自動診断", self.check).pack(side="right", padx=(10, 0))
        row = tk.Frame(first, bg="white")
        row.pack(fill="x")
        label(row, "声").pack(side="left")
        for title, var, items, width in [("", self.mode, ("Standard", "Emotion"), 11),
                                         ("動き", self.motion, tuple(MOVES), 8)]:
            if title:
                label(row, title).pack(side="left", padx=(14, 0))
            ttk.Combobox(row, values=items, width=width, textvariable=var,
                         state="readonly").pack(side="left", padx=(6, 0))
        label(row, "中継ポート").pack(side="left", padx=(14, 6))
        self.port_box = ttk.Entry(row, width=6, textvariable=self.port)
        self.port_box.pack(side="left")
        row = tk.Frame(first, bg="white")
        row.pack(fill="x", pady=(7, 0))
        label(row, "性格").pack(side="left")
        ttk.Combobox(row, textvariable=self.character, values=CHARACTERS, width=11,
                     state="readonly").pack(side="left", padx=(6, 10))
        ttk.Combobox(row, values=tuple(STRENGTHS), width=6, textvariable=self.cleanup,
                     state="readonly").pack(side="right")
        label(row, "異音補正").pack(side="right", padx=(6, 4))
        self.hint = label(row, "")
        self.hint.pack(side="left")
        self.character.trace_add("write", self.describe)
        self.describe()
        self.start = button(first, "診断して開始", lambda: self.check(True), True)
        self.start.pack(fill="x", pady=(12, 0))
        second = panel("2    会話アプリとつなぐ")
        label(second, "開始後、下の URL を会話アプリの音声合成先に貼り付けます。").pack(anchor="w")
        row = tk.Frame(second, bg="white")
        row.pack(fill="x", pady=(5, 8))
        self.target = tk.StringVar()
        ttk.Entry(row, textvariable=self.target, state="readonly", width=44,
                  font=("Segoe UI", 11)).pack(side="left", fill="x", expand=True)
        self.copy = button(row, "URL をコピー", lambda: self.copy_url(self.saved.proxy))
        self.copy.pack(side="right", padx=(10, 0))
        row = tk.Frame(second, bg="white")
        row.pack(fill="x")
        self.connect = button(row, "設定 JSON で連携…", self.attach)
        self.connect.pack(side="left")
        self.undo = button(row, "元の接続先に戻す…", self.reset)
        self.undo.pack(side="right")
        third = panel("3    試聴  ·  Irodori の既定の声")
        row = tk.Frame(third, bg="white")
        row.pack(fill="x", pady=4)
        self.preset = tk.StringVar(value="内緒話")
        ttk.Combobox(row, textvariable=self.preset, values=("左耳", "右耳", "内緒話"),
                     width=10, state="readonly").pack(side="left")
        self.listen = button(row, "試聴", self.preview, True)
        self.listen.pack(side="left", padx=8)
        button(row, "停止", self.silence).pack(side="left")
        self.room = button(row, "自由入力と定位図", self.open_studio)
        self.room.pack(side="right")
        self.delivery = label(third, "")
        self.delivery.pack(anchor="w")
        self.quality = label(third, "")
        self.quality.pack(anchor="w")
        self.timing = label(third, "")
        self.timing.pack(anchor="w")
        self.sound = None
        self.monitor()
        self.status = tk.Label(root, bg=BG, fg=MUTED, font=("Yu Gothic UI", 10),
                               justify="left", anchor="nw", height=3, width=65, wraplength=560)
        self.status.pack(fill="x", padx=24, pady=(0, 8))
        self.refresh()
        if auto:
            root.after(80, self.initial)

    def performance(self):
        return dict(character=self.character.get(), mode=self.mode.get(),
                    motion=MOVES[self.motion.get()], cleanup=STRENGTHS[self.cleanup.get()])

    def preset_file(self, save):
        chooser = filedialog.asksaveasfilename if save else filedialog.askopenfilename
        name = chooser(title="演出プリセット", defaultextension=".sasayaki",
                       filetypes=[("SASAYAKI", "*.sasayaki")])
        if not name:
            return
        try:
            path = Path(name)
            if path.suffix.lower() != ".sasayaki":
                raise ValueError("拡張子 .sasayaki のファイルを指定してください。")
            if save:
                save_preset(path, Profile(**self.performance()))
                self.note("演出設定だけを保存しました。接続情報・音声は含みません。")
            else:
                preset = read_preset(path)
                self.mode.set(preset.mode)
                self.character.set(preset.character)
                self.motion.set(next(k for k,v in MOVES.items() if v == preset.motion))
                self.cleanup.set(next(k for k,v in STRENGTHS.items() if v == preset.cleanup))
                self.note("演出設定を読み込みました。内容を確認して開始または適用してください。")
        except Exception as exc:
            self.note(str(exc), True)

    def describe(self, *_):
        self.hint.configure(text={"Natural": "自然な寄り引き",
                                  "Shy": "照れると少し大きく身を引く",
                                  "Cheerful": "喜ぶと弾むように身を乗り出す",
                                  "Gentle": "気遣うときにゆっくり寄る",
                                  "Intimate": "深めに身を寄せる"}[self.character.get()])

    def open_studio(self):
        if self.studio is None:
            self.studio = Studio(self)
        self.studio.window.lift()

    def monitor(self):
        server = self.relay.server
        labels = {"waiting": "合成待ち", "standard": "Standard · 声の変更なし",
                  "caller": "会話アプリの演技指示を優先", "neutral": "Emotion · 演技指示なし",
                  "approach": "Emotion · 話し声から囁きへ", "whisper": "Emotion · 耳元の囁き",
                  "soft": "Emotion · 柔らかな小声", "emotion": "Emotion · 感情表現",
                  "carry": "Emotion · 前の感情の余韻"}
        self.delivery.configure(text="直近の合成指示    " + (labels[server.last_delivery] if server else "中継停止中"))
        q = server.last_quality if server else None
        parts = []
        if q:
            if q["whisper"] != "off":
                parts.append({"breathy": "囁きの特徴あり", "voiced": "声の響きが強め",
                              "uncertain": "囁き判定保留"}[q["whisper"]])
            if q.get("interior"):
                parts.append(f'途中の高音を抑制 {q["interior"]}件')
            for edge, name in (("head", "冒頭"), ("tail", "語尾")):
                if q[edge] != "clean":
                    parts.append(name + ("の孤立音を抑制" if q[edge] in ("isolated", "tone") else "をフェード"))
            if q["gain_db"]:
                parts.append(f'{q["gain_db"]:.1f} dB')
        self.quality.configure(text="音声チェック    " + ("  /  ".join(parts) or ("補正なし" if q else "—")))
        timing = server.timing if server else None
        self.timing.configure(text=(f"直近の中継    音声合成 {timing['tts']:.1f} ms    音響 {timing['sasayaki']:.1f} ms"
                                    if timing else "直近の中継    —"))
        self.root.after(400, self.monitor)

    def silence(self):
        self.cancel_preview = True
        if self.studio:
            self.studio.stop()
        if self.sound is not None:
            ctypes.windll.winmm.PlaySoundW(None, None, 0)
            self.sound = None

    def play_buffer(self, wav):
        self.sound = ctypes.create_string_buffer(wav)
        if not ctypes.windll.winmm.PlaySoundW(ctypes.cast(self.sound, ctypes.c_void_p), None, 7):
            self.sound = None
            raise ValueError("再生できません。Windows の音声出力を確認してください。")

    def preview(self, room=None, sequence=()):
        if self.busy or not self.relay.server:
            return
        if self.relay.server.settings() != (self.mode.get() == "Emotion", MOVES[self.motion.get()],
                                            self.character.get(), STRENGTHS[self.cleanup.get()]):
            self.note("先に「設定を適用」を押してください。")
            return
        self.silence()
        self.cancel_preview = False
        preset = self.preset.get()
        options = {}
        if room:
            preset = "自由入力"
            options = dict(text=room.text.get("1.0", "end-1c"), request=room.request.get(),
                           session=room.session)
        elif self.studio:
            options = dict(session="quick-" + uuid4().hex)

        def play(wav):
            if self.cancel_preview or (room and room is not self.studio):
                self.note("試聴を停止しました。")
                return
            self.play_buffer(wav)
            if room:
                room.turn += 1
            if self.studio and options:
                scene = self.relay.server.previews.get(options["session"])
                if scene:
                    self.studio.show(scene.last_path, True)
                    if room:
                        room.schedule(sequence, scene.last_path["seconds"])
            self.note(preset + " の試聴を開始しました。会話中の位置や感情には影響しません。")

        self.run(lambda: self.relay.preview(preset, **options), play)
        self.note("試聴音声を合成しています…")

    def initial(self):
        if self.saved.enabled:
            self.check(True)
        elif self.state.exists():
            self.check()
        else:
            self.run(discover, self.found)

    def found(self, ports):
        if len(ports) == 1:
            self.url.set(f"http://127.0.0.1:{ports[0]}/v1/audio/speech")
            self.check()
        elif ports:
            self.note("Irodori が複数あります。会話アプリで使用中の元の URL を入力してください。")
        else:
            self.note("Irodori が見つかりません。起動後、元の URL を入力して自動診断してください。", True)

    def note(self, text, error=False):
        self.status.configure(text=text, fg=ACCENT if error else MUTED)
        if self.studio:
            self.studio.note.configure(text=text.splitlines()[0][:60])

    def refresh(self):
        if self.studio:
            self.studio.refresh_actions()
        active = self.relay.server is not None
        self.badge.configure(text="接続中" if active else "停止中",
                             bg="#DCF3E8" if active else "#E8E5EF", fg="#196451" if active else MUTED)
        for b in self.buttons:
            b.configure(state="disabled" if self.busy else "normal")
        for field in (self.original, self.port_box):
            field.configure(state="readonly" if self.saved.enabled or self.busy else "normal")
        self.start.configure(text="設定を適用" if active else "診断して開始")
        self.target.set(self.saved.proxy if self.saved.enabled else "")
        if not active or self.saved.config:
            self.connect.configure(state="disabled")
        if not active:
            self.room.configure(state="disabled")
            self.listen.configure(state="disabled")
            self.copy.configure(state="disabled")
        if not self.saved.enabled:
            self.undo.configure(state="disabled")

    def run(self, work, done):
        self.busy = True
        self.refresh()
        self.note("音声サーバーと立体音響を確認しています…")
        queue = Queue()

        def worker():
            try:
                queue.put(work())
            except Exception as exc:
                queue.put(exc)

        def finish():
            if queue.empty():
                self.root.after(60, finish)
                return
            result = queue.get()
            self.busy = False
            self.refresh()
            try:
                if isinstance(result, Exception):
                    raise result
                done(result)
            except Exception as exc:
                self.note(str(exc), True)
            self.refresh()

        Thread(target=worker, daemon=True).start()
        finish()

    def check(self, start=False):
        try:
            if not self.port.get().isdigit():
                raise ValueError("中継ポートを数字で入力してください。")
            p = replace(self.saved, original=self.url.get().strip(), port=int(self.port.get()),
                        **self.performance())
        except ValueError as exc:
            self.note(str(exc), True)
            return

        def done(names):
            if start:
                if not any("irodori" in name.lower() for name in names):
                    if not messagebox.askyesno("音声合成先の確認", "Irodori を確認できません。指定したサーバーは WAV 対応の音声合成専用ですか？"):
                        self.note("接続先を確認してください。")
                        return
                old = self.relay.server
                before = old.settings() if old else None
                self.relay.start(p)
                try:
                    enabled = replace(p, enabled=True)
                    enabled.save(self.state)
                except Exception:
                    if old:
                        old.configure(dict(mode="Emotion" if before[0] else "Standard", motion=before[1], character=before[2], cleanup=before[3]))
                    else:
                        self.relay.stop()
                    raise
                self.saved = enabled
            self.note("モデル  " + names[0][:44] + "\n音響テスト OK  /  48 kHz ステレオ  /  中継ポート OK\n" +
                      ("中継中です。この画面を開いたままお使いください。" if self.relay.server else "元の URL を確認して「診断して開始」を押してください。"))

        self.run(lambda: self.relay.diagnose(p), done)

    def copy_url(self, value):
        self.root.clipboard_clear()
        self.root.clipboard_append(value)
        self.note("コピーしました。会話アプリの音声合成先に貼り付けてください。")

    def attach(self):
        filename = filedialog.askopenfilename(title="会話アプリを閉じて音声設定を選択", filetypes=[("JSON", "*.json")])
        if not filename:
            return
        try:
            path = Path(filename)
            old = read_config(path)[2]
            if old != self.saved.original:
                raise ValueError("ファイルの URL が元の音声合成先と一致しません。変更していません。")
            if messagebox.askyesno("音声合成先だけを変更", f"会話アプリを閉じてください。\n{path}\n\n{old}\n↓\n{self.saved.proxy}\n\n元の URL を控えて変更しますか？"):
                self.saved = link(self.saved, path, self.state)
                self.refresh()
                self.note("設定しました。会話アプリを開き直してください。")
        except Exception as exc:
            self.note(str(exc), True)

    def reset(self):
        p = self.saved
        if p.config:
            prompt = f"会話アプリを閉じてください。\n{p.config}\n\n音声合成先を {p.original} に戻して中継を停止しますか？"
        else:
            self.copy_url(p.original)
            prompt = (f"元の URL をコピーしました。\n\n{p.original}\n\n会話アプリの音声合成先に貼り付けて保存してください。"
                      "\n戻し終わったら「はい」で中継を停止します。")
        if not messagebox.askyesno("元の接続先に戻す", prompt):
            return
        try:
            self.saved = restore(p, self.state)
        except Exception as exc:
            self.note(str(exc), True)
            if messagebox.askyesno("自動復元できません", f"{exc}\n\n元の URL をコピーしますか？\n{p.original}"):
                self.copy_url(p.original)
                if messagebox.askyesno("手動復元の確認", "会話アプリの接続先を手動で戻しましたか？\n「はい」で連携を解除し、中継を終了します。"):
                    self.saved = restore(replace(p, config=""), self.state)
                else:
                    return
            else:
                return
        self.silence()
        self.relay.stop()
        self.refresh()
        self.note("中継を停止しました。元の音声合成先をご利用ください。\n" + p.original)

    def close(self):
        if self.busy:
            self.note("処理が終わってから閉じてください。")
            return
        if self.saved.enabled and not messagebox.askokcancel(
                "SASAYAKI を終了", "終了すると中継が止まります。次回はこのアプリを開くと再接続します。\n直接 Irodori を使うには、先に「元の接続先に戻す」を選んでください。"):
            return
        self.silence()
        self.relay.stop()
        self.root.destroy()


def main():
    import msvcrt
    root = tk.Tk()
    root.withdraw()
    if sys.argv[1:] == ["--self-test"]:
        from tempfile import TemporaryDirectory
        from .desktop import audio_check
        try:
            with TemporaryDirectory() as folder:
                app = App(root, Path(folder) / "test.json", auto=False)
                app.open_studio()
                app.studio.window.withdraw()
                root.update_idletasks()
                app.studio.close()
                audio_check()
                app.close()
        except Exception:
            raise SystemExit(1)
        return
    state = Path(os.environ["LOCALAPPDATA"]) / "SASAYAKI" / "desktop.json"
    try:
        state.parent.mkdir(parents=True, exist_ok=True)
        with (state.parent / "desktop.lock").open("a+b") as lock:
            lock.seek(0)
            try:
                msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
            except OSError:
                messagebox.showinfo("SASAYAKI", "すでに起動しています。タスクバーを確認してください。")
                return
            App(root, state)
            root.deiconify()
            root.mainloop()
    except Exception as exc:
        messagebox.showerror("SASAYAKI", f"起動できません。保存した設定は上書きしていません。\n{state}\n{exc}")


if __name__ == "__main__":
    main()

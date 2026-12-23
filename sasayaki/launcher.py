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
from .ear import EarSettings
from .tuning import Tuning
from .language import LANG, preference, tr
from .character import CHARACTERS
from .interference import STRENGTHS as LEVELS

STRENGTHS = {tr(k): v for k, v in LEVELS.items()}
from .studio import Studio
from .desktop import read_preset, save_preset, Profile, Relay, discover, link, read_config, restore

BG = "#F6F5F8"
INK = "#201F31"
MUTED = "#635F73"
ACCENT = "#8A3459"
MOVES = {"標準": "normal", "控えめ": "subtle", "積極的": "active", "オフ": "off"}


MOVES = {tr(k): v for k, v in MOVES.items()}


class App:
    def __init__(self, root, state, auto=True):
        self.root = root
        self.state = state
        self.saved = Profile.load(state)
        self.tuning = self.saved.tuning
        self.relay = Relay()
        self.studio = None
        self.cancel_preview = False
        self.busy = False
        root.title(tr('SASAYAKI 0.13.5 Beta  •  立体音響'))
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
        scripts = tk.Menu(menu, tearoff=False)
        self.script_mode = tk.StringVar(value="local")
        self.llm_port = None
        self.sync_audio = tk.BooleanVar(value=True)
        self.presence = tk.BooleanVar(value=True)
        self.fidelity = tk.BooleanVar(value=False)
        scripts.add_command(label=tr("台本だけで演出案を保存…"), command=lambda: self.script_text(False))
        scripts.add_command(label=tr("台本をIrodoriで読み上げてWAVに保存…"), command=lambda: self.script_text(True))
        scripts.add_separator()
        scripts.add_command(label=tr("個別のWAVから…"), command=lambda: self.script_export(False))
        scripts.add_command(label=tr("結合済みWAVから…"), command=lambda: self.script_export(True))
        scripts.add_separator()
        for value, label in (("local", tr("場面演出（LLM不要）")), ("llm", tr("ローカルLLMで演出…")),
                             ("flow", tr("従来の会話連動（0.9.9）")), ("classic", tr("旧版の動きを使う（0.9.7）"))):
            scripts.add_radiobutton(label=label, variable=self.script_mode, value=value,
                                    command=self.choose_planner if value == "llm" else None)
        scripts.add_separator()
        scripts.add_checkbutton(label=tr("息継ぎ・間・語尾に動きを合わせる"), variable=self.sync_audio)
        scripts.add_checkbutton(label=tr("感情の持続と顔・身体の動き"), variable=self.presence)
        scripts.add_checkbutton(label=tr("囁きの高域を補正（試験版）"), variable=self.fidelity)
        menu.add_cascade(label=tr("台本から自動演出"), menu=scripts)
        ears = tk.Menu(menu, tearoff=False)
        self.intensity = tk.StringVar(value=self.saved.ear_settings.intensity)
        self.whisper_boost = tk.BooleanVar(value=self.saved.ear_settings.whisper_boost)
        ears.add_radiobutton(label=tr("場面に合わせて自動"), value="auto", variable=self.intensity)
        fixed = tk.Menu(ears, tearoff=False)
        for level, label in (("natural", tr("自然")), ("standard", tr("ゼロ距離（F）")), ("intimate", tr("密着"))):
            fixed.add_radiobutton(label=label, value=level, variable=self.intensity)
        ears.add_cascade(label=tr("詳細設定 · 強さを固定"), menu=fixed)
        ears.add_separator()
        ears.add_checkbutton(label=tr("小さな囁きの音量を自動補正"), variable=self.whisper_boost)
        ears.add_command(label=tr("中継は「設定を適用」で反映"), state="disabled")
        menu.add_cascade(label=tr("耳元の音響"), menu=ears)
        presets = tk.Menu(menu, tearoff=False)
        presets.add_command(label=tr("動きを調整…"), command=self.adjust)
        presets.add_separator()
        presets.add_command(label=tr('演出設定を保存…'), command=lambda: self.preset_file(True))
        presets.add_command(label=tr('演出設定を読み込む…'), command=lambda: self.preset_file(False))
        menu.add_cascade(label=tr('プリセット'), menu=presets)
        help_menu = tk.Menu(menu, tearoff=False)
        help_menu.add_command(label=tr("報告用の診断情報…"), command=self.support)
        menu.add_cascade(label=tr("ヘルプ"), menu=help_menu)
        languages = tk.Menu(menu, tearoff=False)
        for code, title in (("ja", "日本語"), ("en", "English")):
            languages.add_command(label=title, command=lambda c=code: self.language(c))
        menu.add_cascade(label="Language / 言語", menu=languages)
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
        first = panel(tr('1    今の音声合成先'))
        label(first, tr('Irodori を起動し、会話アプリにある元の URL と同じか確認してください。')).pack(anchor="w")
        row = tk.Frame(first, bg="white")
        row.pack(fill="x", pady=(5, 10))
        self.original = ttk.Entry(row, textvariable=self.url, width=50, font=("Segoe UI", 11))
        self.original.pack(side="left", fill="x", expand=True)
        button(row, tr('自動診断'), self.check).pack(side="right", padx=(10, 0))
        row = tk.Frame(first, bg="white")
        row.pack(fill="x")
        label(row, tr('声')).pack(side="left")
        ttk.Combobox(row, values=("Standard", "Emotion"), width=11, textvariable=self.mode,
                     state="readonly").pack(side="left", padx=(6, 0))
        ttk.Button(row, text=tr("動きの詳細設定…"), command=self.adjust).pack(side="right")
        label(row, tr('中継ポート')).pack(side="left", padx=(14, 6))
        self.port_box = ttk.Entry(row, width=6, textvariable=self.port)
        self.port_box.pack(side="left")
        row = tk.Frame(first, bg="white")
        row.pack(fill="x", pady=(7, 0))
        label(row, tr('キャラクター')).pack(side="left")
        ttk.Combobox(row, textvariable=self.character, values=CHARACTERS, width=11,
                     state="readonly").pack(side="left", padx=(6, 10))
        ttk.Combobox(row, values=tuple(STRENGTHS), width=8, textvariable=self.cleanup,
                     state="readonly").pack(side="right")
        label(row, tr('異音補正')).pack(side="right", padx=(6, 4))
        self.hint = label(row, "")
        self.hint.pack(side="left")
        self.character.trace_add("write", self.describe)
        self.motion.trace_add("write", self.describe)
        self.describe()
        self.start = button(first, tr('診断して開始'), lambda: self.check(True), True)
        self.start.pack(fill="x", pady=(12, 0))
        second = panel(tr('2    会話アプリとつなぐ'))
        label(second, tr('開始後、下の URL を会話アプリの音声合成先に貼り付けます。')).pack(anchor="w")
        row = tk.Frame(second, bg="white")
        row.pack(fill="x", pady=(5, 8))
        self.target = tk.StringVar()
        ttk.Entry(row, textvariable=self.target, state="readonly", width=44,
                  font=("Segoe UI", 11)).pack(side="left", fill="x", expand=True)
        self.copy = button(row, tr('URL をコピー'), lambda: self.copy_url(self.saved.proxy))
        self.copy.pack(side="right", padx=(10, 0))
        row = tk.Frame(second, bg="white")
        row.pack(fill="x")
        self.connect = button(row, tr('設定 JSON で連携…'), self.attach)
        self.connect.pack(side="left")
        self.undo = button(row, tr('元の接続先に戻す…'), self.reset)
        self.undo.pack(side="right")
        third = panel(tr('3    試聴  ·  Irodori の既定の声'))
        row = tk.Frame(third, bg="white")
        row.pack(fill="x", pady=4)
        self.preset = tk.StringVar(value=tr('内緒話'))
        ttk.Combobox(row, textvariable=self.preset, values=(tr('左耳'), tr('右耳'), tr('内緒話')),
                     width=10, state="readonly").pack(side="left")
        self.listen = button(row, tr('試聴'), self.preview, True)
        self.listen.pack(side="left", padx=8)
        button(row, tr('停止'), self.silence).pack(side="left")
        self.room = button(row, tr('自由入力と定位図'), self.open_studio)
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

    def choose_planner(self):
        from tkinter.simpledialog import askinteger
        port = askinteger(tr("ローカルLLM"), tr("台詞を送るこのPCのLLMポート（127.0.0.1）"),
                          initialvalue=self.llm_port or 18090, minvalue=1, maxvalue=65535,
                          parent=self.root)
        self.llm_port = port
        if port is None:
            self.script_mode.set("local")

    def ear_options(self):
        return EarSettings(self.intensity.get(), self.whisper_boost.get())

    def script_options(self):
        mode = self.script_mode.get()
        return dict(llm_port=self.llm_port if mode == "llm" else None,
                    classic=mode == "classic", flow=mode == "flow", sync=self.sync_audio.get(),
                    presence=self.presence.get(), fidelity=self.fidelity.get(), ear_settings=self.ear_options())

    def script_done(self, report, output):
        source = report[0].get("planner")
        status = {"local": tr("場面演出"), "llm": tr("ローカルLLM"),
                  "fallback": tr("LLMを利用できないため場面演出で完了")}.get(source, "")
        self.note(tr("書き出し完了（{}区間）").format(len(report))+" "+status+"\n"+output)

    def script_text(self, audio):
        from .script_input import render_text, plan_script
        from .desktop import endpoint
        if self.busy:
            return
        options = self.script_options()
        if not audio and (options["flow"] or options["classic"]):
            self.note(tr("演出案の作成は場面演出かローカルLLMを選んでください。"), True)
            return
        source = filedialog.askopenfilename(parent=self.root, title=tr("台本を選択"),
                                            filetypes=[("TXT / JSON", "*.txt *.json")])
        if not source:
            return
        if audio:
            try:
                port, _ = endpoint(self.url.get().strip())
                if str(port) == self.port.get():
                    raise ValueError(tr("中継前のIrodoriのURLを指定してください。"))
            except ValueError as exc:
                self.note(str(exc), True)
                return
        ext = "wav" if audio else "json"
        output = filedialog.asksaveasfilename(parent=self.root, initialfile="binaural.wav" if audio else "plan.json",
                                             defaultextension="."+ext, filetypes=[(ext.upper(), "*."+ext)])
        if not output:
            return
        def work():
            if audio:
                return render_text(source, output, tts_port=port, **options)
            return plan_script(source, output, llm_port=options["llm_port"], presence=options["presence"])
        self.run(work, lambda rows: self.script_done(rows, output))
        self.note(tr("台本の場面を確認しています…"))

    def script_export(self, assembled):
        from .script import render_script
        if self.busy:
            return
        def choose(title, ext="json"):
            return filedialog.askopenfilename(parent=self.root, title=title,
                                              filetypes=[(ext.upper(), "*."+ext)])
        script = choose(tr("1 / 4　台本 JSON（lines）"))
        if not script:
            return
        timeline = choose(tr("2 / 4　時刻入り JSON（--timeline の出力）") if assembled else
                          tr("2 / 4　結合用 JSON（clips）"))
        if not timeline:
            return
        if assembled:
            source = choose(tr("3 / 4　結合済みのマスター WAV"), "wav")
        else:
            source = filedialog.askdirectory(parent=self.root, mustexist=True,
                                             title=tr("3 / 4　各クリップの WAV が入ったフォルダー"))
        if not source:
            return
        output = filedialog.asksaveasfilename(parent=self.root, title=tr("4 / 4　新しいステレオ WAV を保存"),
                                               initialfile="binaural.wav", defaultextension=".wav",
                                               filetypes=[("WAV", "*.wav")])
        if not output:
            return
        options = {"master": source} if assembled else {"takes": source}
        options.update(self.script_options())
        self.run(lambda: render_script(script, timeline, output, **options),
                 lambda rows: self.script_done(rows, output))
        self.note(tr("台本をもとに立体音響を合成しています…"))

    def language(self, code):
        try:
            path = preference()
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(code, encoding="ascii")
            self.note("Restart SASAYAKI to switch to English." if code == "en"
                      else "次の起動から日本語で表示します。")
        except OSError as exc:
            self.note(str(exc), True)

    def adjust(self):
        win = tk.Toplevel(self.root, bg="white")
        win.title(tr("動きを調整…"))
        win.resizable(False, False)
        win.transient(self.root)
        values = {}
        tk.Label(win, text=self.character.get() + tr("  ·  自発的な動きのみ"), bg="white", fg=INK,
                 font=("Yu Gothic UI", 12, "bold")).pack(padx=18, pady=10, anchor="w")
        motion = tk.StringVar(master=win, value=self.motion.get())
        row = tk.Frame(win, bg="white")
        row.pack(fill="x", padx=18, pady=(0, 6))
        tk.Label(row, text=tr("動きの積極性"), bg="white", fg=INK,
                 font=("Yu Gothic UI", 10)).pack(side="left")
        ttk.Combobox(row, textvariable=motion, values=tuple(MOVES), width=12,
                     state="readonly").pack(side="right")
        for key, title, low, high in (("lean", tr("寄る幅"), 0, 150),
                                      ("retreat", tr("引く幅"), 0, 150),
                                      ("speed", tr("移動速度"), 70, 130),
                                      ("variation", tr("繰り返しの変化"), 0, 100)):
            row = tk.Frame(win, bg="white")
            row.pack(fill="x", padx=18, pady=2)
            tk.Label(row, text=title, bg="white", fg=INK, anchor="w",
                     font=("Yu Gothic UI", 10)).pack(side="left")
            values[key] = tk.IntVar(value=getattr(self.tuning, key))
            tk.Scale(row, from_=low, to=high, resolution=1, orient="horizontal",
                     variable=values[key], bg="white", highlightthickness=0, length=220,
                     activebackground=ACCENT, troughcolor="#F3E7EF").pack(side="right")

        def accept():
            self.motion.set(motion.get())
            self.tuning = Tuning(**{k:v.get() for k,v in values.items()})
            win.destroy()
            self.note(tr("動きの調整を保存するには、開始または適用してください。"))

        def defaults():
            motion.set(next(k for k, v in MOVES.items() if v == "normal"))
            for k, var in values.items():
                var.set(getattr(Tuning(), k))

        bar = tk.Frame(win, bg="white")
        bar.pack(fill="x", padx=18, pady=14)
        ttk.Button(bar, text=tr("初期値"), command=defaults).pack(side="left")
        ttk.Button(bar, text="OK", command=accept).pack(side="right")
        win.grab_set()
        return win

    def performance(self):
        return dict(character=self.character.get(), mode=self.mode.get(), tuning=self.tuning, ear_settings=self.ear_options(),
                    motion=MOVES[self.motion.get()], cleanup=STRENGTHS[self.cleanup.get()])

    def preset_file(self, save):
        chooser = filedialog.asksaveasfilename if save else filedialog.askopenfilename
        name = chooser(title=tr('演出プリセット'), defaultextension=".sasayaki",
                       filetypes=[("SASAYAKI", "*.sasayaki")])
        if not name:
            return
        try:
            path = Path(name)
            if path.suffix.lower() != ".sasayaki":
                raise ValueError(tr('拡張子 .sasayaki のファイルを指定してください。'))
            if save:
                save_preset(path, Profile(**self.performance()))
                self.note(tr('演出設定だけを保存しました。接続情報・音声は含みません。'))
            else:
                preset = read_preset(path)
                self.tuning = preset.tuning
                self.intensity.set(preset.ear_settings.intensity)
                self.whisper_boost.set(preset.ear_settings.whisper_boost)
                self.mode.set(preset.mode)
                self.character.set(preset.character)
                self.motion.set(next(k for k,v in MOVES.items() if v == preset.motion))
                self.cleanup.set(next(k for k,v in STRENGTHS.items() if v == preset.cleanup))
                self.note(tr('演出設定を読み込みました。内容を確認して開始または適用してください。'))
        except Exception as exc:
            self.note(str(exc), True)

    def describe(self, *_):
        if MOVES[self.motion.get()] == "off":
            self.hint.configure(text=tr("自発的な動きはオフ"))
            return
        self.hint.configure(text={"Natural": tr('自然な寄り引き'),
                                  "Shy": tr('照れると少し大きく身を引く'),
                                  "Cheerful": tr('喜ぶと弾むように身を乗り出す'),
                                  "Gentle": tr('気遣うときにゆっくり寄る'),
                                  "Intimate": tr('深めに身を寄せる')}[self.character.get()])

    def open_studio(self):
        if self.studio is None:
            self.studio = Studio(self)
        self.studio.window.lift()

    def monitor(self):
        server = self.relay.server
        labels = {"waiting": tr('合成待ち'), "standard": tr('Standard · 声の変更なし'),
                  "caller": tr('会話アプリの演技指示を優先'), "neutral": tr('Emotion · 演技指示なし'),
                  "approach": tr('Emotion · 話し声から囁きへ'), "whisper": tr('Emotion · 耳元の囁き'),
                  "soft": tr('Emotion · 柔らかな小声'), "emotion": tr('Emotion · 感情表現'),
                  "carry": tr('Emotion · 前の感情の余韻')}
        self.delivery.configure(text=tr('直近の合成指示    ') + (labels[server.last_delivery] if server else tr('中継停止中')))
        q = server.last_quality if server else None
        parts = []
        if q:
            if q["whisper"] != "off":
                parts.append({"breathy": tr('囁きの特徴あり'), "voiced": tr('声の響きが強め'),
                              "uncertain": tr('囁き判定保留')}[q["whisper"]])
            if q.get("interior"):
                parts.append(tr('途中の高音を抑制 {0}件').format(q['interior']))
            for edge, name in (("head", tr('冒頭')), ("tail", tr('語尾'))):
                if q[edge] != "clean":
                    parts.append(name + (tr('の孤立音を抑制') if q[edge] in ("isolated", "tone") else tr('をフェード')))
            if q["gain_db"]:
                parts.append(f'{q["gain_db"]:.1f} dB')
        self.quality.configure(text=tr('音声チェック    ') + ("  /  ".join(parts) or (tr('補正なし') if q else "—")))
        timing = server.timing if server else None
        self.timing.configure(text=(tr('直近の中継    音声合成 {0:.1f} ms    音響 {1:.1f} ms').format(timing['tts'], timing['sasayaki'])
                                    if timing else tr('直近の中継    —')))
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
            raise ValueError(tr('再生できません。Windows の音声出力を確認してください。'))

    def preview(self, room=None, sequence=()):
        if self.busy or not self.relay.server:
            return
        if self.relay.server.snapshot() != (self.mode.get() == "Emotion", MOVES[self.motion.get()],
                                            self.character.get(), STRENGTHS[self.cleanup.get()], self.tuning, self.ear_options()):
            self.note(tr('先に「設定を適用」を押してください。'))
            return
        self.silence()
        self.cancel_preview = False
        preset = self.preset.get()
        options = {}
        if room:
            preset = tr('自由入力')
            options = dict(text=room.text.get("1.0", "end-1c"), request=room.request.get(),
                           session=room.session)
        elif self.studio:
            options = dict(session="quick-" + uuid4().hex)

        def play(wav):
            if self.cancel_preview or (room and room is not self.studio):
                self.note(tr('試聴を停止しました。'))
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
            self.note(preset + tr(' の試聴を開始しました。会話中の位置や感情には影響しません。'))

        self.run(lambda: self.relay.preview(preset, **options), play)
        self.note(tr('試聴音声を合成しています…'))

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
            self.note(tr('Irodori が複数あります。会話アプリで使用中の元の URL を入力してください。'))
        else:
            self.note(tr('Irodori が見つかりません。起動後、元の URL を入力して自動診断してください。'), True)

    def note(self, text, error=False):
        self.status.configure(text=text, fg=ACCENT if error else MUTED)
        if self.studio:
            self.studio.note.configure(text=text.splitlines()[0][:60])

    def support(self):
        report = support_report(self.saved, self.relay.server is not None)
        if messagebox.askyesno(tr("報告用の診断情報…"), report + "\n\n" +
                               tr("この内容だけをコピーしますか？ 自動送信はしません。"), parent=self.root):
            self.root.clipboard_clear()
            self.root.clipboard_append(report)

    def refresh(self):
        if self.studio:
            self.studio.refresh_actions()
        active = self.relay.server is not None
        self.badge.configure(text=tr('接続中') if active else tr('停止中'),
                             bg="#DCF3E8" if active else "#E8E5EF", fg="#196451" if active else MUTED)
        for b in self.buttons:
            b.configure(state="disabled" if self.busy else "normal")
        for field in (self.original, self.port_box):
            field.configure(state="readonly" if self.saved.enabled or self.busy else "normal")
        self.start.configure(text=tr('設定を適用') if active else tr('診断して開始'))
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
        self.note(tr('音声サーバーと立体音響を確認しています…'))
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
                raise ValueError(tr('中継ポートを数字で入力してください。'))
            p = replace(self.saved, original=self.url.get().strip(), port=int(self.port.get()),
                        **self.performance())
        except ValueError as exc:
            self.note(str(exc), True)
            return

        def done(names):
            if start:
                if not any("irodori" in name.lower() for name in names):
                    if not messagebox.askyesno(tr('音声合成先の確認'), tr('Irodori を確認できません。指定したサーバーは WAV 対応の音声合成専用ですか？')):
                        self.note(tr('接続先を確認してください。'))
                        return
                old = self.relay.server
                before = old.snapshot() if old else None
                self.relay.start(p)
                try:
                    enabled = replace(p, enabled=True)
                    enabled.save(self.state)
                except Exception:
                    if old:
                        old.configure(dict(mode="Emotion" if before[0] else "Standard", motion=before[1], character=before[2], cleanup=before[3]), tuning=before[4], ear_settings=before[5])
                    else:
                        self.relay.stop()
                    raise
                self.saved = enabled
            self.note(tr('モデル  ') + names[0][:44] + tr('\n音響テスト OK  /  48 kHz ステレオ  /  中継ポート OK\n') +
                      (tr('中継中です。この画面を開いたままお使いください。') if self.relay.server else tr('元の URL を確認して「診断して開始」を押してください。')))

        self.run(lambda: self.relay.diagnose(p), done)

    def copy_url(self, value):
        self.root.clipboard_clear()
        self.root.clipboard_append(value)
        self.note(tr('コピーしました。会話アプリの音声合成先に貼り付けてください。'))

    def attach(self):
        filename = filedialog.askopenfilename(title=tr('会話アプリを閉じて音声設定を選択'), filetypes=[("JSON", "*.json")])
        if not filename:
            return
        try:
            path = Path(filename)
            old = read_config(path)[2]
            if old != self.saved.original:
                raise ValueError(tr('ファイルの URL が元の音声合成先と一致しません。変更していません。'))
            if messagebox.askyesno(tr('音声合成先だけを変更'), tr('会話アプリを閉じてください。\n{0}\n\n{1}\n↓\n{2}\n\n元の URL を控えて変更しますか？').format(path, old, self.saved.proxy)):
                self.saved = link(self.saved, path, self.state)
                self.refresh()
                self.note(tr('設定しました。会話アプリを開き直してください。'))
        except Exception as exc:
            self.note(str(exc), True)

    def reset(self):
        p = self.saved
        if p.config:
            prompt = tr('会話アプリを閉じてください。\n{0}\n\n音声合成先を {1} に戻して中継を停止しますか？').format(p.config, p.original)
        else:
            self.copy_url(p.original)
            prompt = (tr('元の URL をコピーしました。\n\n{0}\n\n会話アプリの音声合成先に貼り付けて保存してください。\n戻し終わったら「はい」で中継を停止します。').format(p.original))
        if not messagebox.askyesno(tr('元の接続先に戻す'), prompt):
            return
        try:
            self.saved = restore(p, self.state)
        except Exception as exc:
            self.note(str(exc), True)
            if messagebox.askyesno(tr('自動復元できません'), tr('{0}\n\n元の URL をコピーしますか？\n{1}').format(exc, p.original)):
                self.copy_url(p.original)
                if messagebox.askyesno(tr('手動復元の確認'), tr('会話アプリの接続先を手動で戻しましたか？\n「はい」で連携を解除し、中継を終了します。')):
                    self.saved = restore(replace(p, config=""), self.state)
                else:
                    return
            else:
                return
        self.silence()
        self.relay.stop()
        self.refresh()
        self.note(tr('中継を停止しました。元の音声合成先をご利用ください。\n') + p.original)

    def close(self):
        if self.busy:
            self.note(tr('処理が終わってから閉じてください。'))
            return
        if self.saved.enabled and not messagebox.askokcancel(
                tr('SASAYAKI を終了'), tr('終了すると中継が止まります。次回はこのアプリを開くと再接続します。\n直接 Irodori を使うには、先に「元の接続先に戻す」を選んでください。')):
            return
        self.silence()
        self.relay.stop()
        self.root.destroy()


def support_report(profile, running):
    """Include only known codes. Never copy URLs, paths, log messages or user text."""
    from .desktop import audio_check
    try:
        audio_check()
        test = "ok"
    except Exception:
        test = "failed"
    level = profile.ear_settings.intensity
    level = level if level in ("auto", "natural", "standard", "intimate") else "unknown"
    return "\n".join((
        "SASAYAKI 0.13.5b1",
        "build=" + ("portable" if getattr(sys, "frozen", False) else "python"),
        "platform=" + ("windows" if sys.platform == "win32" else "other"),
        "relay=" + ("running" if running else "stopped"),
        "saved_mode=" + ("Emotion" if profile.mode == "Emotion" else "Standard"),
        "saved_ear=" + level,
        "saved_boost=" + ("on" if profile.ear_settings.whisper_boost else "off"),
        "audio_self_test=" + test,
    ))


def main():
    import msvcrt
    root = tk.Tk()
    root.withdraw()
    if "--self-test" in sys.argv[1:]:
        from tempfile import TemporaryDirectory
        from .desktop import audio_check
        try:
            with TemporaryDirectory() as folder:
                app = App(root, Path(folder) / "test.json", auto=False)
                if app.saved != Profile():
                    raise RuntimeError("Unexpected initial profile")
                test_profile = replace(app.saved, enabled=True, tuning=Tuning(80, 115, 95, 45))
                client = Path(folder) / "client.json"
                client.write_text('{"tts_url":"' + app.saved.original + '"}', encoding="utf-8")
                link(test_profile, client, app.state)
                if read_config(client)[2] != test_profile.proxy or Profile.load(app.state).tuning != test_profile.tuning:
                    raise RuntimeError("Link failed")
                restore(Profile.load(app.state), app.state)
                if read_config(client)[2] != app.saved.original or Profile.load(app.state).enabled:
                    raise RuntimeError("Restore failed")
                if "audio_self_test=ok" not in support_report(app.saved, False):
                    raise RuntimeError("Diagnostics failed")
                app.adjust().destroy()
                app.open_studio()
                app.studio.window.withdraw()
                root.update_idletasks()
                app.studio.close()
                audio_check()
                # Smoke-test the frozen script renderer without an external TTS.
                from .script import render_script
                import numpy as np
                import soundfile as sf
                from .core import Scene
                from .tts import render_result
                tone = (.08*np.sin(.05*np.arange(48000)), 48000)
                scene = Scene(secret_side="left")
                for line, style, end in (("[whispering]ちゅっ。", "", "front"),
                                         ("おやすみ。", "whisper", "left-ear"),
                                         ("[whisper][kiss]", "", "left-ear")):
                    stereo, hz = render_result(tone, scene, line, "", "auto", "", instructions=style)
                    if scene.position != end or stereo.shape != (48000, 2) or hz != 48000:
                        raise RuntimeError("Live whisper positioning failed")
                folder = Path(folder)
                (folder/"lines.json").write_text('{"lines":[{"id":"a","text":"<whisper>Hi</whisper>"}]}')
                (folder/"clips.json").write_text('{"clips":[{"file":"a.wav"}]}')
                sf.write(folder/"a.wav", np.r_[np.zeros(7200), .1*np.sin(.05*np.arange(16800))], 48000)
                app.intensity.set("intimate")
                app.whisper_boost.set(False)
                if app.performance()["ear_settings"] != EarSettings("intimate", False):
                    raise RuntimeError("Ear controls failed")
                rows = render_script(folder/"lines.json", folder/"clips.json", folder/"out.wav",
                                     **app.script_options())
                if rows[0]["cue"] != "whisper" or sf.info(folder/"out.wav").channels != 2:
                    raise RuntimeError("Script export failed")
                from .script_input import plan_script
                (folder/"story.txt").write_text("耳かきしてあげる。\n綿棒を取ってくるね。\nお待たせ。", encoding="utf8")
                story = plan_script(folder/"story.txt", folder/"plan.json")
                if not app.script_options()["presence"]:
                    raise RuntimeError("Expression staging unavailable")
                (folder/"mood.txt").write_text("照れちゃうね。\nうん。",encoding="utf8")
                if not plan_script(folder/"mood.txt")[1].get("carried"):
                    raise RuntimeError("Expression continuity failed")
                if not app.script_options()["sync"] or "onsetSec" not in rows[0]:
                    raise RuntimeError("Audio timing failed")
                if story[-1]["phase"] != "resume" or app.script_mode.get() != "local":
                    raise RuntimeError("Scene planning failed")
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
                messagebox.showinfo("SASAYAKI", tr('すでに起動しています。タスクバーを確認してください。'))
                return
            App(root, state)
            root.deiconify()
            root.mainloop()
    except Exception as exc:
        messagebox.showerror("SASAYAKI", tr('起動できません。保存した設定は上書きしていません。\n{0}\n{1}').format(state, exc))


if __name__ == "__main__":
    main()

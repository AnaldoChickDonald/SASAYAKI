"""Local Windows setup, verification and reversible speech URL changes."""
from dataclasses import asdict, dataclass, replace
from http.client import HTTPConnection, HTTPException
from io import BytesIO
import json
import os
from pathlib import Path
import re
import socket
import tempfile
import threading
from urllib.parse import urlsplit

import numpy as np
import soundfile as sf

from .ear import EarSettings
from .tuning import Tuning
from .language import tr
from .interference import cleanup_name
from .character import character_name
from .gesture import motion_name
from .mode import mode_name
from .server import Server
from .tts import binaural_tts


def endpoint(text):
    if not isinstance(text, str) or not re.fullmatch(
            r"http://(?:localhost|127\.0\.0\.1)(?::[0-9]{1,5})?(?:/v1(?:/audio/speech)?)?/?", text):
        raise ValueError(tr('この PC の音声合成 URL を指定してください。例  http://127.0.0.1:8080/v1/audio/speech'))
    url = urlsplit(text)
    try:
        if url.port == 0:
            raise ValueError
    except ValueError:
        raise ValueError(tr('音声サーバーのポート番号を確認してください。')) from None
    return url.port or 80, url.path


@dataclass(frozen=True)
class Profile:
    original: str = "http://127.0.0.1:18085/v1/audio/speech"
    port: int = 18086
    mode: str = "Standard"
    motion: str = "normal"
    enabled: bool = False
    config: str = ""
    character: str = "Natural"
    cleanup: str = "normal"
    tuning: Tuning = Tuning()
    ear_settings: EarSettings = EarSettings()

    def __post_init__(self):
        object.__setattr__(self, "ear_settings", EarSettings.parse(self.ear_settings))
        object.__setattr__(self, "tuning", Tuning.parse(self.tuning))
        backend, _ = endpoint(self.original)
        if type(self.port) is not int or not 1024 <= self.port <= 65535:
            raise ValueError(tr('中継ポートは 1024〜65535 の数字で指定してください。'))
        if self.port == backend:
            raise ValueError(tr('元の音声合成先と中継には別のポートを使ってください。'))
        cleanup_name(self.cleanup)
        if character_name(self.character) != self.character:
            raise ValueError(tr('キャラクター設定を確認してください。'))
        if mode_name(self.mode) != self.mode or motion_name(self.motion) != self.motion:
            raise ValueError(tr('モードか動きの設定を確認してください。'))
        if type(self.enabled) is not bool or not isinstance(self.config, str) or (self.config and not self.enabled):
            raise ValueError(tr('保存した設定を読み取れません。'))

    @property
    def proxy(self):
        return f"http://127.0.0.1:{self.port}" + endpoint(self.original)[1]

    def save(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write(path, json.dumps(asdict(self), ensure_ascii=False, indent=2).encode())

    @classmethod
    def load(cls, path):
        if not path.exists():
            return cls()
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            data.setdefault("character", "Natural")
            data.setdefault("cleanup", "normal")
            data.setdefault("tuning", Tuning())
            data.setdefault("ear_settings", EarSettings())
        if not isinstance(data, dict) or set(data) != set(asdict(cls())):
            raise ValueError(tr('設定ファイルが不完全です。'))
        return cls(**data)


def save_preset(path, profile):
    # Deliberate allowlist: never export the URL, port, client file or enabled state.
    data = {key: getattr(profile, key) for key in ("mode", "motion", "character", "cleanup")}
    if profile.ear_settings != EarSettings():
        data["ear_settings"] = asdict(profile.ear_settings)
    if profile.tuning != Tuning():
        data["tuning"] = asdict(profile.tuning)
    atomic_write(path, json.dumps(data, indent=2).encode())


def read_preset(path):
    if path.stat().st_size > 4096:
        raise ValueError(tr('プリセットのサイズを確認してください。'))
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict) or set(data) - {"tuning", "ear_settings"} != {"mode", "motion", "character", "cleanup"}:
        raise ValueError(tr('SASAYAKI の演出プリセットを選んでください。'))
    return Profile(**data)


def atomic_write(path, data, expected=None):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        name = Path(tmp.name)
    try:
        name.write_bytes(data)
        if expected is not None and path.read_bytes() != expected:
            raise ValueError(tr('設定が変わりました。会話アプリを閉じてから再試行してください。'))
        os.replace(name, path)
    finally:
        name.unlink(missing_ok=True)


# Deliberately exclude generic base_url, url, credentials and chat/model settings.
_FIELD = re.compile(rb'"(?:tts_url|tts_base_url|tts_endpoint|speech_url|speech_endpoint|audio_speech_url)"\s*:\s*"([^"\\]*)"', re.I)


def read_config(path):
    if (path.suffix.lower() != ".json" or not path.is_file() or path.is_symlink()
            or path.stat().st_size > 2_000_000):
        raise ValueError(tr('2 MB 以下の通常の JSON 設定ファイルを選んでください。'))
    data = path.read_bytes()
    try:
        json.loads(data.decode("utf-8-sig"))
        match, = _FIELD.finditer(data)
        url = match[1].decode("ascii")
        endpoint(url)
    except (ValueError, RecursionError):
        raise ValueError(tr('音声専用の URL を1つに特定できません。URL のコピーで設定してください。')) from None
    return data, match.span(1), url


def set_url(path, old, new):
    endpoint(new)
    data, (a, b), value = read_config(path)
    if value == new:
        return
    if value != old:
        raise ValueError(tr('音声設定が別の接続先に変更されています。上書きせずに中断しました。'))
    atomic_write(path, data[:a] + new.encode("ascii") + data[b:], data)


def link(profile, path, state):
    if not profile.enabled or profile.config:
        raise ValueError(tr('中継を開始し、既存の連携を復元してから設定してください。'))
    if read_config(path)[2] != profile.original:
        raise ValueError(tr('設定ファイルの音声 URL と保存した元の URL が違います。'))
    linked = replace(profile, config=str(path.absolute()))
    linked.save(state)  # Save recovery information before touching the selected file.
    try:
        set_url(path, profile.original, profile.proxy)
    except Exception:
        profile.save(state)
        raise
    return linked


def restore(profile, state):
    if profile.config:
        set_url(Path(profile.config), profile.proxy, profile.original)
    restored = replace(profile, enabled=False, config="")
    restored.save(state)
    return restored


def get_json(port, route, timeout=1.5):
    conn = HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        conn.request("GET", route)
        result = conn.getresponse()
        if result.status != 200:
            raise ValueError(tr('{0} が HTTP {1} を返しました。音声サーバーの設定を確認してください。').format(route, result.status))
        try:
            body = json.loads(result.read(1024 * 1024))
        except (ValueError, RecursionError):
            raise ValueError(tr('サーバーから JSON が返りません。元の URL を確認してください。')) from None
        if not isinstance(body, dict):
            raise ValueError(tr('サーバーの種類を確認してください。'))
        return body
    finally:
        conn.close()


def model_ids(port):
    try:
        rows = get_json(port, "/v1/models").get("data")
    except (OSError, HTTPException):
        raise ValueError(tr('ポート {0} が応答しません。Irodori を起動し、元の URL を確認してください。').format(port)) from None
    if not isinstance(rows, list) or not rows:
        raise ValueError(tr('音声モデルが見つかりません。モデルを読み込んでください。'))
    names = [row.get("id") for row in rows if isinstance(row, dict) and isinstance(row.get("id"), str)]
    if not names:
        raise ValueError(tr('モデル名を取得できません。接続先を確認してください。'))
    return names


def discover():
    found = []
    for port in (18085, 8080):
        try:
            if any("irodori" in name.lower() for name in model_ids(port)):
                found.append(port)
        except ValueError:
            continue
    return found


def audio_check():
    x = (.03 * np.sin(np.arange(8000) * .13)).astype("f")
    src = BytesIO()
    sf.write(src, x, 24000, format="WAV")
    wav = binaural_tts(lambda _: src.getvalue())("test", request="左耳に来て")
    info = sf.info(BytesIO(wav))
    data, _ = sf.read(BytesIO(wav))
    if ((info.samplerate, info.channels, info.subtype) != (48000, 2, "PCM_24")
            or not np.isfinite(data).all()
            or np.mean(abs(data[-2000:, 0])) <= np.mean(abs(data[-2000:, 1])) * 2):
        raise ValueError(tr('立体音響テストに失敗しました。ZIP を別フォルダに展開し直してください。'))


class Relay:
    def __init__(self):
        self.server = None

    def diagnose(self, p):
        backend, _ = endpoint(p.original)
        audio_check()
        if self.server is None:
            with socket.socket() as probe:
                if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                    probe.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                try:
                    probe.bind(("127.0.0.1", p.port))
                except OSError:
                    raise ValueError(tr('中継ポート {0} が使用中です。別の中継を閉じるか番号を変更してください。').format(p.port)) from None
        else:
            status = get_json(p.port, "/health")
            if status.get("service") != "sasayaki" or self.server.backend != backend:
                raise ValueError(tr('中継の接続先を確認してください。'))
        try:
            upstream = get_json(backend, "/health", .7)
        except (OSError, HTTPException, ValueError):
            upstream = {}
        if upstream.get("service") == "sasayaki":
            raise ValueError(tr('元の URL が別の SASAYAKI です。Irodori の URL を指定してください。'))
        return model_ids(backend)

    def start(self, p):
        if self.server is not None:
            self.server.configure(dict(mode=p.mode, motion=p.motion, character=p.character, cleanup=p.cleanup),
                                  tuning=p.tuning, ear_settings=p.ear_settings)
            return
        server = Server(p.original, p.port, acting=p.mode == "Emotion", motion=p.motion, character=p.character, cleanup=p.cleanup,
                        tuning=p.tuning, ear_settings=p.ear_settings)
        threading.Thread(target=server.serve_forever, args=(.1,), daemon=True).start()
        self.server = server
        try:
            if get_json(p.port, "/health").get("service") != "sasayaki":
                raise ValueError(tr('中継の起動を確認できません。'))
        except Exception:
            self.stop()
            raise

    def preview(self, preset, *, text=None, request="", session=None):
        server = self.server
        model = get_json(server.backend, "/v1/models")["data"][0]
        voice = (model.get("defaults") or {}).get("voice") or "none"
        line = ("ここだけの話、実はね、君の分も取ってあるんだ。" if preset == tr('内緒話')
                else "うん、もう少し近くに行くね。今日は、ゆっくり休んでね。")
        if text is None:
            request = {tr('左耳'): "左耳に来て", tr('右耳'): "右耳に来て", tr('内緒話'): ""}[preset]
        else:
            line = text.strip()
            if not line or len(line) > 180 or len(request) > 120:
                raise ValueError(tr('台詞は1〜180文字、指示は120文字以内で入力してください。'))
        body = dict(input=line, model=model["id"], voice=voice, response_format="wav",
                    sasayaki_request=request)
        headers = {"Content-Type": "application/json", "X-Sasayaki-Preview": "1"}
        if session:
            headers.update({"X-Sasayaki-Preview": "chain", "X-Sasayaki-Session": session})
        conn = HTTPConnection("127.0.0.1", server.server_port, timeout=45)
        try:
            conn.request("POST", "/v1/audio/speech", json.dumps(body), headers)
            response = conn.getresponse()
            if response.status != 200:
                raise ValueError(tr('試聴できません。Irodori のモデルと既定の話者を確認してください。'))
            audio, rate = sf.read(BytesIO(response.read()), dtype="float32")
        finally:
            conn.close()
        out = BytesIO()
        sf.write(out, audio * .25, rate, format="WAV", subtype="PCM_16")
        return out.getvalue()

    def stop(self):
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()
            self.server = None

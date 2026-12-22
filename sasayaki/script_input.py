"""Plan from text alone, or render it through a local Irodori server."""
from http.client import HTTPConnection, HTTPException
import json
from pathlib import Path
from tempfile import TemporaryDirectory

from .script import _read, _length, _LIMIT, RATE, render_script
from .staging import arrange


def read_lines(path):
    path = Path(path)
    if path.suffix.lower() == ".txt":
        if path.stat().st_size > 8_000_000:
            raise ValueError("Script exceeds 8 MB")
        rows = [dict(text=line.strip()) for line in path.read_text("utf-8-sig").splitlines()
                if line.strip()]
    else:
        rows = _read(path, "lines")["lines"]
    if not 1 <= len(rows) <= 10000:
        raise ValueError("Expected 1..10000 lines")
    fields = ("text", "instructions", "nonverbal", "continue_from", "id")
    lines = []
    for i, row in enumerate(rows):
        if (not isinstance(row, dict) or not isinstance(row.get("text"), str)
                or not row["text"].strip() or not isinstance(row.get("instructions", ""), str)
                or type(row.get("nonverbal", False)) is not bool):
            raise ValueError(f"Invalid line {i+1}")
        lines.append({k: row[k] for k in fields if k in row})
    return lines


_SCENE_NAMES = dict(ear="耳かき", private="打ち明け話", massage="マッサージ", nursing="看病",
                    sleep="寝かしつけ", comfort="慰め", chat="日常会話", explicit="元の演出")
_ACTION_NAMES = {"pass": "既存の演出を使う", "prepare": "少し身を寄せる", "approach": "近づく",
                 "work": "場面に合わせた位置へ", "stay": "少し緩める", "check": "加減を確認",
                 "ask": "問いかけながら少し寄る", "nestle": "そっと寄り添う",
                 "snug": "もう少し寄る", "resting": "そばで落ち着く",
                 "maintain": "留まる", "fetch": "道具を取りに離れる", "away": "離れて待つ",
                 "resume": "戻る", "leave": "正面に戻る"}


def plan_script(script, output=None, *, llm_port=None, presence=True):
    """A text-free storyboard in script order, without needing WAV files."""
    if output is not None:
        path = Path(output)
        if path.suffix.lower() != ".json" or path.exists() or path.is_symlink():
            raise ValueError("Choose a new .json output")
    from .direction import interpret
    lines = read_lines(script)
    cues = [interpret(line) for line in lines]
    steps, source = arrange(lines, cues=cues, llm_port=llm_port)
    result = [dict(line=i, scene=s.scene, phase=s.action, planner=source,
                   summary=_SCENE_NAMES[s.scene]+"　"+_ACTION_NAMES[s.action])
              for i, s in enumerate(steps, 1)]
    if presence:
        from .script_presence import feelings, _NAMES
        times = [(i*2.5,i*2.5+2.) for i in range(len(lines))]
        for row, state in zip(result, feelings(lines,cues,steps,times), strict=True):
            if state.mood:
                row.update(state.describe())
                row["summary"] += "　" + _NAMES[state.mood] + ("（継続）" if not state.fresh else "")
    if output is not None:
        with path.open("x", encoding="utf8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
    return result


def _speak(port, body, dest):
    conn = HTTPConnection("127.0.0.1", port, timeout=60)
    try:
        conn.request("POST", "/v1/audio/speech", json.dumps(body).encode(),
                     {"Content-Type": "application/json"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"Irodori HTTP {response.status}")
        with dest.open("xb") as out:
            while chunk := response.read(65536):
                if out.tell()+len(chunk) > 64*1024**2:
                    raise ValueError("Take exceeds 64 MiB")
                out.write(chunk)
    except HTTPException as exc:
        raise ValueError("Irodori HTTP error") from exc
    finally:
        conn.close()


def render_text(script, output, *, tts_port, voice=None, **options):
    """Use the same local Irodori model and voice throughout, one take per line."""
    from .desktop import get_json
    if type(tts_port) is not int or not 1 <= tts_port <= 65535:
        raise ValueError("Invalid Irodori port")
    output = Path(output)
    if output.suffix.lower() != ".wav" or output.exists() or output.is_symlink():
        raise ValueError("Choose a new .wav output")
    lines = read_lines(script)
    if len(lines) > 512 or any(len(line["text"]) > 1000 or line.get("nonverbal") for line in lines):
        raise ValueError("Use pre-rendered takes for nonverbal effects, >512 lines or >1000 characters per line")
    try:
        rows = get_json(tts_port, "/v1/models").get("data")
    except HTTPException as exc:
        raise ValueError("Irodori HTTP error") from exc
    models = [r for r in rows if isinstance(r, dict) and isinstance(r.get("id"), str)
              and "irodori" in r["id"].lower()] if isinstance(rows, list) else []
    if len(models) != 1:
        raise ValueError("Expected one local Irodori model")
    model = models[0]
    defaults = model.get("defaults")
    if not voice and isinstance(defaults, dict):
        voice = defaults.get("voice")
    if not voice or voice == "none" or not isinstance(voice, str):
        raise ValueError("Set a default voice on Irodori or choose --voice")
    with TemporaryDirectory() as folder:
        folder = Path(folder)
        clips = []
        total = 0
        for i, line in enumerate(lines):
            # Only generated names are used for filesystem operations.
            key = f"take{i:04d}"
            line["id"] = key
            path = folder/(key+".wav")
            body = dict(model=model["id"], input=line["text"], voice=voice, response_format="wav")
            if line.get("instructions"):
                body["instructions"] = line["instructions"]
            _speak(tts_port, body, path)
            gap = 200 if not i else 460
            total += _length(path)+round(gap*RATE/1000)
            if total > _LIMIT:
                raise ValueError("Maximum duration is 30 minutes")
            clips.append(dict(id=key, file=path.name, gap_ms=gap, fade_in_ms=8, fade_out_ms=24))
        source, timeline = folder/"lines.json", folder/"clips.json"
        source.write_text(json.dumps(dict(lines=lines)), encoding="utf8")
        timeline.write_text(json.dumps(dict(clips=clips)), encoding="utf8")
        return render_script(source, timeline, output, **options)

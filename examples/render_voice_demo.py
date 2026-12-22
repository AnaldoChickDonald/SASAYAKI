"""Rebuild the four authorized voice demos. No model or personal voice required.

The four dry acting takes are build inputs only. Require exact SHA-256 matches
for both the synthetic mono recordings and their paired acting takes.
Run with python -m examples.render_voice_demo PATH_TO_TAKES (FFmpeg on PATH).
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from io import BytesIO

import numpy as np
import soundfile as sf
from sasayaki import Scene, RATE
from sasayaki.tts import render_result

ROOT = Path(__file__).resolve().parents[1]
DEST = ROOT / "demo" / "voices"
TAKES = {
    "secret": ("935-secret-2701-act", "62827723b806a25ceae22aa608a9bd4a2b2b73efcff5b38455f06f29a14fc448",
               "37fa0008a696061b24fb6cb2e9b8fb973dd5e1a4be5d6d1f4c8d801356b1f111",
               "正面から左耳へ", "「実はね」のあとの間に注目。Emotion は声をひそめながら左耳に到着し、最後までそこに留まります。"),
    "shy": ("935-shy-2702-act", "5dc1b0aa5afccc9dc22361b289a425da43a5a67547302760eca122a4e52a5bf5",
            "5cd9f9316f9832898f2e861081c7aeaa98dcb60a25f47ca58643e255cf97b068",
            "少し左へ、顔をそらして後退", "「えへへ」のあとに少し引いて、ゆっくり戻ります。笑い声と、声の輪郭が少しやわらぐ瞬間を聴いてください。"),
    "sleep": ("935-sleep-782-act", "619f6174a4014639af47ad83785a4926f1ef0612ccde7007d018d2f2fcbe828c",
              "1a02362c6d6b3b5797352c55a1ece308620697ebe3e367c787a95dd87edc2277",
              "左斜めからそっと接近", "あくびの後に声が近くなる感覚と、距離が戻った後の「おやすみ」を聴き比べてください。"),
    "joy": ("935-joy-783-act", "7e33cfae83be518aafc59546837890880b29e0aaf30d0f52262a19a4fc0fc187",
            "4a14af1ee0c3db57e485d0c66f3d049fd737b63464040abe9b61a18dcd8d96c2",
            "弾む声と一緒に左手前へ", "最初の「やったね！」で少し前のめりに。後半は正面に戻り、声の演技の違いが聴けます。"),
}


def verified(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError(f"Unapproved demo input: {path.name}")
    return data


def track(name, data, path=None):
    x, rate = sf.read(BytesIO(data), always_2d=True)
    if rate != RATE or not np.isfinite(x).all() or np.max(abs(x)) >= 1:
        raise ValueError(name)
    # Measure mono as the identical signal on both headphone channels.
    filters = "pan=stereo|c0=c0|c1=c0," if x.shape[1] == 1 else ""
    result = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", "pipe:0",
                             "-af", filters+"loudnorm=I=-21:print_format=json",
                             "-f", "null", "-"], input=data, capture_output=True, check=True)
    log = result.stderr.decode("utf8", "replace")
    lufs = float(json.JSONDecoder().raw_decode(log[log.rindex("{"):])[0]["input_i"])
    peaks = [round(100*float(np.max(abs(b)))) for b in np.array_split(x/np.max(abs(x)), 112)]
    entry = dict(file=name, seconds=len(x)/RATE, lufs=lufs, peaks=peaks,
                 sha256=hashlib.sha256(data).hexdigest())
    if path:
        entry["path"] = [[round(a, 3), round(d, 4)] for a,d in path["points"]]
        for key in ("kind", "degrees", "face_db", "arrive_s", "leave_s"):
            if key in path:
                entry[key] = path[key]
    return entry


def build(folder):
    index = DEST/"tracks.js"
    rows = json.loads(index.read_text(encoding="utf8").removeprefix("const scenes = ").strip().removesuffix(";"))
    if [r["id"] for r in rows] != list(TAKES):
        raise ValueError("Unexpected demo manifest")
    output = {}
    for row in rows:
        key = row["id"]
        take, raw_sha, acted_sha, row["move"], row["note"] = TAKES[key]
        original = key+"-irodori.wav"
        dry = verified(DEST/original, raw_sha)
        acted = verified(folder/(take+".wav"), acted_sha)
        row["tracks"] = [track(original, dry)]
        for mode, source in (("standard", dry), ("emotion", acted)):
            scene = Scene(secret_side="left")
            instruction = scene.delivery(row["line"]) if mode == "emotion" else ""
            if mode == "emotion" and instruction != row["style"]:
                raise ValueError("The recorded acting direction changed")
            name = key+"-"+mode+".wav"
            data = render_result(source, scene, row["line"], "", "auto", instruction)
            row["tracks"].append(track(name, data, scene.last_path))
            row["cue"] = scene.last_gesture
            if scene.last_arrival is not None:
                row["arrival"] = scene.last_arrival
            output[name] = data
            print(name, scene.last_path.get("arrive_s", scene.last_arrival), scene.last_quality)
    for name, data in output.items():
        (DEST/name).write_bytes(data)
    index.write_text("const scenes = "+json.dumps(rows, ensure_ascii=False)+";\n", encoding="utf8")


if __name__ == "__main__":
    build(Path(sys.argv[1]))

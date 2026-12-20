"""Build the standalone offline player from just the twelve published WAVs."""
from pathlib import Path
import base64
import hashlib
import json

root = Path(__file__).resolve().parents[1]
src = root / "demo" / "voices"
data = (src / "tracks.js").read_text(encoding="utf-8")
scenes = json.loads(data.removeprefix("const scenes = ").strip().removesuffix(";"))
for scene in scenes:
    for track in scene["tracks"]:
        if Path(track["file"]).name != track["file"] or not track["file"].endswith(".wav"):
            raise ValueError("Invalid demo file")
        wav = (src / track["file"]).read_bytes()
        if hashlib.sha256(wav).hexdigest() != track["sha256"]:
            raise ValueError(track["file"])
        track["url"] = "data:audio/wav;base64," + base64.b64encode(wav).decode("ascii")

html = (src / "index.html").read_text(encoding="utf-8")
payload = json.dumps(scenes, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
page = html.replace('<script src="tracks.js"></script>', '<script>const scenes = ' + payload + ';</script>')
dest = root / "dist" / "SASAYAKI-Voice-Demo.html"
dest.parent.mkdir(exist_ok=True)
dest.write_text(page, encoding="utf-8")
print(dest, dest.stat().st_size)

# Shareable playlist with level-matched audio, without changing any of the source WAVs.
import numpy as np
import soundfile as sf
import zipfile

parts = []
for scene in scenes:
    for i, track in enumerate(scene["tracks"]):
        x, rate = sf.read(src / track["file"], always_2d=True)
        if rate != 48000:
            raise ValueError(rate)
        if x.shape[1] == 1:
            x = x.repeat(2, axis=1)
        if parts:
            parts.append(np.zeros((21600 if i else 57600, 2)))
        parts.append(x * min(1., 10 ** ((-21 - track["lufs"]) / 20)))
playlist = dest.with_suffix(".wav")
sf.write(playlist, np.concatenate(parts), 48000, subtype="PCM_24")
with zipfile.ZipFile(dest.with_suffix(".zip"), "w", compression=zipfile.ZIP_DEFLATED) as archive:
    for name in ("index.html", "tracks.js", "README.md"):
        archive.write(src / name, name)
    for scene in scenes:
        for track in scene["tracks"]:
            archive.write(src / track["file"], track["file"])
    archive.write(playlist, playlist.name)
    archive.write(root / "LICENSE", "LICENSE")

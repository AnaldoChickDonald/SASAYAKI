"""Build synchronized ear choices locally from the same five approved masters."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np
import soundfile as sf

from sasayaki import RATE, Scene, EarSettings, render, script
from sasayaki.tts import render_result

ROOT = Path(__file__).resolve().parents[1] / "demo" / "scenes"
LEVELS = ("auto", "natural", "standard", "intimate")


def build(dest):
    dest = Path(dest)
    dest.mkdir(parents=True, exist_ok=False)
    cases = json.loads((ROOT/"lines.json").read_text(encoding="utf8"))
    tracks = {}
    with TemporaryDirectory() as temp:
        temp = Path(temp)
        for key, lines in cases.items():
            dry = ROOT / (key+"-dry.wav")
            x, rate = sf.read(dry, dtype="float32")
            assert rate == RATE and x.ndim == 1
            dialogue = [dict(id=str(i), text=row["text"]) for i,row in enumerate(lines)]
            clips = [dict(id=str(i), startSec=row["start"], endSec=row["end"]) for i,row in enumerate(lines)]
            source, timeline = temp/"lines.json", temp/"time.json"
            source.write_text(json.dumps(dict(lines=dialogue)), encoding="utf8")
            timeline.write_text(json.dumps(dict(clips=clips)), encoding="utf8")
            ticks = np.arange(0, len(x), RATE//25)
            paths, versions, choices = {}, {}, {}
            for style in LEVELS:
                opts = EarSettings(style)
                scene = Scene(ear_settings=opts, secret_side="left")
                y = np.zeros((len(x), 2), dtype="f")
                chat = np.zeros((len(ticks), 2))
                modes = []
                for row in lines:
                    a, b = (round(row[k]*RATE) for k in ("start", "end"))
                    y[a:b], _ = render_result((x[a:b], rate), scene, row["text"], "", "auto", "")
                    pts = np.array(scene.last_path["points"])
                    modes.append(scene.last_path["earIntensity"])
                    for j in range(2):
                        chat[ticks>=a,j] = np.interp(ticks[ticks>=a]-a, np.arange(len(pts))*1920, pts[:,j])
                suffix = "" if style=="auto" else "-"+style
                sf.write(temp/(key+"-chat"+suffix+".wav"), y, RATE, subtype="PCM_24")

                # Capture the controls actually sent to the filters at 25 Hz.
                raw = script._render_blocks
                def observe(audio, angle, depth, *args, **kw):
                    paths["script"+suffix] = np.column_stack([v[::4] for v in (angle, depth)]).round(3).tolist()
                    yield from raw(audio, angle, depth, *args, **kw)

                with patch.object(script, "_render_blocks", observe):
                    report = script.render_script(source, timeline, temp/(key+"-script"+suffix+".wav"),
                                   master=dry, fidelity=True, ear_settings=opts)
                paths["chat"+suffix] = chat.round(3).tolist()
                if style == "auto":
                    choices = {"chat":modes, "script":[r["earIntensity"] for r in report]}
                # Store identical renders just once, including scenes outside ear range.
                for mix in ("chat", "script"):
                    name = mix+suffix
                    data = (temp/(key+"-"+name+".wav")).read_bytes()
                    alias = next((v for v in versions.values() if v.startswith(mix)
                                  and (dest/(key+"-"+v+".wav")).read_bytes()==data), None)
                    versions[name] = alias or name
                    if alias:
                        assert paths.pop(name) == paths[alias]
                    else:
                        (dest/(key+"-"+name+".wav")).write_bytes(data)
            # A separate listening aid for scenes that never approach an ear.
            probe = len(set(versions.values())) == 2
            if probe:
                for style in LEVELS[1:]:
                    audio = render(x, position="left-ear", ear_settings=EarSettings(style))
                    sf.write(dest/(key+"-probe-"+style+".wav"), audio, RATE, subtype="PCM_24")
            tracks[key] = dict(lines=lines, duration=len(x)/rate, paths=paths, versions=versions,
                               choices=choices, probe=probe)
            print(key, choices, "files",list(dict.fromkeys(versions.values())), "probe",probe,flush=True)
    (dest/"scene-data.js").write_text("const performances = "+json.dumps(tracks, ensure_ascii=False,
        separators=(",",":"))+";\n", encoding="utf8",newline="\n")


if __name__ == "__main__":
    build(sys.argv[1])

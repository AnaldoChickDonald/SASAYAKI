"""Install only into the requested Japanese muse-talk space. Python 3.10+."""
import argparse
import hashlib
import math
import struct
import json
from pathlib import Path
import re
import subprocess
import sys
import wave

from spatial import atomic

HERE = Path(__file__).resolve().parent
BASE = Path.home() / ".local/share/sasayaki-muse-talk"
DEPS = BASE / ("deps-0134-py%d%d" % sys.version_info[:2])
SPEAKER = "51000da8128df554a517af2b5262688df5cb9f9cf6c9e4092ce0a3164a892058"
WHEEL = ("https://github.com/AnaldoChickDonald/SASAYAKI/releases/download/v0.13.4-beta/"
         "sasayaki_audio-0.13.4b1-py3-none-any.whl#sha256="
         "dc4bdc4d3a904723101656f73293031dd10095b3f0bd33c4754334b0f4dc8716")

CHARACTERS = ("Natural", "Gentle", "Shy", "Cheerful", "Intimate")


def require(ok, message):
    if not ok:
        raise SystemExit(message)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def prepare_deps():
    if not DEPS.exists():
        import tempfile
        with tempfile.TemporaryDirectory(dir=BASE) as tmp:
            stage = Path(tmp) / "packages"
            import importlib.util
            import shutil
            if importlib.util.find_spec("pip"):
                pip = [sys.executable, "-m", "pip", "install"]
            elif shutil.which("uv"):
                pip = ["uv", "pip", "install", "--python", sys.executable]
            else:
                raise SystemExit("This Python needs pip or uv.")
            subprocess.run([*pip, "--only-binary=:all:", "--target", str(stage), WHEEL], check=True)
            stage.rename(DEPS)
    sys.path.insert(0, str(DEPS))
    from importlib.metadata import version
    import sasayaki
    require(Path(sasayaki.__file__).resolve().is_relative_to(DEPS.resolve()) and
            version("sasayaki-audio") == "0.13.4b1", "Check the isolated dependencies.")
    from spatial import render
    import numpy as np
    import io
    pcm = np.rint(3000 * np.sin(np.arange(36000) * .1)).astype("<i2").tobytes()
    for ear in ["left", "right"]:
        data = render(sasayaki.Scene(position=ear+"-ear"), pcm, 24000, "テスト", "そのまま", 1)
        with wave.open(io.BytesIO(data)) as f:
            require(f.getparams()[:3] == (2, 2, 48000), "Stereo format failed.")
            levels = np.mean(np.abs(np.frombuffer(f.readframes(f.getnframes()), "<i2").astype(float)
                                    .reshape(-1, 2)), axis=0)
            require(levels[0 if ear=="left" else 1] > 2 * min(levels), "Channel test failed.")


def make_speaker(repo):
    # Local, modified copy of the user's Apache-2.0 muse-talk script, not redistributed.
    src = (repo/"scripts/speak-reply.py").read_text(encoding="utf-8")
    require(digest(src.encode()) == SPEAKER, "Unsupported speak-reply.py. Use the tested revision.")
    src = src.replace("    args = parser.parse_args()", '''    parser.add_argument("--cue", default="auto")
    args = parser.parse_args()''')
    src = src.replace("    files = []", '''    files = []
    try:
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        sys.path.insert(0, DEPENDENCIES)
        os.environ["OPENBLAS_NUM_THREADS"] = "1"
        from spatial import Reply
        spatial = Reply(args.turn, args.cue)
        cfg.engine.spatial = spatial
    except Exception:
        spatial = None'''.replace("DEPENDENCIES", repr(str(DEPS))))
    src = src.replace('            with self.post("/v1/audio/speech", body) as res:', '''
            director = getattr(self, "spatial", None)
            previous = body.get("instructions", "")
            if director is not None:
                style = director.direct(text, previous)
                if style:
                    body["instructions"] = style
            try:
                response = self.post("/v1/audio/speech", body)
            except urllib.error.HTTPError as exc:
                if exc.code not in (400, 422) or body.get("instructions", "") == previous:
                    raise
                exc.close()
                director.rejected()
                body.pop("instructions", None)
                if previous:
                    body["instructions"] = previous
                response = self.post("/v1/audio/speech", body)
            with response as res:''')
    src = src.replace("        write_atomic(cfg.out / name, wav_bytes(pcm, rate))", '''        data = wav_bytes(pcm, rate)
        report = {"stereo": False}
        if spatial is not None:
            data, report = spatial.convert(pcm, rate, segments[i-1][1], data)
        write_atomic(cfg.out / name, data)''')
    src = src.replace('files.append({"name": name,', 'files.append({**report, "name": name,')
    src = src.replace("    remove_old(cfg)", """    if spatial is not None:
        spatial.save()
    remove_old(cfg)""")
    require("director.direct(" in src and "spatial.convert(" in src and "spatial.save()" in src, "Speaker integration failed")
    compile(src, "speak-reply.py", "exec")
    return ("# Modified locally by SASAYAKI. Original: nyosegawa/muse-talk (Apache-2.0).\n"+src).encode()


def patch(original, runtime):
    text = original.decode("utf-8")
    start = 'const speak = `python3 ${c.install.repoDir}/scripts/speak-reply.py'
    end = '--turn ${args.turnId}`;'
    require(text.count(start)==text.count(end)==1 and "sasayakiCue" not in text,
            "Unsupported talk.ts. No changes applied.")
    script = (runtime/"speak-reply.py").as_posix()
    require(re.fullmatch(r"(?:[A-Za-z]:)?/[a-zA-Z0-9_./-]+", script), "Unsafe runtime path.")
    text = text.replace(start, 'const speak = `python3 '+script)
    text = text.replace(end, '--turn ${args.turnId} --cue ${sasayakiCue(args.userText)}`;')
    return (text.rstrip()+"\n\n"+(HERE/"cue.ts").read_text(encoding="utf-8")).encode()


def inspect_turn(space, turn):
    files = sorted((space/"shared/voice").glob(f"turn-{turn}-*.wav"))
    require(files, "No voice yet. Check the task and Irodori status.")
    for f in files:
        with wave.open(str(f)) as wav:
            print(f.name, wav.getnchannels(), "ch", wav.getframerate(), "Hz",
                  round(wav.getnframes()/wav.getframerate(), 2), "s")
            require(wav.getparams()[:3] == (2, 2, 48000) and wav.getnframes()>0,
                    "Not SASAYAKI stereo. Check the speaker report and dependencies.")
            # Compare the second half of voiced frames, ignoring a quiet tail.
            levels = []
            while chunk := wav.readframes(2400):
                left, right = zip(*struct.iter_unpack("<hh", chunk))
                levels.append((sum(v*v for v in left), sum(v*v for v in right)))
            peak = max(max(pair) for pair in levels)
            require(peak > 0, "Silent audio.")
            active = [pair for pair in levels if max(pair) > peak * 0.0001]
            tail = active[len(active)//2:]
            diff = 10 * math.log10((1 + sum(l for l, r in tail))/(1 + sum(r for l, r in tail)))
            print(f"Later voiced frames L-R {diff:+.1f} dB (positive = left)")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["install", "restore", "check"])
    parser.add_argument("--space", required=True, type=Path)
    parser.add_argument("--character", choices=CHARACTERS)
    parser.add_argument("--mode", choices=("Standard", "Emotion"))
    parser.add_argument("--turn", type=int)
    args = parser.parse_args()
    space = args.space.resolve(strict=True)
    runtime = BASE / digest(str(space).encode())[:20]
    talk = space/"server/src/talk.ts"
    require(not talk.is_symlink() and talk.resolve().is_relative_to(space), "Check talk.ts path.")
    original = runtime/"talk.ts.before"
    stamp = runtime/"installed.sha256"
    settings = runtime/"settings.json"
    current = talk.read_bytes()
    installed = stamp.exists() and digest(current) == stamp.read_text().strip()
    if args.action == "restore":
        require(original.exists(), "No local backup.")
        if current == original.read_bytes():
            print("Already restored.")
            return
        require(installed, "talk.ts changed. Merge manually without overwriting edits.")
        atomic(talk, original.read_bytes())
        (runtime/"position.json").unlink(missing_ok=True)
        print("Restored talk.ts. Rebuild the space.")
        return
    if args.action == "check":
        require(installed, "Space is not linked or has changed.")
        print("Linked", settings.read_text(), runtime/"speak-reply.py")
        if args.turn is not None:
            inspect_turn(space, args.turn)
        return
    config = json.loads((space/"server/src/character.json").read_bytes())
    require(config.get("language","ja")=="ja", "Japanese Irodori spaces only.")
    require(Path(config["install"]["spaceDir"]).resolve() == space and
            re.fullmatch(r"(?:[A-Za-z]:)?/[a-zA-Z0-9_./-]+", config["install"]["spaceDir"]),
            "Check install.spaceDir.")
    repo = Path(config["install"]["repoDir"]).resolve(strict=True)
    require(not BASE.resolve().is_relative_to(space), "Runtime must be outside the space.")
    # The pinned audio wheel predates live tag handling. Share the same
    # parser as the main checkout without editing the installed package.
    tags = HERE.parents[2]/"sasayaki/live_tags.py"
    require(tags.is_file(), "Get the full SASAYAKI main checkout, including sasayaki/live_tags.py.")
    speaker = make_speaker(repo)
    baseline = original.read_bytes() if original.exists() else current
    require(installed or baseline==current, "Space changed after backup. Check manually.")
    patched = patch(baseline, runtime)
    # Repatch from the saved original only after the checksum check above.
    BASE.mkdir(mode=0o700, parents=True, exist_ok=True)
    prepare_deps()
    runtime.mkdir(mode=0o700, exist_ok=True)
    if not original.exists():
        atomic(original, baseline)
    from sasayaki.gesture import _EAR, _APPROACH, _NORMAL_VOICE
    atomic(runtime/"hints.json", json.dumps(dict(whisper=_EAR, approach=_APPROACH,
                                                 normal=_NORMAL_VOICE.pattern)).encode())
    saved = json.loads(settings.read_bytes()) if settings.exists() else {}
    saved["character"] = args.character or saved.get("character", "Natural")
    saved["mode"] = args.mode or saved.get("mode", "Standard")
    atomic(settings, json.dumps(saved).encode())
    atomic(runtime/"live_tags.py", tags.read_bytes())
    atomic(runtime/"spatial.py", (HERE/"spatial.py").read_bytes())
    atomic(runtime/"speak-reply.py", speaker)
    atomic(stamp, digest(patched).encode())
    if current != patched:
        atomic(talk, patched)
    print("SASAYAKI stereo test OK. Rebuild the space.", runtime/"speak-reply.py")


if __name__ == "__main__":
    main()

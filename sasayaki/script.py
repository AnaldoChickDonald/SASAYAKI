"""Render a japanese-tts-asmr script and timeline locally, without a TTS server."""
import argparse
import json
import math
import os
from pathlib import Path
import tempfile

import numpy as np
import soundfile as sf
import soxr

from . import ear, situations
from .core import BLOCK, PAD, _mono
from .direction import HZ, interpret, plan
from .dsp import RATE, _convolve

_LIMIT = 1800*RATE


def _read(path, key):
    path = Path(path)
    if path.stat().st_size > 8_000_000:
        raise ValueError("JSON exceeds 8 MB")
    doc = json.loads(path.read_text(encoding="utf-8-sig"))
    items = doc.get(key) if isinstance(doc, dict) else None
    if not isinstance(items, list) or not 1 <= len(items) <= 10000 or not all(isinstance(x, dict) for x in items):
        raise ValueError(f"Expected 1..10000 objects in {key}")
    return doc


def _number(data, key, lo, hi, default=0):
    x = data.get(key, default)
    if type(x) not in (float, int) or not lo <= x <= hi:
        raise ValueError(f"Invalid {key}")
    return x


def _key(item):
    key = item.get("id")
    if not isinstance(key, str) or not key.strip() or len(key) > 240:
        raise ValueError("Missing or invalid clip id")
    return key


def _entries(script, timeline, classic=False, dialogue=None):
    doc = _read(script, "lines")
    lines = {}
    originals = {}
    for line in doc["lines"]:
        key = _key(line)
        if key in lines:
            raise ValueError(f"Duplicate line: {key}")
        if not isinstance(line.get("text"), str) or not isinstance(line.get("instructions", ""), str):
            raise ValueError(f"Invalid text or instructions: {key}")
        if type(line.get("nonverbal", False)) is not bool:
            raise ValueError(f"Expected boolean nonverbal: {key}")
        originals[key] = line
        lines[key] = interpret(line, classic=classic)
    manifest = _read(timeline, "clips")
    entries = []
    for clip in manifest["clips"]:
        filename = clip.get("file", "")
        if not isinstance(filename, str):
            raise ValueError("Invalid clip filename")
        key = _key(clip) if "id" in clip else Path(filename.replace("\\", "/")).stem
        if key not in lines:
            raise ValueError(f"No script line for clip: {key}")
        entries.append((key, clip, lines[key]))
        if dialogue is not None:
            dialogue.append(originals[key])
    return manifest, entries


def _length(path):
    info = sf.info(str(path))
    if (info.format not in ("WAV", "WAVEX") or info.channels not in (1, 2)
            or not 8000 <= info.samplerate <= 192000 or not info.frames):
        raise ValueError("Expected a mono/stereo WAV at 8..192 kHz")
    n = math.floor(info.frames*RATE/info.samplerate+.5)
    if not 1 <= n <= _LIMIT:
        raise ValueError("Expected up to 30 minutes of audio")
    return n


def _audio(path, length):
    with sf.SoundFile(str(path)) as src:
        if src.frames > math.ceil((length+1)*src.samplerate/RATE):
            raise ValueError("Audio file changed")
        x = _mono(src.read(dtype="float32"))
        if src.samplerate != RATE:
            x = soxr.resample(x, src.samplerate, RATE)
    if len(x) != length:
        raise ValueError("Unexpected WAV duration")
    return x


def _limit(x, opts):
    if "soft_knee" in opts:
        knee = _number(opts, "soft_knee", 0, .999)
        if not 0 < knee < .999:
            raise ValueError("Invalid soft_knee")
        margin = .999-knee
        for i in range(0, len(x), BLOCK):
            v = x[i:i+BLOCK]
            hot = abs(v) > knee
            v[hot] = np.sign(v[hot])*(knee + margin*np.tanh((abs(v[hot])-knee)/margin))


def _fade(x, n, cross=False):
    if n:
        phase = (np.arange(n) + (.5 if cross else 0.))/n
        x[:n] *= .5-.5*np.cos(np.pi*phase)


def _assemble(entries, manifest, timeline, takes):
    base = Path(timeline).resolve().parent
    folder = Path(takes).resolve(strict=True) if takes else None
    spans, parts = [], []
    cursor = prev = 0
    for key, clip, cue in entries:
        file = clip.get("file")
        if not isinstance(file, str) or not file.strip():
            raise ValueError(f"Missing file: {key}")
        relative = Path(file.replace("\\", "/"))
        if relative.suffix.lower() != ".wav" or ":" in relative.name:
            raise ValueError(f"Expected a WAV filename: {key}")
        if folder:
            path = folder / relative.name
            allowed = [folder]
        else:
            # Only the timeline tree and the sibling work/takes from the example.
            if relative.anchor or ":" in file:
                raise ValueError("Use --takes to select a local WAV directory")
            path = base / relative
            allowed = [base, base.parent/"work"/"takes"]
        path = path.resolve()
        if not any(path.is_relative_to(root) for root in allowed):
            raise ValueError(f"Choose the WAV directory with --takes: {key}")
        n = _length(path)
        def frames(field):
            return math.floor(_number(clip, field, 0, 1800000)*RATE/1000+.5)
        cross = min(n, prev, frames("crossfade_ms"))
        if "gap_ms" in clip and clip.get("crossfade_ms", 0):
            raise ValueError(f"Both crossfade and gap: {key}")
        start = cursor + frames("gap_ms") - cross
        cursor = start+n
        if cursor > _LIMIT:
            raise ValueError("Maximum duration is 30 minutes")
        spans.append((key, start, cursor, cue))
        parts.append((path, clip, cross, min(n, frames("fade_in_ms")), min(n, frames("fade_out_ms"))))
        prev = n
    mix = np.zeros(cursor, dtype="f")
    for i, (path, clip, cross, fade_in, fade_out) in enumerate(parts):
        _, a, b, _ = spans[i]
        x = _audio(path, b-a)
        x *= 10**(_number(clip, "gain_db", -60, 60)/20)
        _limit(x, clip)
        _fade(x, fade_in)
        _fade(x[::-1], fade_out)
        _fade(x, cross, True)
        if i+1 < len(parts):
            _fade(x[::-1], parts[i+1][2], True)
        mix[a:b] += x
    _limit(mix, manifest)
    np.clip(mix, -1., 1., out=mix)
    return mix, spans


def _master(entries, master):
    n = _length(master)
    spans = []
    for key, clip, cue in entries:
        a, b = [round(_number(clip, k, 0, 1800, None)*RATE) for k in ("startSec","endSec")]
        if (a >= b or b > n+RATE//1000 or a >= n
                or (spans and (a < spans[-1][1] or b < spans[-1][2]))):
            raise ValueError(f"Invalid timeline interval: {key}")
        spans.append((key, a, min(n,b), cue))
    if abs(n-spans[-1][2]) > RATE//1000:
        raise ValueError("Master length does not match timeline")
    return _audio(master, n), spans


_FRAME = RATE // HZ
_FRACTION = np.arange(_FRAME, dtype="f") / _FRAME


def _ramp(values, start, end):
    """Sample the uniform control clock without a search for each audio frame."""
    first, offset = divmod(start, _FRAME)
    ticks = np.arange(first, (end-1)//_FRAME + 2)
    points = np.take(values, ticks, mode="clip").astype("f")
    y = np.diff(points)[:, None] * _FRACTION
    y += points[:-1, None]
    return y.ravel()[offset:offset+end-start]


def _stereo(x, angle, depth, face=None, *, fidelity=False, report=(), ear_settings=ear.EarSettings()):
    ear_settings = ear.EarSettings.parse(ear_settings)
    original = angle
    level = ear.envelope(report, len(angle), ear_settings)
    angle, depth, weight = ear.focus(angle, depth, settings=ear_settings, level=level)
    focus = None
    if weight is not None:
        # Match the perceived level lost when rotating the KU100 towards the ear.
        # Full 19-degree shift measured ~0.55 dB lower; no trim at fixed bearings.
        focus = weight, np.abs(angle - original) * (.55 / 19.), ear_settings, level
        for row in report:
            start, end = (round(row[k]*HZ) for k in ("startSec", "endSec"))
            if weight[start:end].any():
                j = start + int(np.argmax(abs(angle[start:end])))
                row.update(earActive=True, degrees=round(float(angle[j]), 2), depth=round(float(depth[j]), 3))
    peak = 0.
    if fidelity or focus is not None:
        peak = max(float(x.max(initial=0.)), -float(x.min(initial=0.)))
    # Meter hot masters at a nominal -10.5 dBFS input peak, without normalizing playback.
    reference = .30 / max(.30, peak)
    if not fidelity:
        yield from _render_blocks(x, angle, depth, face, focus=focus, reference=reference)
        return
    from .script_detail import correction, with_headroom
    # Leave working space before the direction filters. Recover the level
    # only as far as the measured peaks of the entire stereo work allow.
    input_gain = .5/max(.5, peak)
    db = correction(x, angle, depth)
    gains = (10**(db/20.)-1.).astype("f")
    blocks = _render_blocks(x, angle, depth, face, gains, input_gain, focus=focus,
                            reference=reference / input_gain)
    yield from with_headroom(blocks, input_gain, BLOCK)


def _render_blocks(x, angle, depth, face, gains=None, input_gain=1., *, focus=None, reference=1.):
    if gains is not None:
        from .script_detail import shape
    if face is not None:
        from .script_presence import directivity
        face_gain = 1. - np.power(10., -face/20.)
    else:
        clock = np.arange(len(angle))*RATE/HZ
    # Direction can only reverse at a control knot. Detect the turns once,
    # keeping monotonic runs across plateaus and block boundaries.
    delta = np.diff(angle)
    moving = np.flatnonzero(delta)
    changes = moving[1:][np.diff(np.sign(delta[moving])) != 0] * _FRAME
    for start in range(0, len(x), BLOCK):
        end = min(start+BLOCK, len(x))
        active = focus is not None and focus[0][start//_FRAME:end//_FRAME+2].any()
        pad = ear.PAD if active else PAD
        left, right = start-pad, end+pad
        lo, hi = max(0, left), min(len(x), right)
        dry = np.pad(x[lo:hi], (lo-left, right-hi))
        if gains is not None:
            dry *= input_gain
            if gains[:, max(0,left//_FRAME):right//_FRAME+2].any():
                dry = shape(dry, gains, left, right, _ramp)
        if face is not None:
            az = _ramp(angle, left, right)
            near = _ramp(depth, left, right)
            if face_gain[max(0,left//_FRAME):right//_FRAME+2].any():
                directivity(dry, _ramp(face_gain, left, right))
        else:
            t = np.arange(left, right)
            az = np.interp(t, clock, angle)
            near = np.interp(t, clock, depth)
        turns = changes[(changes > left) & (changes < right)]-left
        y = _convolve(dry, az, near, bank=None, standing=None, route=None, turns=turns, fidelity=gains is not None)
        close = np.clip((near-.5)/.4, 0., 1.)
        y *= (1.-.22*close**2*(3.-2.*close))[:,None]
        if active:
            weight, trim, settings, control = focus
            level = _ramp(control, left, right) if isinstance(control, np.ndarray) else control
            y *= np.power(10., _ramp(trim, left, right) / 20.)[:, None]
            ear.finish(y, _ramp(weight, left, right), left, az, settings, reference=reference, level=level)
        y = y[pad:pad+end-start]
        if gains is None:
            peak = np.maximum(abs(y[:,0]), abs(y[:,1]))
            hot = peak > .84
            y[hot] *= ((.84+.14*np.tanh((peak[hot]-.84)/.14))/peak[hot])[:,None]
        yield y


def render_script(script, timeline, output, *, master=None, takes=None, side="left", classic=False,
                  flow=False, llm_port=None, sync=True, presence=True, fidelity=False,
                  ear_settings=ear.EarSettings()):
    """Return a text-free cue sheet and create a new 48 kHz stereo PCM24 WAV."""
    output = Path(output)
    if output.suffix.lower() != ".wav":
        raise ValueError("Choose a .wav output")
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Output already exists: {output}")
    if sum((classic, flow, llm_port is not None)) > 1:
        raise ValueError("Choose one staging mode")
    dialogue = []
    manifest, entries = _entries(script, timeline, classic, dialogue)
    if master is not None:
        if takes is not None:
            raise ValueError("Select either master or takes")
        x, spans = _master(entries, master)
    else:
        if any("startSec" in c or "endSec" in c for _, c, _ in entries):
            raise ValueError("Select --master for a timestamped timeline")
        x, spans = _assemble(entries, manifest, timeline, takes)
    steps = expression = face = None
    if not (classic or flow):
        from .staging import arrange
        cues = [row[3] for row in spans]
        times = [(a/RATE, b/RATE) for _, a, b, _ in spans]
        steps, mode = arrange(dialogue, cues=cues, times=times, llm_port=llm_port)
        if presence:
            from .script_presence import feelings, animate
            expression = feelings(dialogue, cues, steps, times)
    angle, depth, report = plan(spans, len(x), side, x, steps=steps, sync=sync, expression=expression)
    if steps:
        for row, step in zip(report, steps, strict=True):
            row.update(scene=step.scene, phase=step.action, planner=mode)
    for row, span, line in zip(report, spans, dialogue, strict=True):
        row["_explicit_whisper"] = span[3].whispered or situations.whispered(line["text"])
    if expression is not None:
        face = animate(angle, depth, report, expression)
    with tempfile.TemporaryDirectory(dir=output.parent) as folder:
        tmp = Path(folder)/"stereo.wav"
        with sf.SoundFile(str(tmp), "w", RATE, 2, subtype="PCM_24") as dst:
            for block in _stereo(x, angle, depth, face, fidelity=fidelity, report=report, ear_settings=ear_settings):
                dst.write(block)
        if os.name == "nt":
            tmp.rename(output)
        else:
            os.link(tmp, output)
    return report


def main():
    p = argparse.ArgumentParser(prog="sasayaki-script", description="台本から自動演出 / binaural script")
    p.add_argument("script")
    p.add_argument("timeline", nargs="?")
    p.add_argument("output", nargs="?")
    p.add_argument("--plan", action="store_true", help="Preview from TXT or lines JSON, no audio")
    p.add_argument("--tts-port", type=int, help="Create WAV from text via local Irodori")
    p.add_argument("--voice", help="Irodori voice name")
    group = p.add_mutually_exclusive_group()
    group.add_argument("--master", help="Original assembled mono WAV for a timestamped timeline")
    group.add_argument("--takes", help="Override the folder containing the individual WAV files")
    mode = p.add_mutually_exclusive_group()
    mode.add_argument("--classic", action="store_true", help="Use 0.9.7 staging")
    mode.add_argument("--flow", action="store_true", help="Use 0.9.9 staging")
    mode.add_argument("--llm-port", type=int, help="Send dialogue to a local scene planner")
    p.add_argument("--fidelity", action="store_true",
                   help="Adaptive whisper EQ, smooth tonal changes and reserve peak headroom")
    p.add_argument("--no-presence", dest="presence", action="store_false",
                   help="Disable emotion carry, head turns and subtle body motion")
    p.add_argument("--no-sync", dest="sync", action="store_false", help="Use 0.10.0 timing without audio cues")
    p.add_argument("--side", choices=("left", "right"), default="left")
    try:
        ear.add_options(p)
        args = p.parse_args()
        opts = dict(classic=args.classic, flow=args.flow, llm_port=args.llm_port, side=args.side, sync=args.sync,
                    presence=args.presence, fidelity=args.fidelity,
                    ear_settings=ear.EarSettings(args.intensity, args.whisper_boost))
        if args.plan or args.tts_port is not None:
            from .script_input import plan_script, render_text
            if args.output or args.master or args.takes:
                p.error("Use SCRIPT [OUTPUT] in text mode")
            if args.plan:
                if args.voice or args.tts_port is not None or args.classic or args.flow:
                    p.error("--plan uses scene staging without speech")
                result = plan_script(args.script, args.timeline, llm_port=args.llm_port, presence=args.presence)
            else:
                if not args.timeline:
                    p.error("Expected SCRIPT OUTPUT.wav --tts-port PORT")
                result = render_text(args.script, args.timeline, tts_port=args.tts_port, voice=args.voice, **opts)
        else:
            if not args.output or args.voice:
                p.error("Expected SCRIPT TIMELINE OUTPUT.wav or --plan or --tts-port")
            result = render_script(args.script, args.timeline, args.output,
                                   master=args.master, takes=args.takes, **opts)
    except (ValueError, OSError, RuntimeError) as exc:
        p.error(str(exc))
    print(json.dumps(result, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()

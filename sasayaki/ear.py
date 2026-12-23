"""Close-ear perspective and linked whisper lift on the original audio clock."""
from dataclasses import dataclass

import numpy as np

from .dsp import RATE
from .script_detail import _smooth, _unit

_FRAME = RATE // 100
_WINDOW = np.hanning(_FRAME)
# 24 ticks of detector support plus frame alignment and filter settling.
PAD = 32 * _FRAME


INTENSITIES = ("auto", "natural", "standard", "intimate")


@dataclass(frozen=True)
class EarSettings:
    intensity: str = "auto"
    whisper_boost: bool = True

    def __post_init__(self):
        if self.intensity not in INTENSITIES or type(self.whisper_boost) is not bool:
            raise ValueError("Invalid ear settings")

    @classmethod
    def parse(cls, data):
        if isinstance(data, cls):
            return data
        if isinstance(data, dict) and set(data) == {"intensity", "whisper_boost"}:
            return cls(**data)
        raise ValueError("Expected EarSettings")


def add_options(parser):
    parser.add_argument("--intensity", choices=INTENSITIES, default="auto",
                        help="Ear perspective (default: auto)")
    parser.add_argument("--no-whisper-boost", dest="whisper_boost", action="store_false",
                        help="Disable automatic quiet whisper lift")


# A single continuous parameter drives both depth and far-ear shading.
# 0 is the original F sound and also the fallback for plain audio.
LEVEL = {"natural": -1., "standard": 0., "intimate": 1., "auto": 0.}


def select(settings, scene, *, whispered=False, previous=None):
    if settings.intensity != "auto":
        return settings.intensity
    if whispered or scene in ("clean", "switched", "ear", "ear_care", "ear_effect"):
        return "intimate"
    if scene in ("aside", "told", "private", "secret"):
        return "standard"
    if scene in ("natural", "sleep", "bed", "closer", "settle", "farewell", "end", "hug", "comfort", "massage", "nursing", "approach", "leave"):
        return "natural"
    return previous or "standard"


def envelope(report, size, settings):
    """Smooth changes on the 100 Hz master clock, independent of render blocks."""
    if not report:
        return None
    track = np.empty(size)
    last, previous = 0, None
    for row in report:
        start, end = (round(row[k]*100) for k in ("startSec", "endSec"))
        if start - last > 250:
            previous = None
        cue = row["cue"]
        scene = row.get("scene")
        if scene in (None, "explicit", "chat"):
            scene = "natural" if cue in ("front", "care", "release") else cue
        mode = select(settings, scene, whispered=row.pop("_explicit_whisper", False),
                      previous=previous)
        row["earIntensity"] = mode
        row["earActive"] = False
        track[last:start] = LEVEL[previous or mode]
        track[start:end] = LEVEL[mode]
        last = end
        previous = None if cue in ("release", "front", "fetch") else mode
    track[last:] = LEVEL[report[-1]["earIntensity"]]
    if settings.intensity != "auto" or not np.any(track != track[0]):
        return float(track[0])
    return np.clip(_smooth(track, 18), -1., 1.)


def blend(previous, current, samples, size):
    if previous is None or previous == current:
        return None
    # Only bridge adjacent turns at an ear. New approaches already fade in.
    return LEVEL[previous] + (LEVEL[current] - LEVEL[previous]) * _unit(
        samples / max(1, min(size - 1, round(.32 * RATE))))


def focus(angle, depth, *, fixed_bearing=False, settings=EarSettings(), level=None):
    """Fade into ear contact only where bearing AND proximity agree."""
    # Back routes may end at +/-270. Never pull the rear arc through front.
    if fixed_bearing and abs(angle[0]) == 90. and np.all(angle == angle[0]):
        w = _unit((depth - .56) / .14)
    else:
        side = np.abs((angle + 180.) % 360. - 180.)
        w = _unit((32. - abs(side - 90.)) / 8.) * _unit((depth - .56) / .14)
    if not w.any():
        return angle, depth, None
    if level is None:
        level = LEVEL[settings.intensity]
    approach = w * (1. + .65 * np.minimum(level, 0.))
    if not fixed_bearing:
        # Approach by up to 19 degrees. Retain small bearing changes at the ear.
        shift = np.minimum(19., .95 * np.maximum(0., 90. - side))
        angle = angle + np.sign(angle) * shift * approach
    # Compress the last part of the approach gently instead of clipping motion.
    depth = depth + approach * np.minimum(.22, .95 * np.maximum(0., 1. - depth))
    return angle, depth, w


def finish(stereo, weight, start, angle, settings, *, reference=1., level=None):
    # Change the far ear only, on the existing path. No extra near-ear peak.
    if level is None:
        level = LEVEL[settings.intensity]
    if not np.isscalar(level) or level != 0:
        side = np.sin(np.deg2rad(angle))
        delta = (-4. * np.minimum(0., level) - 2.5 * np.maximum(0., level)) * weight
        for channel, sign in enumerate((1, -1)):
            stereo[:, channel] *= np.exp2(delta * np.maximum(0., sign * side) * (np.log2(10.)/20.))
    if settings.whisper_boost:
        lift(stereo, weight, start, reference=reference)


def _ahead(values, radius):
    windows = np.lib.stride_tricks.sliding_window_view(
        np.pad(values, radius, mode="edge"), 2 * radius + 1)
    return windows.max(axis=1)


def lift(stereo, weight, start, *, reference=1.):
    """In place on padded stereo. Measure 10 ms frames aligned to sample zero."""
    offset = (-start) % _FRAME
    count = (len(stereo) - offset) // _FRAME
    if not count or not weight.any():
        return
    frames = stereo[offset:offset + count * _FRAME].reshape(count, _FRAME, 2)
    power = (frames ** 2).mean(axis=1)
    level = 10 * np.log10(power.sum(axis=1) * reference**2 + 1.e-14)
    peak = 20 * np.log10(np.max(abs(frames), axis=(1, 2)) + 1.e-10)
    scaled = peak + 20 * np.log10(reference)

    # Use the stronger ear for spectral detection, never sum antiphase PCM.
    voice = frames[np.arange(count), :, power.argmax(axis=1)]
    spec = abs(np.fft.rfft(voice * _WINDOW)) ** 2
    body = spec[:, 2:45].sum(axis=1) / (spec[:, 1:].sum(axis=1) + 1.e-20)
    confidence = (_unit((level + 72.) / 15.) * _unit((body - .07) / .34)
                  * _unit((23. - scaled + level) / 10.))
    sustain = _unit((_smooth(confidence, 14) - .18) / .53)
    quiet = _unit((-25. - _ahead(level, 7)) / 18.) * _unit((-12. - _ahead(scaled, 7)) / 16.)
    db = _smooth(6. * sustain * quiet, 10)
    # A breathy phrase can be quiet between narrow syllable peaks. A peak
    # detector alone misses it. Require a sustained speech band and a high
    # crest factor, and taper before a loud syllable. Keep the legacy 6 dB
    # maximum by choosing one curve rather than adding the two boosts.
    breath = confidence * _unit((scaled - level - 5.) / 3.)
    strength = _unit((_smooth(breath, 14) - .32) / .44)
    soft = _unit((-15. - _smooth(level, 12)) / 11.)
    phrase = _smooth(2.5 * strength * soft, 9)
    phrase *= _unit((-1.8 - _ahead(peak, 6)) / 3.5)
    # Protect peaks at actual working level, even with a quieter reference.
    db *= _unit((-11. - _ahead(peak, 4)) / 9.)
    db = np.maximum(db, phrase)
    centers = offset + _FRAME // 2 + np.arange(count) * _FRAME
    curve = np.interp(np.arange(len(stereo)), centers, db) * weight
    stereo *= np.exp2(curve * (np.log2(10.)/20.))[:, None]

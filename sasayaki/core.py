"""One moving sound source, one stateful session per conversation."""
from pathlib import Path
import math

import numpy as np
import soxr

from .dsp import RATE, _convolve, _filters
from .gesture import gesture_for, hold_position
from .position import placement, travel_route

# Azimuth clockwise from the listener, proximity, room contribution.
POSES = {
    "front": (0, 0., 0.), "near": (0, .50, 0.), "far": (0, -.48, .5),
    "back": (180, -.32, .32),
    "left-ear": (-90, .94, 0.), "right-ear": (90, .94, 0.),
    "left-side": (-70, -.34, .85), "right-side": (70, -.34, .85),
    "left-close": (-55, .50, 0.), "right-close": (55, .50, 0.),
}
POSITIONS = tuple(POSES)
BLOCK = RATE*2
PAD = 6144  # exceeds FIR support + the longest reflection path


def _mono(samples):
    x = np.asarray(samples)
    if x.dtype.kind != "f" or x.ndim not in (1, 2) or not len(x):
        raise ValueError("Expected nonempty floating-point PCM")
    if x.ndim == 2:
        if x.shape[1] not in (1, 2):
            raise ValueError("Only mono and stereo input are supported")
        x = x.mean(axis=1)
    x = np.ascontiguousarray(x, dtype="f")
    if not np.isfinite(x).all() or np.max(np.abs(x)) > 1.001:
        raise ValueError("Use finite normalized PCM in [-1, 1]")
    return x


def _bank(path):
    if path is None or path == "synthetic":
        return path
    p = Path(path).resolve()
    if p.suffix.lower() != ".npy" or p.stat().st_size > 1_000_000:
        raise ValueError("Expected a 48 kHz .npy HRIR table under 1 MB")
    _filters(p)
    return p


def _duration(size, voiced_end, seconds):
    if seconds is not None:
        if not math.isfinite(seconds) or seconds <= 0 or seconds > size/RATE + 1e-8:
            raise ValueError("Movement duration must be positive and fit in the clip")
        return max(1, round(seconds*RATE))
    end = voiced_end or size
    return max(1, min(round(12.2*RATE), end-min(round(.9*RATE), round(end*.35))))


def _trajectory(start, target, via):
    if start not in POSES or target not in POSES or via not in ("front", "back"):
        raise ValueError("Invalid position or route")
    a, near, room = POSES[start]
    b, dest, mix = POSES[target]
    route = None
    if a*b < 0:
        route = via
        if via == "back":
            b += 360 if a > 0 else -360
    elif abs(b-a) > 180:
        b += 360 if a > b else -360
    return a, b, near, dest, room, mix, route


def _blocks(read, size, voiced_end, start, target, via, seconds, bank, gesture=""):
    a, b, near, dest, room, mix, route = _trajectory(start, target, via)
    duration = _duration(size, voiced_end, seconds)
    for offset in range(0, size, BLOCK):
        n = min(BLOCK, size-offset)
        lo, hi = max(0, offset-PAD), min(size, offset+n+PAD)
        x = np.pad(read(lo, hi), (PAD-offset+lo, offset+n+PAD-hi))
        t = np.arange(offset-PAD, offset+n+PAD)
        p = np.clip(t/max(1, duration-1), 0., 1.)
        u = p*p*(3.-2.*p)
        angle = a+(b-a)*u
        # Retreat gently while crossing between ears.
        proximity = near+(dest-near)*u
        if route:
            proximity -= (1.2 if route == "back" else .88)*np.sin(np.pi*u)**2
        proximity += .055*np.sin(2*np.pi*t/(3.6*RATE))*np.maximum(0., proximity)
        if gesture:
            phase = np.clip(t / min(size - 1, RATE * 2.6), 0, 1)
            proximity += (.18 if gesture == "lean_in" else -.14) * np.sin(np.pi * phase)**2
        standing = room+(mix-room)*u if room or mix else None
        y = _convolve(x, angle, proximity, bank=bank, standing=standing, route=route)[PAD:PAD+n]
        # Linked soft ceiling. Don't normalize each block or each ear separately.
        peak = np.max(abs(y), axis=1)
        hot = peak > .84
        y[hot] *= ((.84+.14*np.tanh((peak[hot]-.84)/.14))/peak[hot])[:, None]
        yield y


def _last_voice(x):
    active = np.flatnonzero(abs(x) > .001)
    return int(active[-1])+1 if active.size else 0


def render(samples, rate=RATE, *, position="front", to=None, via="front",
           seconds=None, hrir=None):
    """Convert a complete utterance to (frames, 2) float32 at 48 kHz."""
    return _render(samples, rate, position, to, via, seconds, hrir, "")


def _render(samples, rate, position, to, via, seconds, hrir, gesture):
    x = _mono(samples)
    if not 8000 <= rate <= 192000:
        raise ValueError("Supported input rates: 8000–192000 Hz")
    if rate != RATE:
        x = soxr.resample(x, rate, RATE)
    if not len(x):
        raise ValueError("Clip too short")
    chunks = _blocks(lambda a,b: x[a:b], len(x), _last_voice(x), position,
                     position if to is None else to, via, seconds, _bank(hrir), gesture)
    return np.concatenate(list(chunks))


class Scene:
    """Render successive TTS utterances. State is local to this object."""
    def __init__(self, position="front", *, hrir=None, gestures=True):
        if position not in POSES:
            raise ValueError("Unknown position")
        self.position = position
        self.side = "left" if position.startswith("left") else "right"
        self.hrir = _bank(hrir)
        self.gestures = gestures
        self.last_gesture = ""
        self._rest = 0
        self._still = False
        self._pending = None

    def resolve(self, request):
        move = placement(request)
        if not move:
            return self.position
        side = {"左": "left", "右": "right",
                "opposite": "right" if self.side=="left" else "left"}.get(move.side, self.side)
        if move.kind in ("stand", "side", "ear"):
            return side+"-"+{"stand":"side", "side":"close", "ear":"ear"}[move.kind]
        if move.kind == "reset":
            return "front"
        if self.position.startswith(("left-", "right-")):
            if move.kind == "far":
                return side+"-side"
            return side+("-close" if self.position.endswith("-side") else "-ear")
        return "near" if move.kind == "near" else "far"

    def render(self, samples, rate=RATE, *, request="", reply="", to=None, via=None,
               seconds=None, commit=True):
        """Use commit=False to preview. Call commit() after successful playback."""
        target = self.resolve(request) if to is None else to
        route = via or travel_route(request) or "front"
        self._pending = None
        still = hold_position(request, self._still)
        gesture = ""
        if (self.gestures and reply and not still and not self._rest
                and self.position == target == "front" and to is None
                and not placement(request) and len(samples) >= .9 * rate):
            gesture = gesture_for(request, reply)
        y = _render(samples, rate, self.position, target, route, seconds, self.hrir, gesture)
        self._pending = (target, still, gesture)
        if commit:
            self.commit(target)
        return y

    def commit(self, target):
        if target not in POSES:
            raise ValueError("Unknown position")
        if self._pending and self._pending[0] == target:
            _, self._still, self.last_gesture = self._pending
            self._rest = 2 if self.last_gesture else max(0, self._rest - 1)
        else:
            self.last_gesture = ""
        self._pending = None
        self.position = target
        if target.startswith(("left-", "right-")):
            self.side = target.split("-")[0]

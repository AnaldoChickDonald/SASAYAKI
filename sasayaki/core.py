"""One moving sound source, one stateful session per conversation."""
from pathlib import Path
from time import monotonic

import math

import numpy as np
import soxr

from .character import FADE, PROFILES, character_cue, character_name, continues
from .tuning import Tuning
from .dsp import RATE, _convolve, _filters
from .timing import quiet_onset
from .gesture import (_APPROACH, follow_up, next_tone, MOTIONS, blocks_gesture, gesture_for, hold_position, is_secret,
                      motion_name, spatial_instruction, validate_gesture, whisper_preference)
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


def _blocks(read, size, voiced_end, start, target, via, seconds, bank, pulse=0., comfort=False,
            period=2.6, micro=0., trace=None):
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
        if pulse:
            phase = np.clip(t / max(1, min(size - 1, RATE * period)), 0, 1)
            proximity += pulse * np.sin(np.pi * phase)**2
        if micro:
            # Stay on the same bearing. Start and finish at the exact anchor.
            phase = np.clip(t / max(1, size - 1), 0., 1.)
            proximity += micro * np.sin(np.pi*phase)**2 * np.sin(2*np.pi*t/(RATE*3.1))
        if trace is not None:
            step = RATE // 25
            trace.extend(zip(angle[PAD:PAD+n:step].tolist(), proximity[PAD:PAD+n:step].tolist()))
        standing = room+(mix-room)*u if room or mix else None
        y = _convolve(x, angle, proximity, bank=bank, standing=standing, route=route)[PAD:PAD+n]
        if comfort and (near > .5 or dest > .5):
            # Both channels share the same envelope to preserve localization.
            close = np.clip((proximity[PAD:PAD+n] - .5) / .4, 0., 1.)
            y *= (1. - .22 * close**2 * (3. - 2.*close))[:, None]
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
    return _render(samples, rate, position, to, via, seconds, hrir, 0.)


def _render(samples, rate, position, to, via, seconds, hrir, pulse, comfort=False,
            period=2.6, micro=0., trace=None):
    x = _mono(samples)
    if not 8000 <= rate <= 192000:
        raise ValueError("Supported input rates: 8000–192000 Hz")
    if rate != RATE:
        x = soxr.resample(x, rate, RATE)
    if not len(x):
        raise ValueError("Clip too short")
    chunks = _blocks(lambda a,b: x[a:b], len(x), _last_voice(x), position,
                     position if to is None else to, via, seconds, _bank(hrir), pulse, comfort, period, micro, trace)
    return np.concatenate(list(chunks))


class Scene:
    """Render successive TTS utterances. State is local to this object."""
    def __init__(self, position="front", *, hrir=None, gestures=True, secret_side="left",
                 motion="normal", character="Natural", tuning=Tuning()):
        if position not in POSES:
            raise ValueError("Unknown position")
        self.position = position
        self.side = "left" if position.startswith("left") else "right"
        if secret_side not in ("left", "right"):
            raise ValueError("Choose left or right for secret_side")
        self._secret_side = self.side if position.startswith(("left-", "right-")) else secret_side
        self._visiting = False
        self.hrir = _bank(hrir)
        self.gestures = gestures
        self.last_gesture = ""
        self.motion = motion
        self.character = character
        self._visits_left = 0
        self._visit_until = 0.
        self.last_path = None
        self.tuning = Tuning.parse(tuning)
        self._repeat = ("", 0)
        self._turns_since = None
        self._still = False
        self._allow_whisper = True
        self._tone = ""
        self._until = 0.
        self.last_arrival = None
        self.last_quality = None
        self._pending = None

    @property
    def motion(self):
        return self._motion

    @motion.setter
    def motion(self, value):
        self._motion = motion_name(value)

    @property
    def character(self):
        return self._character

    @character.setter
    def character(self, value):
        self._character = character_name(value)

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

    def _plan(self, request, reply, to, gesture, duration):
        target = self.resolve(request) if to is None else to
        still = hold_position(request, self._still)
        hint = validate_gesture(gesture)
        profile = MOTIONS[self.motion]
        gesture = ""
        destination = target
        visiting = self._visiting
        directed = to is not None or placement(request) is not None
        free = (self.gestures and self.motion != "off" and not still and not directed
                and "そのまま" not in request and hint != "still"
                and (hint == "auto" or not blocks_gesture(request)))
        secret = hint == "secret" or (hint == "auto" and visiting and is_secret(reply))
        if (visiting and hint == "auto" and self._visits_left and monotonic() < self._visit_until
                and continues(reply, request)):
            secret = True
        if directed:
            visiting = False
        elif free and visiting and (reply or hint != "auto") and not secret and "ないで" not in request:
            # Only undo a spontaneous move. Never reset a listener-selected ear.
            destination = "front"
            visiting = False
        elif free and (reply or hint != "auto") and self.position == "front":
            cue = gesture_for(request, reply) if hint == "auto" else hint
            if hint == "auto":
                cue = character_cue(self.character, cue, reply, request)
            if cue == "secret" and duration >= .45:
                destination = self._secret_side + "-ear"
                visiting = True
                gesture = cue
            elif (cue != "secret" and duration >= .9
                  and (self._turns_since is None or self._turns_since >= profile.rest)):
                gesture = cue
        return target, still, gesture, destination, visiting

    def delivery(self, reply, *, request="", gesture="auto"):
        """Preview the intention. Actual duration gates are applied after synthesis."""
        _, _, cue, end, _ = self._plan(request, reply, None, gesture, math.inf)
        allow = whisper_preference(request, self._allow_whisper)
        primary = spatial_instruction(reply, request, self.position, end, cue, allow)
        if (not primary and self._tone and monotonic() < self._until
                and end == self.position and continues(reply, request)
                and (self._tone not in FADE.values() or not follow_up(reply, request))):
            return self._tone
        return primary

    def render(self, samples, rate=RATE, *, request="", reply="", to=None, via=None,
               seconds=None, commit=True, gesture="auto", delivery="", comfort=False):
        """Use commit=False to preview. Call commit() after successful playback."""
        route = via or travel_route(request) or "front"
        self._pending = None
        if not 8000 <= rate <= 192000:
            raise ValueError("Supported input rates: 8000–192000 Hz")
        plan = self._plan(request, reply, to, gesture, len(samples) / rate)
        automatic = gesture == "auto"
        target, still, gesture, destination, visiting = plan
        profile = MOTIONS[self.motion]
        arrival = None
        if (seconds is None and delivery == _APPROACH and destination.endswith("-ear")
                and destination != self.position):
            arrival = quiet_onset(samples, rate)
            seconds = arrival
        if destination != target and seconds is None:
            seconds = min(1.05, .65 * len(samples) / rate)
        lean, retreat, period, micro = PROFILES[self.character if automatic else "Natural"]
        pulse = {"lean_in": .18*lean, "ease_back": -.14*retreat}.get(gesture, 0.) * profile.scale
        # Micro-movements only accompany a permitted gesture, never during a hold.
        micro = micro * profile.scale if pulse and len(samples) >= rate*1.6 else 0.
        repeat = ("", 0)
        if automatic and pulse:
            last, count = self._repeat
            count = count if last == gesture and (self._turns_since or 0) <= 5 else 0
            pulse, period, micro = self.tuning.adjust(gesture, pulse, period, micro, count)
            repeat = (gesture, count+1)
        elif automatic and not gesture and self.position == destination == "front" and not still:
            repeat = self._repeat
        trace = []
        y = _render(samples, rate, self.position, destination, route, seconds, self.hrir,
                    pulse, comfort, period, micro, trace)
        path = dict(start=self.position, end=destination, route=route, seconds=len(y)/RATE,
                    points=trace, character=self.character)
        self._pending = (*plan, whisper_preference(request, self._allow_whisper),
                         next_tone(delivery) or FADE.get(delivery, ""), arrival, path, is_secret(reply), repeat)
        if commit:
            self.commit()
        return y

    def commit(self, target=None):
        """Commit the latest preview, or manually set an explicit position."""
        if target is not None and target not in POSES:
            raise ValueError("Unknown position")
        if self._pending and (target is None or self._pending[0] == target):
            (_, self._still, self.last_gesture, target, self._visiting,
             self._allow_whisper, self._tone, self.last_arrival, self.last_path, secret, self._repeat) = self._pending
            if self._tone not in FADE.values():
                self._until = monotonic() + 30
            if self._visiting and (self.last_gesture == "secret" or secret):
                self._visits_left = 2
                self._visit_until = monotonic() + 30
            else:
                self._visits_left = max(0, self._visits_left - 1) if self._visiting else 0
            # Count completed replies so a change of profile takes effect immediately.
            if self.last_gesture:
                self._turns_since = 0
            elif self._turns_since is not None:
                self._turns_since += 1
        elif target is None:
            raise ValueError("No preview to commit")
        else:
            self.last_gesture = ""
            self._tone = ""
            self.last_arrival = None
            self.last_path = None
            self._repeat = ("", 0)
            self._visiting = False
        self._pending = None
        self.position = target
        if target.startswith(("left-", "right-")):
            self.side = target.split("-")[0]
            self._secret_side = self.side

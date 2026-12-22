"""Transient frontal movement on a single TTS waveform. No second render."""
from dataclasses import dataclass

import numpy as np

from .dsp import RATE


@dataclass(frozen=True)
class Pose:
    kind: str
    degrees: float  # negative = left
    depth: float    # signed, relative to the existing front pose
    turn_db: float  # maximum off-axis treble loss


# Degrees, depth relative to the selected character, off-axis treble loss.
PROFILES = {
    "shy": (10., .84, 1.65),
    "sleepy": (12., .90, .85),
    "joy": (16., 1.06, 1.25),
    "follow": (15., 1.16, 1.15),
    "care": (13., .97, .95),
    "praise": (14., 1.08, 1.05),
    "tease": (12., .86, 1.30),
    "call": (10., .72, .80),
    "lean": (15., 1., 1.05),
}


def plan(x, kind, side, strength, period):
    """One voiced crest. Ignore leading/trailing silence and avoid a silent gap."""
    n = len(x)
    end = min(n, round(RATE*period))
    block = RATE // 50
    length = end // block
    if length < 6:
        return None
    level = np.mean((x[:length*block]**2).reshape(length, -1), axis=1)
    active = np.flatnonzero(level > level.max() * .001)
    if len(active) < 6:
        return None
    start = max(0, (active[0]-1)*block)
    finish = min(n-1, (active[-1]+3)*block)
    if finish-start < RATE*.45:
        return None
    # A short, voiced plateau keeps the turn from reversing on a single
    # syllable. Prefer an earlier beat for excitement, a later one for care.
    span = finish-start
    fraction, dwell = {
        "joy": (.44, .09), "call": (.45, .08), "tease": (.50, .10),
        "care": (.60, .18), "sleepy": (.61, .21), "follow": (.59, .19),
        "shy": (.52, .14),
    }.get(kind, (.55, .13))
    voiced = (active+.5)*block
    # Leave enough time on each side for a smooth approach and return.
    candidates = (voiced >= start+.25*span) & (voiced <= start+.78*span)
    if not candidates.any():
        return None
    # Prefer sustained speech over isolated transients next to a long gap.
    support = np.convolve((level > level.max()*.001).astype(float), np.ones(5), "same")
    score = abs(voiced - (start+fraction*span)) + (5-support[active])*.024*RATE
    peak = voiced[np.argmin(np.where(candidates, score, np.inf))]
    half = min(.5*dwell*RATE, .065*span)
    arrive, leave = peak-half, peak+half
    # Include both edges of the plateau exactly, even for very short lines.
    knots = np.concatenate((np.linspace(start, arrive, 32, endpoint=False),
                            [arrive], np.linspace(leave, finish, 33)))
    phase = np.interp(knots, [start, arrive, leave, finish], [0., .5, .5, 1.])
    angle, scale, turn = PROFILES[kind]
    pace = float(np.clip(span/(RATE*1.24), .65, 1.))
    ratio = abs(strength)/(.14 if strength < 0 else .18)
    # More depth at higher settings, but keep the bearing under 18 degrees.
    weight = min(ratio, 1. + .30*max(0., ratio-1.), 1.12)
    sign = -1 if side == "left" else 1
    pose = Pose(kind, sign*angle*pace*weight,
                float(np.clip(strength*scale*(.62+.38*pace), -.31, .34)),
                turn*pace*weight)
    return pose, knots, phase


def directivity(x, phase, pose):
    # Mouth facing the listener at the crest of a lean; a shy withdrawal
    # turns away at the crest instead. Symmetric FIR, no pitch or time change.
    if not pose.turn_db:
        return x
    off = np.sin((1 if pose.depth < 0 else 2)*np.pi*phase)**2
    t = np.arange(-32, 33)
    kernel = np.sinc(6600/RATE*t)*np.hanning(len(t))
    low = np.convolve(x, (kernel/kernel.sum()).astype("f"), "same")
    gain = (10**(-pose.turn_db*off/20)).astype("f")
    return low + (x-low)*gain


def presence(audio, motion):
    """Gently vary direct voice and early returns on the same time envelope."""
    pose, knots, phase = motion
    depth = np.tanh(pose.depth/.20)*np.sin(np.pi*phase)**2
    start, finish = int(knots[0]), int(knots[-1])
    db = np.where(depth >= 0, 3.15 * depth, 2.35 * depth)
    direct = np.power(10., db / 20.) - 1.
    room = -.035 * depth
    samples = np.arange(start, finish+1)
    y = audio.copy()
    y[start:finish+1] *= (1. + np.interp(samples, knots, direct).astype("f")[:,None])
    change = np.interp(samples, knots, room).astype("f")
    for ear, lag in enumerate((413, 583)):
        first = max(start, lag)
        y[first:finish+1, ear] += change[first-start:] * audio[first-lag:finish+1-lag, 1-ear]
    # Keep the same peak budget with one linked trim over the entire reply.
    peak = float(np.max(np.abs(y)))
    if peak > .98:
        y *= .98 / peak
    return y

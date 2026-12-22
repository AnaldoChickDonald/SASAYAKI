"""Find timing anchors in the finished mono performance, on a 10 ms clock.

Only an existing gesture can move. No event detector creates gestures, edits
samples, or chooses a side. All coordinates here are ticks from master zero.
"""
from dataclasses import dataclass
import numpy as np

from .dsp import RATE

HZ = 100
_FRAME = RATE // HZ


@dataclass(frozen=True)
class Phrasing:
    onset: int
    tail: int
    breath: tuple | None = None
    pause: tuple | None = None


def _runs(mask):
    diff = np.diff(np.r_[False, mask, False].astype(np.int8))
    return zip(np.flatnonzero(diff == 1).tolist(), np.flatnonzero(diff == -1).tolist())


def _breathy(block, levels):
    # A separated, modulated, quiet noise burst, followed by speech.
    # An unvoiced consonant, hiss, hum or quiet vowel alone is insufficient.
    if not 12 <= len(block) <= 72 or not -36 < np.median(levels) < -10:
        return False
    if np.max(levels) > -6 or np.ptp(np.percentile(levels, [15, 85])) < 3:
        return False
    voiced, airy = [], []
    for j in np.linspace(0, len(block)-4, 5, dtype=int):
        x = block[j:j+4].ravel()
        spectrum = abs(np.fft.rfft(x * np.hanning(len(x))))**2
        # 25 Hz bins. Reject rumble and high, narrow sibilants.
        total = spectrum.sum() + 1e-20
        airy.append(spectrum[12:240].sum() > .52*total and
                    spectrum[12:100].sum() > .12*total and spectrum.max() < .27*total)
        z = x.reshape(-1, 4).mean(axis=1)
        z -= z.mean()
        corr = np.correlate(z, z, "full")[len(z)-1:]
        voiced.append(corr[24:150].max() > .56*corr[0])
    return sum(airy) >= 3 and sum(voiced) <= 1


def measure(audio, start, end):
    """Estimate the quiet tail separately from the louder syllable onset."""
    n = (end-start)//_FRAME
    if n < 26:
        return None
    a = round(start*HZ/RATE)
    frames = audio[start:start+n*_FRAME].reshape(n, _FRAME)
    # No full-length spectrogram or copy of the master.
    power = np.einsum("ij,ij->i", frames, frames, dtype=np.float64)/_FRAME
    db = 10*np.log10(power+1e-14)
    peak = np.max(db)
    if not np.isfinite(peak) or peak < -76:
        return None
    # Ignore isolated clicks when establishing the reference level.
    ref = np.percentile(db[db >= peak-42], 85)
    noise = np.percentile(db, 8)
    if ref-noise < 11:
        return None
    floor = max(-89., ref-42., min(noise+6., ref-10.))
    active = db > floor
    for lo, hi in _runs(~active):
        if lo and hi < n and hi-lo < 5:
            active[lo:hi] = True
    runs = [(lo, hi) for lo, hi in _runs(active) if hi-lo >= 4]
    if not runs or sum(hi-lo for lo, hi in runs) < 12:
        return None
    onset, tail = runs[0][0], runs[-1][1]
    breath = pause = None
    for index, ((lo, hi), (next_lo, _)) in enumerate(zip(runs, runs[1:])):
        gap = next_lo-hi
        if lo-onset > 125:
            break
        if tail-next_lo < 20 or np.max(db[next_lo:min(n,next_lo+45)]) < ref-12:
            continue
        if (gap <= 55 and (index == 0 or lo-runs[index-1][1] >= 8)
                and _breathy(frames[lo:hi], db[lo:hi]-ref)):
            breath = (a+lo, a+hi)
            if index == 0:
                onset = next_lo
            break
        if (pause is None and 22 <= gap <= 135 and 16 <= hi-onset <= 120
                and np.max(db[onset:hi]) >= ref-12):
            pause = (a+hi, a+next_lo)
    return Phrasing(a+onset, a+tail, breath, pause)


def describe(phrase):
    if phrase is None:
        return {}
    notes = dict(onsetSec=phrase.onset/HZ, tailEndSec=phrase.tail/HZ)
    if phrase.breath:
        notes["possibleBreathSec"] = [t/HZ for t in phrase.breath]
    if phrase.pause:
        notes["pauseSec"] = [t/HZ for t in phrase.pause]
    return notes


def stage_motion(track, a, b, last, origin, target, phrase, prior, action, notes):
    """Time an invitation, a two-part approach or a spoken departure.

    Write only this line and its leading gap. Without usable sound anchors
    (including sync=False), fall back to clip times on the same timeline.
    """
    if a < last or b-a < 16 or origin[0]*target[0] < 0:
        return
    onset, tail = (phrase.onset, phrase.tail) if phrase else (a, b)
    if tail-onset < 16:
        onset, tail = a, b
    start, stop = onset, onset + round(.70*(tail-onset))
    middle = None
    if action == "farewell":
        start, stop = max(onset, tail-min(105, round(.52*(tail-onset)))), tail
    elif action == "nestle":
        # Allow the question to finish. Put the last third of the movement
        # in the pause after an acknowledgement, when one is audible.
        if 0 <= a-last <= 250:
            start = max(last, (prior.tail if prior else last)+12, onset-85)
            start = min(start, onset)
        if phrase and phrase.pause and onset+30 < phrase.pause[1] < tail-12:
            stop = phrase.pause[1]
        stop = max(stop, onset+10)
        if stop-start >= 55:
            middle = max(start+22, min(onset+12, stop-24))
    if not (last <= start < stop < b+1):
        return
    if start < a and not np.allclose(track[start:a], origin, atol=1e-6):
        return
    def sweep(lo, hi, src, dst):
        u = np.linspace(0., 1., hi-lo, endpoint=False)[:, None]
        track[lo:hi] = src + u*u*(3-2*u)*(dst-src)
    track[a:start] = origin
    if middle is not None:
        mid = origin + .69*(target-origin)
        sweep(start, middle, origin, mid)
        sweep(middle, stop, mid, target)
    else:
        sweep(start, stop, origin, target)
    track[stop:b] = target
    if phrase:
        notes.update(sync=action, motionWindowSec=[start/HZ, stop/HZ])


def align(track, a, b, last, origin, target, phrase, prior, kind, ramp, notes):
    """Replace one same-side sweep, before the shared smoothing filter.

    The entire interval outside the old ramp must be a plateau. In particular
    an earlier movement, overlap, or a timed return must never be overwritten.
    """
    if phrase is None or a < last or a-last > 250 or b-a < 36:
        return
    delta = abs(target[0]-origin[0])
    if delta < 9 and abs(target[1]-origin[1]) < .15:
        return
    if origin[0]*target[0] < 0 or kind in ("hold","cross","kiss","contact","ear_effect"):
        return
    # The Hann smoothing kernel reaches 420 ms in either direction. Leave
    # room for its shoulders, especially after a lingering final vowel.
    earliest = 0 if not last else (prior.tail if prior else last)+24
    width = round(min(94, 32+.80*delta))
    inward = abs(target[0]) > abs(origin[0])
    note = ""
    if phrase.breath and inward:
        u,v = phrase.breath
        # Put the middle of the sweep on the inhale, arrive on the next word.
        stop = min(phrase.tail-14, max(v+10, (u+v+width)//2))
        start = stop-width
        note = "breath"
    elif phrase.pause and (not inward or kind in ("work","ear_care","approach","confide")):
        u,v = phrase.pause
        # Hold the lead-in, glide in its pause, settle for the second phrase.
        stop = v+min(13, max(0, (width-(v-u))//2))
        start = max(u-10, stop-width)
        note = "pause"
    elif phrase.onset-earliest >= 14:
        stop = phrase.onset + (10 if inward else 20)
        start = stop-width
        note = "gap"
    elif last and prior and earliest > a:
        # No gap to borrow. Keep the previous ending and move a little later.
        start, stop = earliest, earliest+width
        note = "tail"
    else:
        return
    start = max(earliest, start, a-120, 0)
    minimal = max(22, round(delta*.85))
    stop = max(stop, start+minimal)
    stop = min(stop, b-14, phrase.tail-10)
    if stop-start < minimal:
        return
    if start < a and not np.allclose(track[start:a], origin, atol=1e-6):
        return
    finish = max(stop+1, a+ramp)
    if finish > b:
        return
    track[min(a,start):start] = origin
    u = np.linspace(0., 1., stop-start+1)[:, None]
    track[start:stop+1] = origin + u*u*(3-2*u)*(target-origin)
    track[stop:finish] = target
    notes.update(sync=note, motionWindowSec=[start/HZ, stop/HZ])

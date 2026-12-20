"""Find a quiet second phrase without assuming that the voice is whispered."""
import numpy as np


def quiet_onset(audio, rate):
    # 20 ms frames. Require a real pause, then a sustained level drop.
    x = np.asarray(audio, dtype=np.float32)
    if x.ndim == 2:
        x = x.mean(axis=1)
    step = round(rate * .02)
    n = len(x) // step
    if n < 55:
        return None
    energy = np.mean(x[:n*step].reshape(n, step)**2, axis=1)
    active = np.flatnonzero(energy > max(1e-8, energy.max() * .0001))
    if active.size < 24:
        return None
    # Leave time for the closing line. Skip initial silence and avoid long detours.
    for j in np.flatnonzero(np.diff(active) >= 7)[::-1]:
        onset = active[j+1]
        if not 32 <= onset <= min(250, n-18):
            continue
        before = active[max(0, j-30):j+1]
        after = active[j+1:j+26]
        if len(before) < 12 or len(after) < 10:
            continue
        level = np.percentile(energy[before], 70)
        if np.percentile(energy[after], 70) < .36 * level:
            return onset * step / rate
    return None

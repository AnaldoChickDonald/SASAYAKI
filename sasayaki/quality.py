"""Conservative, linked post-processing on a fresh 48 kHz stereo TTS buffer."""
import numpy as np

from .gesture import _EAR, _APPROACH
from .interference import FRAME, cleanup_name, suppress


def _whisper(y, power, approach):
    # Sample up to 24 voiced 40 ms windows from the intended part of the line.
    # Use the stronger channel to avoid cancellation at the listener's ear.
    n = len(power) // 8
    if n < 6:
        return "uncertain"
    levels = power[:8*n].reshape(n, 8, 2).mean(axis=1)
    energy = levels.max(axis=1)
    active = np.flatnonzero(energy > max(1e-7, energy.max() * .001))
    if len(active) < 6:
        return "uncertain"
    if approach:
        active = active[2*len(active)//3:]
    if len(active) < 6:
        return "uncertain"
    idx = active[np.linspace(0, len(active)-1, min(24, len(active)), dtype=int)]
    frames = y[:1920*n].reshape(n, 1920, 2)[idx, :, levels[idx].argmax(axis=1)]
    # Box-filter down to 8 kHz. Look for repeated glottal cycles at 75–440 Hz.
    frames = frames.reshape(len(idx), 320, 6).mean(axis=2)
    frames -= frames.mean(axis=1, keepdims=True)
    periodic = []
    for x in frames:
        corr = np.correlate(x, x, "full")[319:]
        periodic.append(corr[18:107].max() > .55 * corr[0])
    fraction = np.mean(periodic)
    if fraction >= .5:
        return "voiced"
    # Stationary hiss alone is insufficient evidence of whispered speech.
    loudness = energy[idx]
    if (fraction <= .30 and np.median(loudness) < .025
            and np.max(loudness) > 2 * np.min(loudness)):
        return "breathy"
    return "uncertain"


def _edge(y, levels, tail):
    # Inspect from the boundary inwards. Only suppress tiny detached bursts
    # with a long quiet gap and substantial speech elsewhere.
    if tail:
        y, levels = y[::-1], levels[::-1]
    hot = np.flatnonzero(levels[:24] > 1e-6)
    if not len(hot) or hot[0] > 1:
        return "clean"
    if (len(levels) >= 60 and np.max(levels[:3]) > .0004
            and np.max(levels[3:17]) < 1e-7 and np.count_nonzero(levels[17:] > 1e-4) >= 20):
        y[:4*FRAME] = 0
        return "isolated"
    if np.max(abs(y[:96])) < .004 and levels[0] < 1e-5:
        return "clean"
    length = min(len(y)//4, 720 if tail else 144)
    if length < 2:
        return "clean"
    y[:length] *= np.sin(np.linspace(0, np.pi/2, length))[:, None]**2
    return "fade"


def finish(y, delivery="", cleanup="normal"):
    """Mutate only the renderer-owned output. Never trim, boost or re-synthesize."""
    cleanup_name(cleanup)
    report = dict(head="clean", tail="clean", whisper="off", gain_db=0.)
    n = len(y)//FRAME
    if n < 2:
        if delivery in (_EAR, _APPROACH):
            report["whisper"] = "uncertain"
        return report
    # Keep any partial final frame aligned with the actual end of the waveform.
    def energy(samples):
        x = samples.reshape(n, FRAME, 2)
        return np.einsum("ijk,ijk->ik", x, x) / FRAME

    power = energy(y[:n*FRAME])
    levels = power.max(axis=1)
    if cleanup != "off":
        report["head"] = _edge(y, levels, False)
        end = levels if len(y) == n*FRAME else energy(y[-n*FRAME:]).max(axis=1)
        report["tail"] = _edge(y, end, True)
        count, leading = suppress(y, levels, .001 if cleanup == "strong" else .008)
        if count:
            report["interior"] = count
        if leading:
            report["head"] = "tone"
    if delivery in (_EAR, _APPROACH):
        report["whisper"] = _whisper(y, power, delivery == _APPROACH)
    # Fixed gain across the line retains the dynamics and interaural ratio.
    if n >= 24:
        loud = float(np.convolve(levels, np.ones(24)/24, "valid").max())
        limit = -10 if delivery == _EAR else -8
        if loud > 10**(limit/10):
            db = max(-3., limit - 10*np.log10(loud))
            y *= 10**(db/20)
            report["gain_db"] = round(float(db), 2)
    return report

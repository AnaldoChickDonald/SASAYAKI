"""Find detached tonal artifacts between speech groups in rendered 48 kHz audio."""
import numpy as np

FRAME = 240  # 5 ms
_WINDOW = np.hanning(4 * FRAME).astype("f")
_RAMP = np.sin(np.linspace(0, np.pi / 2, 2*FRAME, dtype="f"))**2
STRENGTHS = {"オフ": "off", "標準": "normal", "強め": "strong"}


def cleanup_name(value):
    if value not in STRENGTHS.values():
        raise ValueError("Choose off, normal or strong")
    return value


def _tone(block, *, leading=False):
    """Return the dominant frequency only for a strongly tonal, unvoiced island."""
    # Use one ear, selected by energy, to avoid phase cancellation in a downmix.
    ear = np.einsum("ij,ij->j", block, block).argmax()
    windows = np.lib.stride_tricks.sliding_window_view(block[:, ear], len(_WINDOW))[::2*FRAME]
    spectrum = np.abs(np.fft.rfft(windows * _WINDOW))**2  # 50 Hz bins
    energy = spectrum.sum(axis=1)
    strong = energy > .006 * energy.max()
    if np.count_nonzero(strong) < 5:
        return None
    power = spectrum[strong]
    weights = energy[strong]
    fractions = power / weights[:, None]
    peaks = fractions.argmax(axis=1)
    # Veto low fundamentals, broad noisy bursts and strong harmonics. A single
    # high spectral peak is common in speech, especially laughter and sibilants.
    # A sharp attack or a short room reflection can smear one boundary frame.
    low = fractions[:, :12].sum(axis=1)
    if (peaks.min() < 13 or low.mean() > .02 or low.max() > .10
            or low[1:-1].max() > .045):
        return None
    center = int(np.median(peaks))
    if not 14 <= center <= 80:
        return None
    # Allow a modest pitch sweep around the dominant band. Require very
    # different spectral evidence for a stationary beep and a wobbling tone.
    if np.ptp(peaks) <= 2:
        band = fractions[:, center-3:center+4].sum(axis=1)
        if (band.min() < .60 or band[1:-1].min() < .92
                or np.average(band, weights=weights) < .98):
            return None
    else:
        # Smooth, single pitch arches also occur in laughs and squeals.
        # Require two clearly separated bursts AND a sudden frequency jump.
        # Only a matched precursor is exempt from the two-burst condition.
        if not leading:
            strong_at = np.flatnonzero(energy > energy.max() * .04)
            pauses = np.flatnonzero(np.diff(strong_at) > 3)
            split = any(np.min(energy[strong_at[k]:strong_at[k+1]]) < energy.max()*.001
                        for k in pauses if k >= 2 and len(strong_at)-k >= 4)
            if not split or np.max(np.abs(np.diff(peaks))) < 5:
                return None
        band = fractions[:, max(12, center-7):center+12].sum(axis=1)
        if (center > 26 or np.ptp(peaks) > 12 or np.min(band) < .55
                or np.mean(band) < .89 or np.average(band, weights=weights) < .95
                or np.median(fractions.max(axis=1)) < .23):
            return None
    return center * 50


def _lower(y, start, end, floor):
    # Both channels follow the same envelope; preserve sample positions.
    lo, hi = start * FRAME, end * FRAME
    y[lo:hi] *= floor
    if lo:
        y[lo-len(_RAMP):lo] *= (1 - (1-floor)*_RAMP)[:, None]
    y[hi:hi+len(_RAMP)] *= (floor + (1-floor)*_RAMP)[:, None]


def suppress(y, levels, floor=.008):
    """Return (interior count, matching leading tone). Work only in quiet gaps."""
    if len(levels) < 100:
        return 0, False
    peak = float(levels.max())
    if peak < 1e-4:
        return 0, False
    active = np.flatnonzero(levels > max(1e-7, peak * 1e-5))
    # At least 75 ms of quiet on each side. Do not process a standalone tone.
    breaks = np.flatnonzero(np.diff(active) >= 16)
    tones = []
    for left, right in zip(breaks, breaks[1:]):
        if left+1 < 25 or len(active)-right-1 < 25:
            continue
        start, end = int(active[left+1]), int(active[right])+1
        if not 14 <= end-start <= 110 or levels[start:end].max() < peak * .015:
            continue
        freq = _tone(y[start*FRAME:end*FRAME])
        if freq is not None:
            _lower(y, start, end, floor)
            tones.append(freq)
    # An identical chirp may precede the first syllable. Never use this
    # broader leading-edge rule without corroboration inside the same line.
    if tones and active[0] <= 1:
        end = int(active[breaks[0]])+1
        if 14 <= end <= 60:
            freq = _tone(y[:end*FRAME], leading=True)
            if freq is not None and any(abs(freq-f) <= 100 for f in tones):
                _lower(y, 0, end, floor)
                return len(tones), True
    return len(tones), False

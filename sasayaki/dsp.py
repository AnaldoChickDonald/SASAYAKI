"""Directional FIR rendering, close-field EQ and short room reflections."""
from functools import lru_cache
from pathlib import Path

import numpy as np

RATE = 48000


def _synthetic():
    """Analytic approximation. No measurements or speaker samples required."""
    # Table index 90 faces the left ear. Delays share the measured bank's
    # 25-sample reference and keep the leading ear in time with the source.
    a = np.deg2rad(np.arange(360))
    side = np.sin(a)[:, None, None] * np.array([-1., 1.])[None, :, None]
    shadow = np.maximum(side, 0.)
    rear = np.maximum(-np.cos(a), 0.)[:, None, None]
    delay = 25 + 30.5 * shadow
    t = np.arange(128)[None, None, :] - delay
    window = np.where(abs(t) <= 18, .5 + .5*np.cos(np.pi*t/18), 0.)
    def fir(fraction):
        f = fraction*np.sinc(t*fraction)*window
        return f/f.sum(axis=-1, keepdims=True)
    # Head shadow, pinna high-frequency roll-off behind the listener.
    mix = .72*shadow
    response = (1-mix)*fir(1.) + mix*fir(.17)
    response = (1-.5*rear)*response + .5*rear*fir(.32)
    return (response * 10**(-.32*shadow)).astype("f")


@lru_cache(maxsize=3)
def _filters(bank):
    if bank is None:
        bank = Path(__file__).with_name("ku100_025_48k.npy")
    h = _synthetic() if bank == "synthetic" else np.load(Path(bank), allow_pickle=False)
    if not isinstance(h, np.ndarray) or h.shape != (360, 2, 128) or h.dtype.kind != "f":
        raise ValueError("Expected a floating-point (360, 2, 128) HRIR table")
    h = h.astype("f", copy=True)
    norm = np.linalg.norm(h, axis=(1, 2), keepdims=True)
    if not np.isfinite(norm).all() or np.any(norm < 1e-10):
        raise ValueError("Missing or non-finite HRIR data")
    h /= norm
    # Broad colour correction and close-ear warmth.
    eq = [-.51,-.4,-.3,-.2,-.11,-.03,.03,.08,.11,.14,.18,.28,.34,.29,
          .16,0,-.14,-.13,.36,1.69,2,2,2,2,2,2,2,2,2,2,2,1.54,.28,-1.01,-2.05,-2.73,-3.1]
    freq = np.fft.rfftfreq(2048, 1/RATE)
    q = np.interp(freq, np.geomspace(125, 15000, len(eq)), eq)
    warm = q + 5/(1+(freq/530)**2) - 1.6*freq**2/(freq**2+4200**2)
    def fir(db):
        return (np.fft.fftshift(np.fft.irfft(_gain(db)))[512:1537]*np.hanning(1025)).astype('f')
    return h, fir(q), fir(warm)



def _gain(db):
    return 10 ** (db / 20)



@lru_cache(maxsize=1)
def _passing_filters(bank):
    """Accentuate the front/back presence contrast only while passing."""
    h = _filters(bank)[0]
    # Symmetric bandpass: retain the measured interaural delay and phase.
    t = np.arange(-24, 25)
    def lowpass(hz):
        w = 2*hz/RATE
        return w*np.sinc(w*t)
    band = ((lowpass(5200)-lowpass(2200))*np.hanning(len(t))).astype("f")
    result = h.copy()
    for i in range(360):
        facing = np.cos(np.deg2rad(i))
        db = (1.2 if facing > 0 else -2.6) * facing**2
        for c in (0, 1):
            result[i,c] += (_gain(db)-1)*np.convolve(h[i,c], band, "same")
    return result


# The two length-1025 linear-phase EQ filters share the same input.
# Overlap-save in small batches keeps the transforms in cache. A frame
# contributes exactly N - (taps - 1) samples without circular wraparound.
_EQ_SIZE = 8192


@lru_cache(maxsize=3)
def _eq_spectra(bank):
    _, base, warm = _filters(bank)
    return np.fft.rfft(np.stack((base, warm)), n=_EQ_SIZE)


def _equalize(x, bank, blend):
    half = len(_filters(bank)[1]) // 2
    stride = _EQ_SIZE - 2 * half
    pad_end = half + (-len(x)) % stride
    frames = np.lib.stride_tricks.sliding_window_view(
        np.pad(x, (half, pad_end)), _EQ_SIZE)[::stride]
    spectrum = np.fft.rfft(frames)
    base, warm = _eq_spectra(bank)

    def filtered(kernel):
        block = np.fft.irfft(spectrum * kernel, n=_EQ_SIZE)
        return block[:, 2 * half:].reshape(-1)[:len(x)]

    normal = filtered(base)
    if not blend.any():
        return normal
    return normal + (filtered(warm) - normal) * blend


def _convolve(x, angle, near, *, bank, standing, route):
    h = _filters(bank)[0]
    passing = route in ("front","back")
    if passing:
        h = _passing_filters(bank)
    # Only convolve the contiguous region traversing each one-degree sector.
    y = np.zeros((len(x), 2), dtype='f')
    ascending = angle[-1]>=angle[0]
    axis = angle if ascending else -angle
    # Front crossings use a continuous axis through zero, e.g. -90 to +90.
    for i in range(int(np.floor(angle.min())), int(np.floor(angle.max()))+2):
        center = i if ascending else -i
        first, last = np.searchsorted(axis,[center-1,center+1])
        if first==last:
            continue
        use = slice(first,last)
        lo, hi = max(0, first-128), last+128
        weight = 1-np.abs(angle[use]-i)
        for c in (0, 1):
            y[use,c] += np.convolve(x[lo:hi], h[-i%360,c])[first-lo+25:last-lo+25]*weight
    side = np.sin(np.deg2rad(angle))
    positive = np.maximum(near, 0)
    negative = np.maximum(-near, 0)
    for c in (0, 1):
        far = np.maximum(side*(1-2*c), 0)
        if far.any():
            y[:,c] *= _gain(far * (-22 * positive + 4 * negative))
        y[:,c] = _equalize(y[:,c], bank, positive)
    if negative.any():
        y *= _gain(-4 * negative)[:,None]
    # Front and rear have similar left/right balance. Keep the front clear,
    # with slightly later, more diffuse returns behind the listener.
    room = np.maximum(0, 1 - 2*np.abs(side)) * (1-np.clip(near, 0, 1))
    if passing and route == "back":
        rear = np.maximum(0., -np.cos(np.deg2rad(angle)))**2
        room *= 1-rear
        for c, lag in enumerate((731, 953)):
            y[lag:, c] += .105*rear[lag:]*y[:-lag, 1-c]
    for c, lag in enumerate((413, 583)):
        y[lag:, c] += .045*room[lag:]*y[:-lag, 1-c]
    if negative.any():
        for lag, gain in [(619,.095),(1101,.06),(1713,.035)]:
            y[lag:] += y[:-lag,::-1]*gain*negative[lag:,None]
    if standing is not None:
        # A nearby wall and floor return some of the voice to both ears.
        # Feed the taps from a dry copy so they cannot build up recursively.
        dry = y.copy()
        for lag, gain, swap in ((379,.16,False), (823,.21,True), (1337,.12,False),
                                (1991,.105,True), (2843,.065,True)):
            src = dry[:-lag,::-1] if swap else dry[:-lag]
            y[lag:] += src * (gain*standing[lag:,None])

    if standing is not None:
        # Apply the distance change after mixing early reflections.
        y *= _gain(-4.5*standing[:,None])
    return y

"""Offline whisper EQ and linked peak handling for KU100 script exports."""
from functools import lru_cache
import tempfile

import numpy as np
import soxr

from .dsp import RATE, _filters, _fidelity_filters
from .script_sync import HZ

_FRAME = RATE // HZ


def _smooth(values, radius):
    # Centered windows on the master clock. No lag, even across render blocks.
    win = np.hanning(radius*2+1)
    return np.convolve(np.pad(values, radius, mode="edge"), win/win.sum(), "valid")


def _unit(x):
    v = np.clip(x, 0., 1.)
    return v*v*(3.-2.*v)


def _analysis(x, angle, depth):
    """Confidence in sustained airy speech, not a binary voice classifier.

    Evaluate overlapping 20 ms windows, in bounded batches. A loud hiss,
    a tone, digital silence or an isolated mouth click should not get a lift.
    """
    n = len(angle)
    bands = np.empty((2, 2, n))
    window = np.hanning(2*_FRAME).astype("f")
    features = np.empty((4, n))
    for start in range(0, n, 512):
        end = min(start+512, n)
        lo, hi = (start-1)*_FRAME, end*_FRAME
        chunk = x[max(lo,0):hi]
        pad = max(0,-lo)
        clip = np.pad(chunk, (pad, hi-lo-len(chunk)-pad))
        frames = np.lib.stride_tricks.sliding_window_view(clip, len(window))[::_FRAME]
        power = abs(np.fft.rfft(frames*window))**2
        bands[:, :, start:end] = _predict(power, angle[start:end], depth[start:end])
        # 50 Hz bins: require both a voice body and some broadband breath.
        whole = power[:, 2:300].sum(1) + 1.e-20
        features[:, start:end] = (
            10*np.log10(whole/(.1875*len(window)**2)),
            power[:, 2:300].max(1)/whole,
            power[:, 5:50].sum(1)/whole,
            power[:, 80:260].sum(1)/whole)
    level, tone, body, air = features
    # Exclude the room/noise floor. Do not open gain between phrases.
    gate = _unit((level-max(-68., level.max()-53.))/14.)
    diffuse = _unit((.47-tone)/.30)*_unit((body-.07)/.32)
    bright = 10*np.log10(air+1.e-20)
    evidence = gate*diffuse*_unit((bright+43.)/16.)
    # Reject brief impulses and avoid boosting already bright consonants.
    sustain = _unit((_smooth(evidence, 10)-.25)/.57)
    protect = 1.-_unit((bright+13.)/10.)
    return _smooth(sustain*protect*gate, 7), bands


@lru_cache(maxsize=1)
def _colour():
    """Joint power responses after the original fidelity EQ.

    Use combined ear power. Never smooth the measured impulse responses,
    ear delays, positions, motion times or the room returns themselves.
    """
    h = _fidelity_filters()
    _, normal, warm = _filters(None)
    # Match 50 Hz bins of the 20 ms analysis window without truncating
    # the 1025-tap output EQ.
    fft = 4*_FRAME
    pair = abs(np.fft.rfft(h, fft)[..., :496:2])**2
    side = -np.sin(np.deg2rad(np.arange(len(h))))[:, None]
    far = np.maximum(0., side*np.array([1., -1.]))
    base, close = np.fft.rfft(np.stack([normal, warm]), fft)[:, :496:2]
    rows = []
    for depth in np.linspace(0., 1., 5):
        atten = 10**(-2.2*depth*far)
        power = (pair*atten[..., None]).sum(1) * abs(base+depth*(close-base))**2
        rows.append(power.astype("f"))
    return np.stack(rows)


def _predict(power, angle, depth):
    table = _colour()
    a = -np.asarray(angle)
    z = np.clip(depth, 0., 1.)*(len(table)-1)
    i, j = np.floor(a).astype(int), np.floor(z).astype(int)
    u, v = (a-i).astype("f")[:, None], (z-j).astype("f")[:, None]
    def at(row):
        return (1-u)*table[row, i%360] + u*table[row, (i+1)%360]
    response = at(j)*(1-v) + at(np.minimum(j+1, len(table)-1))*v
    # Keep movement independent of phonemes. Separately estimate colour
    # where this particular breath carries energy, relative to 300–2000 Hz.
    def band(lo, hi):
        h, p = response[:, lo:hi], power[:, lo:hi]
        typical = h.mean(1)
        weighted = ((h*p).sum(1)+1.e-20)/(p.sum(1)+1.e-20)
        return np.array([typical, weighted])
    mid = band(6, 40)
    return 10*np.log10(np.array([band(88, 140), band(156, 248)])/mid)


def correction(x, angle, depth):
    """Return two shared EQ curves in dB on the unchanged 100 Hz clock."""
    breath, bands = _analysis(x, angle, depth)
    targets = []
    support = _smooth(breath, 12) + .05
    for (band, measured), max_lift in zip(bands, (.8, 1.8)):
        slow = _smooth(band, 24)
        # Only correct fast deviations in colour during a move. Deliberate
        # changes in distance and face orientation keep their original shape.
        motion = np.clip(.82*(slow-band), -.9, .9)
        error = _smooth(breath*np.clip(measured, -5., 3.), 12)
        air = breath * np.clip(-.65*error/support, -.75, max_lift)
        targets.append(_smooth(np.clip(motion+air, -1., max_lift), 3))
    return np.array(targets)


@lru_cache(maxsize=1)
def _bands():
    # Two broad, overlapping zero-phase bands. Apply them to mono, ahead
    # of the head filters so both ears receive the same source.
    t = np.arange(-40, 41)
    def low(hz):
        v = 2*hz/RATE
        taps = np.sinc(t*v)*np.hanning(len(t))
        return taps/taps.sum()
    lo, mid, hi = (low(hz) for hz in (3900, 7300, 14000))
    return (mid-lo).astype("f"), (hi-mid).astype("f")


def shape(dry, gains, start, end, ramp):
    result = dry.copy()
    for kernel, gain in zip(_bands(), gains):
        result += np.convolve(dry, kernel, mode="same") * ramp(gain, start, end)
    return result


def with_headroom(blocks, input_gain, block_size):
    """Apply a single constant gain to the entire take, with no peak shaping.

    Stage the unlimited float render once, spilling large works to temporary
    storage. Meter both PCM samples and 4x interpolated peaks continuously.
    """
    peak = 0.
    meter = soxr.ResampleStream(RATE, 4*RATE, 2, dtype="float32", quality="HQ")
    with tempfile.SpooledTemporaryFile(max_size=16*1024**2) as temp:
        for block in blocks:
            data = np.ascontiguousarray(block, dtype="f")
            peak = max(peak, float(np.max(abs(data), initial=0.)))
            up = meter.resample_chunk(data)
            peak = max(peak, float(np.max(abs(up), initial=0.)))
            temp.write(memoryview(data).cast("B"))
        tail = meter.resample_chunk(np.empty((0,2), dtype="f"), last=True)
        peak = max(peak, float(np.max(abs(tail), initial=0.)))
        gain = min(1./input_gain, .83/max(peak, 1.e-12))
        temp.seek(0)
        while chunk := temp.read(block_size*8):
            yield np.frombuffer(chunk, dtype="f").reshape(-1,2) * np.float32(gain)

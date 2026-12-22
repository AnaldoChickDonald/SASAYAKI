"""Exercise waveform preservation and direction-dependent EQ without personal media."""
import unittest

import numpy as np
import soxr

from sasayaki.dsp import RATE
from sasayaki.script import _render_blocks, _stereo
from sasayaki.script_detail import correction, with_headroom


class WhisperDetailTests(unittest.TestCase):
    def test_sustained_airy_sound_not_hiss_tones_or_clicks(self):
        t = np.arange(RATE)/RATE
        noise = np.random.default_rng(1).standard_normal(RATE)
        window = np.hanning(23)
        soft = np.convolve(noise, window/window.sum(), "same")
        breath = (soft+.09*noise)*.1*np.sin(np.pi*t)**2
        a, b = np.full(101, -20.), np.full(101, .45)
        changes = correction(breath.astype("f"), a, b)
        self.assertGreater(changes[1].max(), .5)
        self.assertLessEqual(changes.max(), 1.801)
        self.assertLess(abs(np.diff(changes)).max(), .3)
        click = np.zeros_like(t)
        click[2000] = .9
        for other in [noise*.02, breath*.0001, click, np.sin(620*np.pi*t),
                      np.sin(18000*np.pi*t), np.zeros_like(t)]:
            np.testing.assert_allclose(correction(other.astype("f"), a, b), 0., atol=1.e-5)

    def test_peak_margin_is_global_and_linked(self):
        # A burst close to a block boundary must not duck or recolour the tail.
        t = np.arange(7200)/RATE
        x = .1*np.sin(2*np.pi*310*t)
        x[2190:3230] += 1.25*np.sin(2*np.pi*10000*t[2190:3230]+.4)
        y = np.stack([x, -.23*x], axis=1).astype("f")
        chunks = np.array_split(y, [2177, 2201, 3200, 6988])
        out = np.concatenate(list(with_headroom(chunks, 1., 1500)))
        gain = np.vdot(y,out)/np.vdot(y,y)
        self.assertLess(gain, .84)
        np.testing.assert_allclose(out, y*gain, atol=3.e-6)
        self.assertLess(abs(soxr.resample(out, RATE, 4*RATE)).max(), .832)
        # Quiet takes keep their gain, even when shorter than the filter delay.
        for block in [y[:5], np.zeros((17,2), dtype="f")]:
            np.testing.assert_array_equal(np.concatenate(list(with_headroom([block],1.,128))), block)

    def test_strong_exhale_preserves_wave_shape(self):
        t = np.arange(RATE)/RATE
        x = (.95*np.sin(620*np.pi*t)*np.sin(np.pi*t)**4).astype("f")
        a, b = np.full(101, -48.), np.full(101, .56)
        linear = np.concatenate(list(_render_blocks(x, a, b, None, np.zeros((2,101)))))
        protected = np.concatenate(list(_stereo(x, a, b, fidelity=True)))
        self.assertGreater(abs(linear).max(), 1.)
        self.assertLess(abs(protected).max(), .831)
        np.testing.assert_allclose(protected, linear*(protected.max()/linear.max()), atol=3.e-6)

    def test_brightness_during_motion(self):
        # Identical impulses sample the actual stereo filters every 10 ms.
        x = np.zeros(RATE*2, dtype="f")
        x[240::480] = .08
        az = 78*np.sin(np.linspace(-np.pi/2, 3*np.pi/2, 201))
        near = abs(az)/100+.15
        def measure(gains):
            y = np.concatenate(list(_render_blocks(x, az, near, None, gains)))
            power = (abs(np.fft.rfft(y.reshape(-1,480,2), axis=1))**2).sum(2)
            band = 10*np.log10(power[:,78:124].mean(1)/power[:,3:20].mean(1))
            return np.mean(np.diff(band)**2)**.5
        new = measure((10**(correction(x, az, near)/20)-1).astype("f"))
        self.assertLess(new, .8*measure(np.zeros((2,201))))

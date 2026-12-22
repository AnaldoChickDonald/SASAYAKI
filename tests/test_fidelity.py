"""Whisper detail must not trade ear direction or timing for brightness."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import soundfile as sf

from sasayaki.dsp import RATE, _filters, _fidelity_filters
from sasayaki.script import _stereo, render_script


class FidelityTest(unittest.TestCase):
    def test_common_correction_and_delay_at_every_angle(self):
        before = _filters(None)[0]
        after = _fidelity_filters()
        extra = (after.shape[-1] - before.shape[-1])//2
        f = np.fft.rfftfreq(1024, 1/RATE)
        # Undo the padding that _sectors crops. Any residual phase shift or
        # change in the L/R ratio would modify a localization cue.
        ratio = np.fft.rfft(after, 1024)/np.fft.rfft(before, 1024)
        ratio *= np.exp(2j*np.pi*f*extra/RATE)
        audible = f <= 16000
        np.testing.assert_allclose(ratio[:, 0, audible], ratio[:, 1, audible], atol=1.e-4)
        self.assertLess(abs(ratio[..., audible].imag).max(), 1.e-4)
        gain = 20*np.log10(abs(ratio))
        self.assertLess(abs(gain[..., f < 3000]).max(), .05)
        self.assertLess(gain.max(), 10.1)
        air = gain[..., (f >= 9000) & (f < 11000)].mean(axis=(1,2))
        self.assertGreater(air[0], 7)
        for i in (-70, 70):
            self.assertLess(air[i], 5)

    def test_render_keeps_arrival_and_side(self):
        for az in (0, -72, 72):
            x = np.zeros(RATE, dtype="f")
            x[RATE//2] = .03
            azimuth = np.full(101, float(az))
            depth = np.full(101, .95)
            def render(flag):
                return np.concatenate(list(_stereo(x, azimuth, depth, fidelity=flag)))
            y, z = render(False), render(True)
            # Compare delay in the speech band, independent of treble EQ.
            f = np.fft.rfftfreq(RATE, 1/RATE)
            old = np.fft.rfft(y, axis=0)
            new = np.fft.rfft(z, axis=0)
            indices = (f > 300) & (f < 2200)
            self.assertLess(abs(np.angle(new[indices]/old[indices])).max(), .005)
            power = np.mean(z**2, axis=0)
            ild = 10*np.log10(power[0]/power[1])
            if az:
                self.assertGreater(-np.sign(az)*ild, 15)
            else:
                self.assertLess(abs(ild), .6)

    def test_moving_across_blocks_and_silence(self):
        x = np.random.default_rng(43).normal(0, .35, RATE*3).astype('f')
        x[:RATE//2] = 0
        copy = x.copy()
        t = np.linspace(0, 1, 301)
        controls = (74*np.sin(8*t), .65+.31*np.cos(12*t), .5*t)
        y = np.concatenate(list(_stereo(x, *controls, fidelity=True)))
        with patch("sasayaki.script.BLOCK", RATE//3+123):
            z = np.concatenate(list(_stereo(x, *controls, fidelity=True)))
        np.testing.assert_allclose(y, z, atol=2e-6)
        np.testing.assert_array_equal(x, copy)
        self.assertLessEqual(abs(y).max(), .980001)
        self.assertLess(abs(y[:RATE//3]).max(), 1.e-6)

    def test_export_preserves_plan_and_default(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            lines, clips = root/"lines.json", root/"clips.json"
            lines.write_text('{"lines":[{"id":"a","text":"[kiss]"}]}', encoding="utf8")
            clips.write_text('{"clips":[{"id":"a","file":"take.wav"}]}', encoding="utf8")
            x = .05*np.sin(np.arange(RATE)*2*np.pi*9000/RATE)
            sf.write(root/"take.wav", x, RATE)
            out = [root/(s+".wav") for s in ("default","baseline","detail")]
            rows = [render_script(lines, clips, path, **kw)
                    for path, kw in zip(out, ({}, {"fidelity":False}, {"fidelity":True}))]
            self.assertEqual(rows[0], rows[2])
            a,b,c = (sf.read(path)[0] for path in out)
            np.testing.assert_array_equal(a,b)
            self.assertEqual(c.shape, a.shape)
            self.assertGreater(np.std(c), 2*np.std(a))

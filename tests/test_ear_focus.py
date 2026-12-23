"""Ear-only F perspective, linked lift, and continuity on the render clock."""
import unittest
from unittest.mock import patch

import numpy as np

from sasayaki import RATE, ear, render, script


class EarFocusTests(unittest.TestCase):
    def test_pose_and_return(self):
        # Front kiss, cheek, neck, lean, distant side and back stay put.
        a = np.array([0, 20, -38, 55, 70, 180, -66, 71, -86, 0.])
        d = np.array([.98, .95, .94, .55, -.34, .9, .71, .78, .94, .1])
        az, dep, w = ear.focus(a, d)
        np.testing.assert_array_equal(w, [0]*6 + [1]*3 + [0])
        np.testing.assert_array_equal(az[w == 0], a[w == 0])
        np.testing.assert_array_equal(dep[w == 0], d[w == 0])
        self.assertAlmostEqual(az[6], -85)
        self.assertAlmostEqual(dep[6], .93)
        self.assertTrue(89 < az[7] <= 90 and .98 < dep[7] <= 1)
        self.assertTrue(-90 < az[8] < -89)
        back = np.array([90., 180., 270.])
        fixed, _, w = ear.focus(back, np.full(3, .94), fixed_bearing=True)
        np.testing.assert_array_equal(fixed, back)
        np.testing.assert_array_equal(w, [1, 0, 1])

    def test_lift_is_linked_and_guarded(self):
        t = np.arange(RATE) / RATE
        x = .004 * np.sin(2*np.pi*800*t)
        for side in (1, -1):
            y = np.column_stack([x, -.09*x])[:, ::side].copy()
            y[24000] = [.72, -.34]
            ref = y.copy()
            ear.lift(y, (t < .8).astype(float), 0)
            np.testing.assert_allclose(y[4800:12000], ref[4800:12000]*10**.3, atol=1.e-8)
            np.testing.assert_array_equal(y[23520:24480], ref[23520:24480])
            np.testing.assert_array_equal(y[38400:], ref[38400:])
        for v in (x*0, x*.001, x*100, .002*np.sin(2*np.pi*10000*t)):
            y = np.column_stack([v, v])
            ref = y.copy()
            ear.lift(y, np.ones(len(t)), 0)
            np.testing.assert_array_equal(y, ref)

    def test_soft_phrase_boost_is_linked_and_bounded(self):
        rng = np.random.default_rng(123)
        x = np.convolve(rng.normal(size=RATE), np.ones(6)/6, mode="same")*.125
        original = np.column_stack((x, -.27*x))
        y = original.copy()
        ear.lift(y, np.ones(len(x)), 0)
        ratio = y.std()/original.std()
        self.assertGreater(ratio, 1.06)
        self.assertLessEqual(ratio, 10**(2.5/20))
        np.testing.assert_allclose(y[:, 1], -.27*y[:, 0], atol=1e-9)

    def test_non_ear_render_is_identical(self):
        x = np.random.default_rng(8).normal(0, .003, RATE).astype("f")
        for pos in ("front", "near", "left-close", "right-side", "back"):
            with patch("sasayaki.ear.focus", side_effect=AssertionError):
                render(x, position=pos)
        a = np.linspace(-38., 38., 101)
        d = np.full(101, .95)
        y = np.concatenate(list(script._stereo(x, a, d)))
        old = np.concatenate(list(script._render_blocks(x, a, d, None)))
        np.testing.assert_array_equal(y, old)

    def test_moving_whisper_across_uneven_blocks(self):
        t = np.arange(RATE*3+127) / RATE
        x = (.006*np.sin(2*np.pi*710*t) * (1+.8*np.sin(12*t))).astype("f")
        a = np.interp(np.arange(302), [0, 35, 240, 301], [0, 66, 72, 0])
        d = np.full(len(a), .75)
        for fidelity in (False, True):
            def run():
                return np.concatenate(list(script._stereo(x, a, d, fidelity=fidelity)))
            y = run()
            with patch("sasayaki.script.BLOCK", RATE//2+131):
                z = run()
            np.testing.assert_allclose(y, z, atol=2.e-6)
            self.assertEqual(len(y), len(x))
            self.assertGreater(y[RATE:2*RATE, 1].std(), .006)

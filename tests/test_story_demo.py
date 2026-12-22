"""Check the three public listening paths against the included dry recording."""
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

from examples.story_demo import STORY, build


class StoryDemoTests(unittest.TestCase):
    def test_three_workflows(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/"takes"
            cues = build(out)
            self.assertEqual([c["phase"] for c in cues], ["approach", "work", "check", "leave"])
            self.assertEqual(cues[1]["sync"], "pause")
            mono, rate = sf.read(STORY/"mono.wav")
            self.assertEqual((mono.ndim, rate, len(mono)), (1, 48000, round(9.18*48000)))
            for name in ("auto", "direct", "script"):
                file = name+".wav"
                x, r = sf.read(STORY/file)
                self.assertEqual((r, x.shape), (rate, (len(mono), 2)))
                self.assertTrue(np.isfinite(x).all() and .1 < abs(x).max() < 1)
                np.testing.assert_allclose(x, sf.read(out/file)[0], atol=2e-5)
                left, right = x[5*rate:7*rate].std(axis=0)
                if name == "auto":
                    self.assertGreater(left, right*4)
                    self.assertLess(abs(np.log(x[-rate//2:,0].std()/x[-rate//2:,1].std())), .15)
                elif name == "direct":
                    self.assertGreater(right, left*4)
                else:
                    self.assertGreater(left, right*4)
                    a, b = x[round(8.3*rate):].std(axis=0)
                    self.assertTrue(.9 < a/b < 1.1)

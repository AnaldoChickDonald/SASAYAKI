import unittest
from unittest.mock import patch

import numpy as np

from sasayaki import Scene, binaural_tts
from sasayaki.timing import quiet_onset


class TimingTests(unittest.TestCase):
    def test_drop_requires_pause_and_quieter_phrase(self):
        a = np.full(16000, .1)
        x = np.r_[a, np.zeros(3200), a*.25]
        self.assertEqual(quiet_onset(x, 16000), 1.2)
        for samples in (a, np.r_[a, a*.25], np.r_[a, np.zeros(3200), a], x*0):
            self.assertIsNone(quiet_onset(samples, 16000))
        scene = Scene()
        speak = binaural_tts(lambda text, **kw: (x, 16000), scene=scene, acting=True)
        speak("ここだけの話、実はね、君の分も取ってあるんだ。")
        self.assertEqual(scene.last_arrival, 1.2)

    def test_ear_level_linked(self):
        x = .05*np.sin(np.arange(24000)*.08)
        for pos in ("left-ear", "right-ear", "front"):
            scene = Scene(position=pos)
            y = scene.render(x)
            z = scene.render(x, comfort=True)
            np.testing.assert_allclose(z, y*(1 if pos=="front" else .78), atol=1e-6)

    def test_afterglow(self):
        scene = Scene()
        seen = []
        def synth(text, **kw):
            seen.append(kw.get("instructions"))
            return .1*np.sin(np.arange(24000)*.08), 48000
        speak = binaural_tts(synth, scene=scene, acting=True)
        speak("照れちゃうよ。")
        self.assertFalse(scene.delivery("今日は何曜日？"))
        speak("うん。")
        self.assertIn("はにかんだ", seen[-1])
        speak("うん。")
        self.assertIsNone(seen[-1])
        speak("嬉しい！")
        with patch("sasayaki.core.monotonic", return_value=float("inf")):
            self.assertFalse(scene.delivery("うん。"))
        speak("うん。", instructions="普通に")
        self.assertEqual(seen[-1], "普通に")
        self.assertFalse(scene.delivery("うん。"))

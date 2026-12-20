import unittest
from unittest.mock import Mock

import numpy as np

from sasayaki import Scene, binaural_tts
from sasayaki.quality import finish
from sasayaki.gesture import _APPROACH, _EAR


def speech(level=.1):
    t = np.arange(48000)/48000
    return (np.sin(2*np.pi*220*t)[:, None] * [level, level/3]).astype("f")


class QualityTests(unittest.TestCase):
    def test_clean_unchanged_and_no_boost(self):
        y = np.pad(speech(.01), ((4800, 4801), (0, 0)))
        old = y.copy()
        report = finish(y)
        np.testing.assert_array_equal(y, old)
        self.assertEqual(report, dict(head="clean", tail="clean", gain_db=0., whisper="off"))

    def test_isolated_edges(self):
        y = np.pad(speech(), ((7200, 7267), (0, 0)))
        y[20:100] = .6
        y[-180:-50] = .5
        q = finish(y)
        self.assertEqual((q["head"], q["tail"]), ("isolated", "isolated"))
        np.testing.assert_array_equal(y, np.pad(speech(), ((7200, 7267), (0, 0))))

    def test_abrupt_end_and_initial_consonant(self):
        y = np.pad(speech(), ((7200, 0), (0, 0)))
        y[:1440] = .12
        y[-500:] = .15
        old = y.copy()
        q = finish(y)
        self.assertEqual((q["head"], q["tail"]), ("fade", "fade"))
        np.testing.assert_array_equal(y[144:-720], old[144:-720])
        self.assertTrue(np.all(y[[0, -1]] == 0))

    def test_linked_ceiling(self):
        y = speech(.95)
        q = finish(y)
        self.assertEqual(q["gain_db"], -3.)
        np.testing.assert_allclose(y[:, 0], 3*y[:, 1], atol=1e-6)
        self.assertEqual(finish(speech(.5), _EAR)["gain_db"] < 0, True)
        self.assertEqual(finish(speech(.5))["gain_db"], 0.)

    def test_whisper_indicators(self):
        self.assertEqual(finish(speech(.02), _EAR)["whisper"], "voiced")
        noise = np.random.default_rng(7).normal(0, .03, (48000, 2)).astype("f")
        self.assertEqual(finish(noise.copy(), _EAR)["whisper"], "uncertain")
        noise *= np.linspace(.15, 1., len(noise))[:, None]
        self.assertEqual(finish(noise.copy(), _EAR)["whisper"], "breathy")
        self.assertEqual(finish(np.vstack([speech(), speech(), noise]), _APPROACH)["whisper"], "breathy")
        for n in (1, 550, 48000):
            self.assertEqual(finish(np.zeros((n, 2)), _EAR)["whisper"], "uncertain")

    def test_single_synthesis_and_commit(self):
        scene = Scene()
        synth = Mock(return_value=(speech(), 48000))
        speak = binaural_tts(synth, scene=scene, acting=True)
        speak("ここだけの話だよ。")
        synth.assert_called_once()
        self.assertEqual(scene.last_quality["whisper"], "voiced")
        last = scene.last_quality
        synth.return_value = b"broken"
        with self.assertRaises((RuntimeError, ValueError)):
            speak("うん。")
        self.assertIs(scene.last_quality, last)

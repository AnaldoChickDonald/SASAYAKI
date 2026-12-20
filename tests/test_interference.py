"""Synthetic guards only. No private recordings or reference voices in the repo."""
import unittest
from unittest.mock import Mock

import numpy as np

from sasayaki import Scene, binaural_tts
from sasayaki.quality import finish


def note(hz, ms=180, amplitude=.12):
    t = np.arange(ms*48)/48000.
    return (amplitude * np.sin(2*np.pi*hz*t)).astype("f")


def stereo(x):
    return np.stack([x, x*.37], axis=1)


def phrase(middle, gap=110):
    silence = np.zeros(48*gap, "f")
    return np.concatenate([silence, note(230, 300), silence, middle,
                           silence, note(270, 300), silence])


class InterferenceTests(unittest.TestCase):
    def test_two_beeps_and_matched_start(self):
        tone = note(1100)
        x = stereo(np.concatenate([tone, phrase(tone), phrase(tone)]))
        y = x.copy()
        q = finish(y)
        self.assertEqual(q["interior"], 2)
        self.assertEqual(q["head"], "tone")
        self.assertEqual(x.shape, y.shape)
        np.testing.assert_allclose(y[144:len(tone)], x[144:len(tone)]*.008, atol=1e-6)
        np.testing.assert_allclose(y[:, 1], y[:, 0]*.37, atol=1e-6)
        np.testing.assert_array_equal(y[300*48:580*48], x[300*48:580*48])

    def test_wobbling_burst(self):
        chirp = np.concatenate([note(800, 80), np.zeros(48*40, "f"), note(1100, 100)])
        x = stereo(phrase(chirp))
        y = x.copy()
        self.assertEqual(finish(y)["interior"], 1)
        self.assertLess(np.max(abs(y[520*48:740*48])), .002)
        np.testing.assert_array_equal(y[:500*48], x[:500*48])
        np.testing.assert_array_equal(y[770*48:], x[770*48:])

    def test_speech_breath_and_laugh_shapes(self):
        rng = np.random.default_rng(121)
        t = np.arange(48000*.36)/48000
        breath = .05 * np.sin(np.pi*t/.36)**2 * rng.standard_normal(len(t))
        voiced = note(350, 360) + note(1050, 360, .2)
        laugh = voiced * np.sin(2*np.pi*4*t)**2 + breath
        glide = .1*np.sin(2*np.pi*(800*t+420*t*t))
        for sound in [breath, voiced, laugh, glide, note(480), note(1100, 600),
                      note(1100, 360) + breath, note(1100, 360)+note(220, 360)]:
            x = stereo(phrase(sound)).astype("f")
            y = x.copy()
            self.assertNotIn("interior", finish(y))
            np.testing.assert_array_equal(y, x)

    def test_not_detached_or_not_surrounded(self):
        for audio in [phrase(note(1000), 45), np.pad(note(1000), (9600, 9600)),
                      np.concatenate([note(1000), phrase(note(300))])]:
            x = stereo(audio)
            self.assertNotIn("interior", finish(x))

    def test_tts_single_call_and_rate(self):
        audio = phrase(note(1100))[::2]
        orig = audio.copy()
        synth = Mock(return_value=(audio, 24000))
        scene = Scene()
        y, sr = binaural_tts(synth, scene=scene)("できたね！　またね。")
        synth.assert_called_once()
        self.assertEqual(scene.last_quality["interior"], 1)
        self.assertEqual(y.shape, (2*len(audio), 2))
        self.assertEqual(sr, 48000)
        np.testing.assert_array_equal(audio, orig)

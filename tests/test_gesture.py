from io import BytesIO
import unittest

import numpy as np
import soundfile as sf

from sasayaki import RATE, Scene, binaural_tts, render


class GestureTests(unittest.TestCase):
    x = np.random.default_rng(91).normal(0, .04, 24000).astype("f")

    def test_gestures_and_rest(self):
        for reply, action in (("おやすみ。", "lean_in"), ("えへへ。", "ease_back")):
            scene = Scene()
            base = render(self.x, 24000)
            for expected in (action, "", "", action):
                y = scene.render(self.x, 24000, reply=reply)
                self.assertEqual((scene.last_gesture, scene.position), (expected, "front"))
                self.assertEqual(y.shape, base.shape)
                self.assertEqual(not np.array_equal(y, base), bool(expected))

    def test_hold_preview_and_explicit(self):
        scene = Scene()
        def turn(**kwargs):
            return scene.render(self.x, 24000, reply="おやすみ。", **kwargs)
        turn(request="動かないで")
        turn()
        self.assertEqual(scene.last_gesture, "")
        turn(request="動いていい", commit=False)
        self.assertEqual(scene.last_gesture, "")
        scene.commit("front")
        self.assertEqual(scene.last_gesture, "lean_in")
        for _ in range(3):
            turn(request="左耳に来て")
            self.assertEqual((scene.position, scene.last_gesture), ("left-ear", ""))

    def test_filter(self):
        for reply in ("「おやすみ」", "照れちゃう？", "まだおやすみには早い", "仕事の話は内緒だよ"):
            scene = Scene()
            scene.render(self.x, 24000, reply=reply)
            self.assertFalse(scene.last_gesture)
        for scene, samples in ((Scene(gestures=False), self.x), (Scene(), self.x[:1000])):
            scene.render(samples, 24000, reply="えへへ")
            self.assertFalse(scene.last_gesture)

    def test_tts_bytes_and_array(self):
        stream = BytesIO()
        sf.write(stream, self.x, 24000, format="WAV")
        scene = Scene(secret_side="left")
        speak = binaural_tts(lambda text: stream.getvalue(), scene=scene)
        wav = speak("内緒だよ。")
        self.assertEqual((scene.last_gesture, scene.position), ("secret", "left-ear"))
        meta = sf.info(BytesIO(wav))
        self.assertEqual((meta.samplerate, meta.channels, meta.subtype), (RATE, 2, "PCM_24"))
        speak = binaural_tts(lambda text, voice: ((self.x*32767).astype("i2"), 24000), scene=scene)
        y, sr = speak("はい", voice="test", request="右耳に来て")
        self.assertEqual((y.shape, sr, scene.position), ((48000, 2), RATE, "right-ear"))

    def test_default_bank(self):
        from pathlib import Path
        import sasayaki
        path = Path(sasayaki.__file__).with_name("ku100_025_48k.npy")
        y = render(self.x)
        np.testing.assert_array_equal(y, render(self.x, hrir=path))
        self.assertFalse(np.array_equal(y, render(self.x, hrir="synthetic")))

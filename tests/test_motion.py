"""Movement profiles, conversational cues and listener precedence."""
import unittest

import numpy as np

from sasayaki import Scene, binaural_tts, render


class MotionTests(unittest.TestCase):
    x = np.random.default_rng(321).normal(0, .04, 48000).astype("f")

    def test_cadence_and_amplitude(self):
        base = render(self.x)
        for line, cue in [("えへへ。", "ease_back"), ("おやすみ。", "lean_in")]:
            differences = []
            for motion, rest in [("控えめ", 4), ("normal", 2), ("積極的", 1)]:
                scene = Scene(motion=motion)
                first = scene.render(self.x, reply=line)
                differences.append(np.linalg.norm(first-base))
                self.assertEqual(scene.last_gesture, cue)
                for _ in range(rest):
                    np.testing.assert_array_equal(scene.render(self.x, reply=line), base)
                np.testing.assert_array_equal(scene.render(self.x, reply=line), first)
            self.assertTrue(0 < differences[0] < differences[1] < differences[2])

    def test_ai_hints_and_listener_choice(self):
        s = Scene(motion="active")
        for request in ("近づかないで", "", "そのまま"):
            s.render(self.x, request=request, gesture="secret")
            self.assertEqual(s.position, "front")
        s.render(self.x, request="動いていい", gesture="lean_in", commit=False)
        self.assertEqual(s.last_gesture, "")
        s.commit()
        self.assertEqual(s.last_gesture, "lean_in")
        s.render(self.x, request="少し離れて左側で話して", gesture="secret")
        self.assertEqual(s.position, "left-side")
        s.render(self.x, gesture="secret")
        self.assertEqual(s.position, "left-side")
        s.render(self.x, request="右耳に来て", gesture="still")
        self.assertEqual(s.position, "right-ear")
        s.render(self.x, reply="続けて。")
        self.assertEqual(s.position, "right-ear")

    def test_turn_scoping_and_motion_change(self):
        s = Scene(secret_side="left", motion="subtle")
        s.render(self.x, gesture="still", reply="内緒だよ。")
        self.assertEqual(s.position, "front")
        s.render(self.x, gesture="secret")
        self.assertEqual(s.position, "left-ear")
        s.motion = "積極的"
        s.render(self.x, gesture="secret", reply="続きがあるんだ。")
        self.assertEqual(s.position, "left-ear")
        s.render(self.x, gesture="still", reply="うん。")
        self.assertEqual(s.position, "left-ear")
        s.render(self.x, reply="今日の予定はね。")
        self.assertEqual(s.position, "front")
        s.render(self.x, gesture="ease_back")
        self.assertEqual(s.last_gesture, "ease_back")
        s.render(self.x, gesture="lean_in")
        self.assertEqual(s.last_gesture, "")
        s.motion = "控えめ"
        s.render(self.x, gesture="lean_in")
        self.assertEqual(s.last_gesture, "")
        s.motion = "active"
        s.render(self.x, gesture="lean_in")
        self.assertEqual(s.last_gesture, "lean_in")

    def test_off_and_short_lines(self):
        for s, x in [(Scene(motion="off"), self.x), (Scene(gestures=False), self.x),
                     (Scene(motion="active"), self.x[:16000])]:
            for gesture in ("secret", "lean_in", "ease_back"):
                s.render(x, gesture=gesture, reply="内緒だよ。")
                self.assertEqual((s.position, s.last_gesture), ("front", ""))
            s.render(x, request="左耳に来て")
            self.assertEqual(s.position, "left-ear")

    def test_adapter_consumes_hint(self):
        s = Scene()
        with self.assertRaises(ValueError):
            s.motion = "unknown"
        calls = []

        def synth(text):
            calls.append(text)
            return self.x, 48000

        speak = binaural_tts(synth, scene=s)
        with self.assertRaises(ValueError):
            speak("No.", sasayaki_gesture="jump")
        speak("I'm listening.", sasayaki_gesture="lean_in")
        self.assertEqual(calls, ["I'm listening."])
        self.assertEqual(s.last_gesture, "lean_in")

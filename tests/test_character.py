from unittest import TestCase
from unittest.mock import patch
import numpy as np

from sasayaki import Scene, binaural_tts, render
from sasayaki.character import CHARACTERS, FADE
from sasayaki.gesture import _AFTERGLOW


class CharacterTests(TestCase):
    samples = np.random.default_rng(931).normal(0, .03, 96000).astype("f")

    def test_distance_window(self):
        s = Scene(secret_side="left")
        for text, end in [("ここだけの話、聞いて。", "left-ear"), ("うん。", "left-ear"),
                          ("それでね、まだ続くんだ。", "left-ear"), ("うん。", "front")]:
            s.render(self.samples, reply=text)
            self.assertEqual(s.position, end)
        s.render(self.samples, reply="内緒だよ。")
        with patch("sasayaki.core.monotonic", return_value=float("inf")):
            s.render(self.samples, reply="うん。")
        self.assertEqual(s.position, "front")
        s.render(self.samples, reply="内緒だよ。")
        s.render(self.samples, reply="うん。", request="仕事の話に戻ろう")
        self.assertEqual(s.position, "front")
        s.render(self.samples, request="左耳に来て")
        s.render(self.samples, reply="ところで、次の予定は？")
        self.assertEqual(s.position, "left-ear")

    def test_emotion_window(self):
        s = Scene()
        calls = []
        def synth(text, **kw):
            calls.append(kw.get("instructions"))
            return self.samples, 48000
        say = binaural_tts(synth, acting=True, scene=s)
        say("えへへ、照れちゃうね。")
        say("うん。")
        say("うん、私もだよ。")
        say("あとね。")
        self.assertEqual(calls[1:], [_AFTERGLOW["shy"], FADE[_AFTERGLOW["shy"]], None])
        say("やったね！")
        say("うん。", request="設定を教えて")
        self.assertIsNone(calls[-1])
        say("嬉しい！")
        say("うん。", instructions="落ち着いて。")
        self.assertFalse(s.delivery("うん。"))

    def test_motion(self):
        with self.assertRaises(ValueError):
            Scene(character="invalid")
        for character in CHARACTERS:
            s = Scene(character=character)
            y = s.render(self.samples, reply="えへへ、照れちゃうね。")
            path = np.array(s.last_path["points"])
            self.assertEqual(path.shape, (50, 2))
            self.assertTrue(np.all(path[:, 0] <= 0))
            self.assertTrue(-11.3 < path[:, 0].min() < -5.)
            self.assertEqual(s.position, "front")
            self.assertEqual(s.last_path["kind"], "shy")
            previous = Scene(character=character, adaptive=False)
            previous.render(self.samples, reply="えへへ、照れちゃうね。")
            old_path = np.array(previous.last_path["points"])
            self.assertTrue(np.all(old_path[:, 0] == 0))
            low, high = {"Natural": (-.15, -.13), "Shy": (-.24, -.19),
                         "Cheerful": (-.10, -.06), "Gentle": (-.10, -.06),
                         "Intimate": (-.08, -.04)}[character]
            self.assertTrue(low < old_path[:, 1].min() < high)
            self.assertTrue(low*.84-.008 < path[:, 1].min() < high*.84+.008)
            frozen = Scene(character=character, motion="off")
            np.testing.assert_array_equal(frozen.render(self.samples, reply="えへへ。"), render(self.samples))
            if character == "Natural":
                np.testing.assert_array_equal(y, Scene().render(self.samples, reply="えへへ、照れちゃうね。"))
            if character == "Shy":
                self.assertLess(path[:, 1].min(), -.18)
            for options in [dict(request="動かないで"), dict(gesture="still")]:
                s = Scene(character=character)
                np.testing.assert_array_equal(s.render(self.samples, reply="やったね！", **options), render(self.samples))
        for name, text in [("Gentle", "無理しないでね。"), ("Cheerful", "嬉しい！"), ("Intimate", "嬉しい！")]:
            s = Scene(character=name)
            s.render(self.samples, reply=text)
            self.assertEqual(s.last_gesture, "lean_in")
            self.assertGreater(max(p[1] for p in s.last_path["points"]), .1)
            s.render(self.samples, reply=text)
            self.assertEqual(s.last_gesture, "")

    def test_route_trace(self):
        s = Scene()
        s.render(self.samples, request="左耳に来て")
        old = s.last_path
        s.render(self.samples, request="背後を回って右耳に来て", commit=False)
        self.assertIs(old, s.last_path)
        s.commit()
        self.assertEqual(s.last_path["route"], "back")
        self.assertEqual(s.position, "right-ear")
        self.assertAlmostEqual(s.last_path["points"][-1][0], -270)

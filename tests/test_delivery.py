import unittest
import numpy as np

from sasayaki import Scene, binaural_tts, render
from sasayaki.gesture import acting_instruction
from sasayaki.dsp import _equalize, _filters


class DeliveryTests(unittest.TestCase):
    x = np.random.default_rng(45).normal(0, .05, 72000).astype("f")

    def test_ear_visit_and_return(self):
        for side in ("left", "right"):
            scene = Scene(secret_side=side)
            ear = side + "-ear"
            long_line = np.tile(self.x, 2)
            y = scene.render(long_line, reply="内緒だよ。実はね。", commit=False)
            self.assertEqual(scene.position, "front")
            np.testing.assert_allclose(y, render(long_line, to=ear, seconds=1.05), atol=1e-6)
            scene.commit()
            self.assertEqual(scene.position, ear)
            scene.render(self.x, reply="ここだけの話だよ。")
            self.assertEqual(scene.position, ear)
            z = scene.render(self.x, reply="おはよう。")
            np.testing.assert_allclose(z, render(self.x, position=ear, to="front",
                                                 seconds=.975), atol=1e-6)
            self.assertEqual(scene.position, "front")

    def test_short_secret_and_user_instruction(self):
        scene = Scene(secret_side="left")
        y = scene.render(self.x, request="内緒の話を教えて", reply="内緒だよ。誰にも言わないでね。")
        np.testing.assert_allclose(y, render(self.x, to="left-ear", seconds=.975), atol=1e-6)
        scene.render(self.x, request="もう少し離れて", reply="うん。")
        self.assertEqual(scene.position, "left-side")
        scene.render(self.x, reply="それでね。")
        self.assertEqual(scene.position, "left-side")

    def test_never_override_position(self):
        for scene, req, expected in [
                (Scene(gestures=False), "", "front"),
                (Scene(), "そのまま", "front"),
                (Scene(), "近づかないで", "front"),
                (Scene(), "右耳に来て", "right-ear"),
                (Scene("right-side"), "", "right-side"),
                (Scene("far"), "", "far")]:
            scene.render(self.x, reply="内緒だよ。", request=req)
            self.assertEqual(scene.position, expected)
            scene.render(self.x, reply="うん。")
            self.assertEqual(scene.position, expected)

    def test_relative_side_and_freeze(self):
        scene = Scene()
        scene.commit("right-ear")
        scene.commit("front")
        scene.render(self.x, reply="二人だけの秘密。")
        self.assertEqual(scene.position, "right-ear")
        scene.render(self.x, request="動かないで", reply="うん。")
        scene.render(self.x, reply="まだいるよ。")
        self.assertEqual(scene.position, "right-ear")
        scene.render(self.x, request="左耳に来て", reply="はい。")
        self.assertEqual(scene.position, "left-ear")

    def test_cues(self):
        for text, word in [("内緒なんだ。", "優しく"), ("えへへ。", "照れ"),
                           ("おめでとう！", "嬉し"), ("おやすみ。", "眠"),
                           ("心配だよ。", "気遣い"), ("大事な話。", "丁寧")]:
            self.assertIn(word, acting_instruction(text))
        for text in ("「内緒だよ」", "秘密じゃないよ。", "内緒だよ？", "内緒話の意味",
                     "おやすみにはまだ早い", "嬉しくない", "今日は晴れ。", "<whisper>内緒だよ。"):
            self.assertEqual(acting_instruction(text), "")
            scene = Scene()
            scene.render(self.x, reply=text)
            self.assertFalse(scene.last_gesture)

    def test_emotion_tracks_the_line(self):
        for stronger, quiet, marker in [
            ("えへへ、うれしいな。", "少し照れちゃうね。", "くすくす"),
            ("ふわぁ、おやすみ。", "おやすみ。", "あくび"),
            ("やった！", "よかったね。", "軽快"),
            ("とっても嬉しいよ。", "おめでとう。", "軽快"),
        ]:
            self.assertIn(marker, acting_instruction(stronger))
            self.assertNotIn(marker, acting_instruction(quiet))
        self.assertNotIn("軽快", acting_instruction("やったね！ でも心配だよ。"))
        self.assertNotIn("軽快", acting_instruction("やったね！ でも次の仕事がある。"))
        self.assertIn("耳打ち", acting_instruction("ふたりだけの秘密。"))
        self.assertEqual(acting_instruction("すごく嬉しいわけじゃない。"), "")

    def test_approach_delivery_and_normal_voice(self):
        line = "うん、もう少し近くに行くね。今日は、ゆっくり休んでね。"
        for side in ("左", "右"):
            scene = Scene()
            request = side + "耳に来て"
            self.assertIn("近づくにつれて", scene.delivery(line, request=request))
            self.assertEqual(scene.position, "front")
            scene.render(self.x, request=request, reply=line)
            self.assertIn("囁", scene.delivery("うん。"))
            self.assertFalse(scene.delivery("うん。", request="少し離れて"))
            self.assertFalse(scene.delivery("内緒だよ。", request="少し離れて"))
            self.assertFalse(scene.delivery("うん。", request="囁いてほしくない"))
            self.assertIn("囁", scene.delivery("うん。", request="そのまま"))
            scene.render(self.x, request="普通の声で話して", commit=False)
            self.assertIn("囁", scene.delivery("うん。"))
            scene.commit()
            self.assertFalse(scene.delivery("内緒だよ。"))
            self.assertFalse(scene.delivery("うん。"))
            self.assertIn("囁", scene.delivery("うん。", request="そっと囁いて"))
            self.assertFalse(scene.delivery("うん。", request="囁かないで"))

    def test_proximity_safeguards(self):
        line = "今日は、ゆっくり休んでね。"
        scene = Scene()
        self.assertIn("小声", scene.delivery(line, request="もう少し近づいて"))
        self.assertIn("小声", scene.delivery(line, gesture="lean_in"))
        self.assertIn("近づくにつれて", scene.delivery(line, gesture="secret"))
        self.assertFalse(scene.delivery(line, gesture="secret", request="動かないで"))
        self.assertFalse(scene.delivery(line, request="離れて左側で話して"))
        self.assertFalse(scene.delivery("音声テストを始めるよ。", request="左耳に来て"))
        self.assertIn("囁", scene.delivery("うん。", request="そのまま囁いて"))
        self.assertFalse(scene.delivery("「ここだけの話」", request="左耳に来て"))
        self.assertFalse(scene.delivery("<whisper>もういいよ。</whisper>", request="右耳に来て"))
        self.assertFalse(Scene(motion="off").delivery(line, gesture="secret"))
        self.assertFalse(Scene("left-side").delivery(line, gesture="secret"))

    def test_position_and_instructions_stay_separate(self):
        calls = []

        def synth(text, instructions=None):
            calls.append((text, instructions))
            return self.x, 48000

        speak = binaural_tts(synth, acting=True)
        line = "今日は、ゆっくり休んでね。"
        speak(line, request="左耳に来て")
        self.assertEqual(calls, [(line, Scene().delivery(line, request="左耳に来て"))])
        speak(line, "普通に", request="右耳に来て")
        self.assertEqual(calls[-1], (line, "普通に"))
        speak(line, request="離れて左側で話して")
        self.assertEqual(calls[-1], (line, None))

    def test_python_adapter(self):
        calls = []

        def synth(text, instructions=None):
            calls.append(instructions)
            return self.x, 48000

        binaural_tts(synth)("おやすみ。")
        speak = binaural_tts(synth, acting=True)
        speak("えへへ。", instructions="笑って")
        y, _ = speak("内緒だよ。", "小声")
        self.assertEqual(y.shape, (len(self.x), 2))
        speak("内緒だよ。")
        self.assertEqual(calls[:3], [None, "笑って", "小声"])
        self.assertIn("優しく", calls[-1])

    def test_equalizer_against_direct_fir(self):
        _, base, warm = _filters(None)
        for length in (7167, 7168, 7169, 34000):
            x = self.x[:length]
            blend = np.linspace(0, 1, length)
            normal = np.convolve(x, base, "same")
            close = np.convolve(x, warm, "same")
            np.testing.assert_allclose(_equalize(x, None, blend),
                                       normal + (close - normal) * blend, atol=1e-6)

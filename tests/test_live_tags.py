import unittest

import numpy as np

from sasayaki import Scene
from sasayaki.tts import binaural_tts


class LiveTags(unittest.TestCase):
    x = np.random.default_rng(7).normal(0, .035, 48000).astype("f")

    def test_tag_drives_audio_without_changing_speech(self):
        heard = []
        def synth(text, instructions=""):
            heard.append((text, instructions))
            return self.x, 48000

        for tag, style in [("[whispering]おはよう。", "穏やかに"),
                           ("<whisper>おはよう。</whisper>", ""),
                           ("【囁き】おはよう。", ""),
                           ("おはよう。", "優しく、囁き声で"),
                           ("おはよう。", "whisper")]:
            scene = Scene(secret_side="left")
            stereo, rate = binaural_tts(synth, scene=scene)(tag, style)
            self.assertEqual(heard[-1], (tag, style))
            self.assertEqual((scene.position, rate), ("left-ear", 48000))
            self.assertGreater(np.std(stereo[-9600:, 0]), 2*np.std(stereo[-9600:, 1]))
            self.assertEqual(scene.last_path["points"][0][0], 0)
            self.assertTrue(any(-89 < a < -1 for a, _ in scene.last_path["points"]))
        self.assertEqual(len(heard), 5)

    def test_contact_never_starts_a_visit_or_resets_one(self):
        for text, style, listener in [
            ("<whisper>[kiss]</whisper>", "", ""),
            ("[whispering]こっちへ。[kiss]", "", ""),
            ("[whisper]ちゅっ。", "", ""),
            ("[WHISPER]チュッ", "", ""),
            ("[whisper]唇にキスしてもいい？", "", ""),
            ("はい。", "whispering, soft lip-smack", ""),
            ("[whisper]いいよ。", "", "キスして"),
            ("[whisper]ん…", "kiss", ""),
            ("[whispering]んっ…", "", ""),
        ]:
            scene = Scene(secret_side="right")
            scene.render(self.x, reply=text, instructions=style, listener=listener)
            self.assertEqual(scene.position, "front", text)
            scene.render(self.x, reply="[whisper]おはよう。")
            scene.render(self.x, reply=text, instructions=style, listener=listener)
            self.assertEqual(scene.position, "right-ear", text)
            self.assertTrue(all(a == 90 for a, _ in scene.last_path["points"]))

    def test_no_guessing(self):
        for text in ("[soft]おはよう。", "whisperって何？", "「[whisper]こんばんは」",
                     "[whisper]というタグの使い方", "[no whisper]おはよう。",
                     "[whisper]…", "[whisper]動かないで。", "[whisper]普通の声で。",
                     "<whisper>おはよう。", "[whisper][breath]"):
            scene = Scene()
            scene.render(self.x, reply=text)
            self.assertEqual(scene.position, "front", text)
        for style in ("not whispering", "囁きなし", "soft", None):
            scene = Scene()
            scene.render(self.x, reply="おはよう。", instructions=style)
            self.assertEqual(scene.position, "front", style)

    def test_controls_and_continuity(self):
        line = "[whisper]おはよう。"
        near = Scene("near", secret_side="left")
        near.render(self.x, reply=line)
        self.assertEqual(near.position, "left-ear")
        for scene in (Scene(motion="off"), Scene(gestures=False)):
            scene.render(self.x, reply=line)
            self.assertEqual(scene.position, "front")
        for opts in (dict(request="近づかないで"), dict(listener="普通の声で"),
                     dict(listener="次の話にしよう"),
                     dict(gesture="still"), dict(request="正面に戻って")):
            scene = Scene()
            scene.render(self.x, reply=line, **opts)
            self.assertEqual(scene.position, "front", opts)
        scene = Scene(secret_side="left")
        scene.render(self.x[:9600], reply=line)
        self.assertEqual(scene.position, "front")
        scene.render(self.x, reply=line, turn="1")
        self.assertEqual(scene.position, "left-ear")
        scene.render(self.x, reply=line, turn="2")
        self.assertEqual(scene.position, "left-ear")
        scene.render(self.x, reply=line, request="右耳へ")
        self.assertEqual(scene.position, "right-ear")
        scene.render(self.x, reply=line, to="front")
        self.assertEqual(scene.position, "front")

    def test_late_whisper_arrival_at_pause(self):
        x = np.concatenate([self.x, np.zeros(12000), self.x * .25])
        scene = Scene()
        scene.render(x, reply="それじゃ、[whispering]おやすみ。")
        self.assertAlmostEqual(scene.last_arrival, 1.24, delta=.03)
        self.assertTrue(scene.position.endswith("-ear"))

    def test_untagged_unchanged(self):
        xs = []
        for opts in ({}, {"instructions":"穏やかに話す"}):
            scene = Scene(secret_side="left")
            xs.append(scene.render(self.x, reply="おはよう。", **opts))
        np.testing.assert_array_equal(*xs)

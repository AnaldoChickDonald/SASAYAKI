import unittest
import numpy as np
from sasayaki import Scene, RATE


class WhisperDialogue(unittest.TestCase):
    x = np.zeros(RATE)

    def test_speech_variants(self):
        for side in ("left", "right"):
            for text in ("小さな声で囁いて。", "おやすみって囁いて。", "小声でささやいてくれる？",
                         "「おやすみ」って囁いて", "もう一回、そっと囁いて",
                         "おやすみって、そっと囁いて", "耳元で「おやすみ」と囁いてほしいんだけど",
                         "ひそひそ声で話して", "ささやくように言って", "囁き声で言って"):
                s = Scene(secret_side=side)
                self.assertIn("囁", s.delivery("おやすみ。", request=text), text)
                s.render(self.x, listener=text, reply="おやすみ。")
                self.assertEqual(s.position, side+"-ear", text)
            self.assertEqual(Scene(secret_side=side).resolve("右耳でおやすみって囁いて"), "right-ear")

    def test_no_incidental_move(self):
        for text in ("正面で小声で囁いて", "そのまま囁いて", "囁いてほしくない",
                     "「囁いて」って言われた", "おやすみって囁いてくれた", "少し離れて囁いて",
                     "小さな声で囁いてって言った？", "今は待って、囁いて"):
            self.assertEqual(Scene().resolve(text), "front", text)

    def test_disclosure(self):
        for side in ("left", "right"):
            for kwargs in (dict(),dict(request="うん、なに？"),dict(listener="なになに？")):
                s = Scene(secret_side=side)
                s.render(self.x, reply="みんなには内緒だよ。")
                s.render(self.x, reply="明日、お休み取れたの。", **kwargs)
                self.assertEqual(s.position, side+"-ear")
                s.render(self.x, reply="やった！一緒に行こう！")
                self.assertEqual(s.position, "front")

    def test_repeat_soft_voice(self):
        scene = Scene(secret_side="left")
        request = "おやすみって囁いて。"
        line = "おやすみ。今日も、おつかれさま。"
        ins = scene.delivery(line, request=request)
        scene.render(self.x, request=request, reply=line, delivery=ins)
        self.assertIn("囁", scene.delivery("おやすみ。", request="もう一回。"))
        self.assertNotIn("囁", scene.delivery("おやすみ。", request="普通の声で。"))

    def test_exit_or_override(self):
        for text,request,end in (("おはよう。","","front"), ("いつもの話だよ。","","front"), ("明日、お休み取れたの。","話題を変えて","front"),
                                 ("うん。","正面に戻って","front"),("内緒だよ。","右耳に来て","right-ear")):
            s = Scene(secret_side="left")
            s.render(self.x, reply="みんなには内緒だよ。")
            s.render(self.x, reply=text, request=request)
            self.assertEqual(s.position, end)

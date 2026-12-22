"""Dialogue, temporary direction, delivery and playback boundaries."""
import unittest
from unittest.mock import patch

import numpy as np

from sasayaki import RATE, Scene, binaural_tts, render
from sasayaki import core, movement


class DialogueTests(unittest.TestCase):
    x = np.random.default_rng(95).normal(0, .04, 2*RATE).astype("f")

    def test_reply_only_profiles(self):
        for text, kind, angle in [
                ("そっか、今日は無理しないでね。","care",13),
                ("わあ、よかったね、おめでとう！","joy",16),
                ("よく頑張ったね。","praise",14),
                ("ちょっと意地悪しちゃった。","tease",12),
                ("ねぇ、ちょっと聞いて。","call",10),
                ("えへへ、照れちゃうね。","shy",10),
                ("おやすみ、ゆっくり休んでね。","sleepy",12)]:
            for side, sign in (("left",-1),("right",1)):
                s=Scene(secret_side=side)
                y=s.render(self.x,reply=text)
                self.assertEqual(s.last_path.get("kind"),kind,text)
                self.assertEqual(s.last_path["degrees"],sign*angle)
                self.assertGreater(s.last_path["face_db"],0)
                self.assertEqual(s.last_path["depth"]<0,kind=="shy")
                a=np.asarray(s.last_path["points"])[:,0]*sign
                self.assertTrue(np.all(a>=0) and a[0]==0 and a[-1]<.2)
                self.assertEqual(s.position,"front")
                self.assertGreater(sign*(np.mean(y[:,1]**2)-np.mean(y[:,0]**2)),0)
                self.assertEqual(y.shape,(2*RATE,2))

    def test_context_commits_only_after_playback(self):
        scene=Scene()
        first=dict(listener="今日ね、なんだか疲れちゃって……",reply="うん、聞いてるよ。")
        second=dict(listener="それでね、帰ったらすぐ寝ちゃった。", reply="そっか、話してくれてありがとう。")
        scene.render(self.x,commit=False,**first)
        scene.render(self.x,**second)
        self.assertFalse(scene.last_gesture)
        scene.render(self.x,**first)
        self.assertFalse(scene.last_gesture)
        scene.render(self.x,**second)
        self.assertEqual(scene.last_path["kind"],"follow")
        self.assertEqual(scene.last_path["degrees"],-15)
        s=Scene()
        s.render(self.x,**first)
        with patch("sasayaki.core.monotonic",return_value=s._context.pending_until+1):
            s.render(self.x,**second)
        self.assertFalse(s.last_gesture)

    def test_repair_third_party_and_quotes(self):
        for listener in ("もう一度言って","猫がぐったりしてる","電池がもう限界だ","「受かった」って言った？",
                         "疲れたらどうする？","今日は疲れちゃって……","内緒話しないで"):
            s=Scene()
            s.render(self.x,listener=listener,reply="よく頑張ったね。")
            self.assertFalse(s.last_gesture,listener)
        for reply in ("「おめでとう」って言った？","無理しないでって言われたよ。","うん、聞いてるよ。"):
            s=Scene()
            s.render(self.x,reply=reply)
            self.assertFalse(s.last_gesture,reply)

    def test_secret_split_and_return(self):
        s=Scene(secret_side="right")
        s.render(self.x,reply="ちょっと聞いてね。",listener="内緒話してもらえる？",turn="a")
        self.assertEqual(s.position,"right-ear")
        for _ in range(4):
            s.render(self.x,reply="明日、手紙を渡すよ。",turn="a")
            self.assertEqual(s.position,"right-ear")
        s.render(self.x,reply="手渡しするよ。",listener="その続きは？",turn="b")
        self.assertEqual(s.position,"right-ear")
        s.render(self.x,reply="うん。",listener="それはそうと、次の話だよ。",turn="c")
        self.assertEqual(s.position,"front")
        s.render(self.x,request="左耳に来て",turn="c")
        s.render(self.x,reply="そっか。",listener="次の話だよ。")
        self.assertEqual(s.position,"left-ear")

    def test_same_turn_does_not_consume_rest(self):
        s=Scene()
        s.render(self.x,reply="おめでとう！",turn="a")
        self.assertEqual(s.last_gesture,"lean_in")
        for turn in ("a","a","a","b","c"):
            s.render(self.x,reply="おめでとう！",turn=turn)
            self.assertFalse(s.last_gesture)
        s.render(self.x,reply="おやすみ。",turn="d")
        self.assertEqual(s.last_gesture,"lean_in")

    def test_plateau_prefers_speech_over_a_gap(self):
        x = self.x.copy()
        x[:RATE//5] = 0
        x[3*RATE//4:5*RATE//4] = 0
        for kind in ("shy", "joy", "sleepy", "care"):
            _, knots, phase = movement.plan(x, kind, "left", .18, 2.)
            self.assertGreaterEqual(knots[0], .18*RATE)
            self.assertTrue(np.all(np.diff(knots)>0))
            self.assertEqual(tuple(phase[32:34]), (.5, .5))
            mid = int((knots[32]+knots[33])/2)
            self.assertGreater(np.std(x[mid-480:mid+480]), .01)
        x[RATE//3:5*RATE//3] = 0
        self.assertIsNone(movement.plan(x, "joy", "left", .18, 2.))
        self.assertIsNone(movement.plan(np.zeros(3), "joy", "left", .18, 2.))
        self.assertEqual(Scene().render(self.x[:480], reply="おやすみ。").shape, (480, 2))

    def test_dwell_and_pacing(self):
        def timing(kind, x):
            _, t, _ = movement.plan(x, kind, "left", .18, 2.)
            return (t[32]+t[33])/2/RATE, (t[33]-t[32])/RATE
        joy, quick = timing("joy", self.x)
        sleep, slow = timing("sleepy", self.x)
        self.assertLess(joy, sleep)
        self.assertAlmostEqual(quick, .09)
        self.assertAlmostEqual(slow, .21)
        self.assertLess(timing("sleepy", self.x[:RATE//2])[1], .07)

    def test_hold_crosses_block_boundary(self):
        x = np.tile(self.x, 2)
        x[:RATE] = 0
        s = Scene()
        y = s.render(x, reply="おやすみ。")
        self.assertLess(s.last_path["arrive_s"], 2)
        self.assertGreater(s.last_path["leave_s"], 2)
        with patch.object(core, "BLOCK", len(x)):
            ref = Scene().render(x, reply="おやすみ。")
        np.testing.assert_allclose(y, ref, atol=1e-6)

    def test_face_and_seam(self):
        x=np.tile(self.x,2)
        s=Scene()
        y=s.render(x,reply="おやすみ。")
        with patch.object(core,"BLOCK",len(x)):
            z=Scene().render(x,reply="おやすみ。")
        np.testing.assert_allclose(y,z,atol=1e-6)
        with patch.object(movement,"directivity",side_effect=lambda x,*args:x):
            fixed=s.__class__().render(x,reply="おやすみ。")
        self.assertGreater(np.max(abs(fixed-y)),1e-4)
        np.testing.assert_allclose(y[-RATE:],render(x)[-RATE:],atol=1e-6)
        self.assertLess(abs(Scene().render(np.clip(x*10,-1,1),reply="よく頑張ったね。")).max(),1.)

    def test_listener_cooldown_and_negative_examples(self):
        s=Scene()
        for expected in ("lean_in","","",""):
            s.render(self.x,listener="試験に受かったよ！",reply="おめでとう！")
            self.assertEqual(s.last_gesture,expected)
        s.render(self.x,listener="ところで、次の話をしよう。",reply="うん。")
        s.render(self.x,listener="合格したよ。",reply="おめでとう！")
        self.assertEqual(s.last_gesture,"lean_in")
        for u in ("疲れたけど、もう平気だよ。","友人が合格したよ。","隣の席の人がへとへとみたい。"):
            s=Scene()
            s.render(self.x,listener=u,reply="よく頑張ったね。")
            self.assertFalse(s.last_gesture,u)

    def test_ear_reference_and_followup(self):
        for side,name in (("右","right"),("左","left")):
            for request in [side+"耳で内緒話して",side+"耳に来て、囁いて。"]:
                s=Scene()
                s.render(self.x,reply="うん。",request=request)
                self.assertEqual(s.position,name+"-ear",request)
        s=Scene(secret_side="left")
        s.render(self.x,listener="どうしたの？",reply="ここだけの話、昨日手紙を渡したの。")
        s.render(self.x,listener="その人は何て言ってた？",reply="ありがとうって言ってくれたよ。")
        self.assertEqual(s.position,"left-ear")
        s.render(self.x,listener="どんな電車で帰ればいいかな？",reply="各駅停車が便利だよ。")
        self.assertEqual(s.position,"front")

    def test_adapter_only_one_call(self):
        calls=[]
        def backend(text,**kw):
            calls.append((text,kw))
            return self.x,RATE
        s=Scene()
        speak=binaural_tts(backend,scene=s,acting=True)
        speak("すごいね！",sasayaki_listener="試験に受かったよ！",sasayaki_turn="turn-1",instructions="original")
        self.assertEqual(calls,[("すごいね！",dict(instructions="original"))])
        self.assertEqual(s.last_path["kind"],"joy")
        with self.assertRaises(ValueError):
            speak("すごいね！",sasayaki_listener=1)
        self.assertEqual(len(calls),1)

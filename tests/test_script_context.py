"""Independent, invented scripts for contextual staging."""
import unittest
import numpy as np

from sasayaki.direction import interpret, plan
from sasayaki.dsp import RATE
from sasayaki.script_context import DWELL, BRIDGE


def scene(*lines, side="left", classic=False):
    spans = []
    cursor = 0
    for i, entry in enumerate(lines):
        text, length, gap = entry if isinstance(entry, tuple) else (entry, 2., 0.)
        cursor += round(gap*RATE)
        end = cursor+round(length*RATE)
        cue = interpret(dict(text=text), classic=classic)
        spans.append((str(i),cursor,end,cue))
        cursor = end
    return plan(spans,cursor,side)


class ScriptContextTests(unittest.TestCase):
    def test_check_depends_on_context(self):
        a, d, rows = scene("今日は耳かきしようね。","痛くないですか？")
        self.assertLess(a[100],-30)
        self.assertLess(a[300],-30)
        self.assertEqual(rows[-1]["cue"],"ear_care")
        self.assertLess(abs(scene("痛くないですか？")[0][100]),20)
        self.assertLess(abs(scene("耳かきを買ったよ。")[0][100]),20)
        self.assertLess(abs(scene("「耳かきして」と言った。")[0][100]),20)
        self.assertLess(abs(scene("耳かきはしないよ。")[0][100]),20)

    def test_early_side_avoids_extra_crossing(self):
        a,_,rows=scene("<soft>おかえり。</soft>","まずは右耳から。")
        self.assertGreaterEqual(a.min(),0.)
        self.assertNotEqual(rows[1]["cue"], "cross")

    def test_same_ear_then_recede(self):
        a, d, rows = scene(("<whisper>ねえ。</whisper>",.6,0.),("うん。",.8,.2),("そうだね。",5.,0.))
        self.assertLess(a[120],-55)
        self.assertLess(a[235],-55)
        self.assertAlmostEqual(a[440],0)
        self.assertTrue(2 <= DWELL <= 5 and 1 < BRIDGE < 4)
        self.assertEqual(rows[1]["cue"],"linger")

    def test_tagged_ear_effect(self):
        a,d,rows=scene("頭を膝に乗せて。","お耳を見せてね。","[ear cleaning]","加減はどうかな。")
        self.assertTrue(0 < d[100] < d[300] < d[500])
        self.assertLess(a[500],-70)
        self.assertLess(a[700],-55)
        self.assertEqual(rows[2]["cue"],"ear_effect")

    def test_reverse_only_with_context(self):
        a,d,rows=scene("右耳から始めるよ。","[ear cleaning]","今度は反対の耳も。","反対の耳も。")
        self.assertGreater(a[100],30)
        self.assertGreater(a[300],70)
        self.assertLess(a[540],-25)
        self.assertLess(a[700],-25)
        self.assertEqual(rows[2]["cue"],"cross")
        self.assertLess(d[380:500].min(),.18)
        self.assertLess(abs(np.diff(a)).max(),2.5)
        self.assertLess(abs(scene("反対の耳も。")[0][120]),20)
        self.assertLess(abs(scene("今度は何を食べよう？")[0][120]),20)

    def test_left_long_gap_and_classic(self):
        for classic in (True,False):
            a,_,_=scene("<whisper>こんばんは。</whisper>",("そうだね。",1.,4.),classic=classic)
            self.assertLessEqual(a.max(),.01)
            self.assertAlmostEqual(a[400],0)
        self.assertLess(abs(scene("右耳から始めるよ。",classic=True)[0][110]),20)

    def test_specific_side_whisper_and_effect(self):
        a, _, _ = scene("左耳で囁くね。", side="right")
        self.assertLess(a[100],-70)
        a, _, _ = scene("[right ear cleaning]","今度は反対の耳も。")
        self.assertGreater(a[100],70)
        self.assertLess(a[325],-25)

    def test_script_export_right_sweep(self):
        from sasayaki.script import _stereo
        import numpy as np
        a,d,_ = scene("右耳から始めよう。","今度は反対の耳ね。")
        x = np.random.default_rng(98).normal(0,.05,4*RATE).astype('f')
        y = np.concatenate(list(_stereo(x,a,d)))
        self.assertTrue(np.isfinite(y).all() and np.max(abs(y))<1.)
        self.assertGreater(np.std(y[:RATE,1]),np.std(y[:RATE,0])*2.)
        self.assertGreater(np.std(y[-RATE:,0]),np.std(y[-RATE:,1])*2.)

    def test_decline_and_change_topic(self):
        a,_,rows=scene("耳元で話すね。","反対の耳はやめて。","ところで明日は？")
        self.assertLess(a[100],-60)
        self.assertLessEqual(a.max(),.01)
        self.assertAlmostEqual(a[330],0)
        self.assertEqual(rows[-1]["cue"],"release")

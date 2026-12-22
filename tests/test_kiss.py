import unittest
import numpy as np

from sasayaki.direction import interpret, plan
from sasayaki.dsp import RATE
from sasayaki.kiss import focus


def sequence(*lines, side="left"):
    spans = [(str(i), i*2*RATE, (i+1)*2*RATE, interpret(dict(text=line)))
             for i,line in enumerate(lines)]
    return plan(spans, len(lines)*2*RATE, side)[:2]


class TestKiss(unittest.TestCase):
    def test_frontal_and_inline(self):
        for label in ("[kiss]", "[キス音]", "[ちゅっ]", "[唇にキス]"):
            a,d = sequence(label)
            self.assertLess(abs(a).max(), .1)
            self.assertGreater(d[75], .96)
        a,d = sequence("<soft>これは[kiss]どう？</soft>")
        self.assertAlmostEqual(a[d.argmax()], 0.)
        self.assertGreater(d.max(), .96)
        self.assertLess(d[-1], .3)

    def test_ear_does_not_drift_on_contact(self):
        for side,sign in (("left",-1),("right",1)):
            a,d = sequence("[whisper]内緒だよ。","[kiss]","[kiss]",side=side)
            self.assertGreater(sign*a[100],70)
            np.testing.assert_allclose(a[100:],a[100],atol=.01)
            self.assertGreater(d[350],.9)
            a,d = sequence("[whisper]あのね[kiss]聞こえる？",side=side)
            np.testing.assert_allclose(a,sign*76,atol=.01)
        self.assertGreater(sequence("[right ear kiss]")[0][100],70)

    def test_inline_location_and_explicit_return(self):
        a,d = sequence("<soft>大丈夫。[右耳にキス]そばにいるからね</soft>")
        self.assertGreater(a[d.argmax()], 75)
        a,d = sequence("[whisper]そうだね。", "[kiss]こんにちは。")
        self.assertLess(a[225], -70)
        self.assertLess(abs(a[-1]), 1)
        a,d = sequence("[whisper]そうだね。", "[正面でキス]")
        self.assertAlmostEqual(a[300],0.)
        self.assertLess(np.max(np.abs(np.diff(a))),2.)

    def test_location_and_exclusions(self):
        for text, angle in (("[頬にキス]",-20),("[右の首筋にキス]",38),
                            ("[left cheek kiss]",-20),("[neck kiss]",-38)):
            a,d=sequence(text)
            self.assertAlmostEqual(a[100],angle)
        for text in ("[no kiss]そうだね", "キスという言葉", "動かないで[kiss]"):
            self.assertFalse(interpret(dict(text=text)).kisses)
        for text in ("[lip smack]","[耳舐め]","[tongue sounds]"):
            a,d=sequence(text)
            self.assertGreater(abs(a[100]),75)
        self.assertEqual(interpret(dict(text="", nonverbal=True, id="kiss_01")).kind,"kiss")

    def test_locality_and_repeated_contact(self):
        a=np.full(600,-33.)
        d=np.full(600,.5)
        focus(a,d,[(120,142,0),(270,280,0)])
        self.assertEqual(a[120],0.)
        self.assertAlmostEqual(a[82],-16.5)
        self.assertGreater(d[142:270].min(),.9)
        self.assertLess(abs(a[142:270]).max(),5)
        self.assertGreater(d[300],d[340])
        self.assertTrue((a[356:]==-33.).all())
        self.assertTrue((d[:44]==.5).all())

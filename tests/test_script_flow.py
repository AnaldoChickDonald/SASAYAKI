"""Contextual motion on untagged scripts. No training recordings needed."""
import unittest
import numpy as np
from sasayaki.direction import plan, interpret
from sasayaki.dsp import RATE


def run(*lines):
    spans=[]
    end=0
    for i,entry in enumerate(lines):
        text, seconds, pause = entry if isinstance(entry, tuple) else (entry,2,0)
        start=end+round(RATE*pause)
        end=start+round(RATE*seconds)
        spans.append((str(i),start,end,interpret(dict(text=text))))
    return plan(spans,end,"left")


class FlowTests(unittest.TestCase):
    def test_same_opening_different_continuations(self):
        opening = "ねえ、ちょっといい？"
        ordinary = run(opening,"明日は雨みたい。")[0]
        a, d, rows = run(opening,"君にだけ教えるね。","実はね、お菓子を買ってきたの。","半分こする？","そういえば、今日は雨？")
        self.assertLess(abs(ordinary[120]),8)
        self.assertTrue(12 < abs(a[120]) < 30)
        self.assertLess(a[350],-60)
        self.assertLess(a[720],-50)
        self.assertGreater(d[350],d[120]+.25)
        self.assertAlmostEqual(a[960],0)
        self.assertLessEqual(a.max(),0)
        self.assertLess(abs(np.diff(a)).max(),2.5)

    def test_followup_is_not_an_independent_trigger(self):
        self.assertLess(abs(run("実はね。")[0][130]),20)
        a,_,_=run("ねえ、ちょっといい？","実はね。")
        self.assertLess(a[330],-60)
        a,_,_=run("ねえ、ちょっといい？",("実はね。",2,7))
        self.assertLess(abs(a[-25]),20)
        self.assertLess(abs(a[130]),12)

    def test_ear_care_vs_nonspatial_confirmation(self):
        self.assertLess(abs(run("どうかな？")[0][130]),20)
        a,_,_=run("膝に頭を乗せて。","綿棒でそっとね。","じゃあ、いくよ。","どうかな？","もう終わったよ。")
        self.assertLess(a[520],-55)
        self.assertLess(a[730],-55)
        self.assertAlmostEqual(a[980],0)
        self.assertGreaterEqual(a.min(),-85)

    def test_quotes_negation_and_topic_boundaries(self):
        for text in ("耳かき買ったよ。","映画の『君にだけ教えるね』が好き。","駅の近くにあるよ。","綿棒ってどこで売ってる？","イヤホンで聞こえる？"):
            a,_,_=run("ねえ、ちょっといい？",text)
            self.assertLess(np.max(abs(a)),20,text)
        a,_,_=run("君にだけ教えるよ。","もう近づかないで。","実はね。")
        self.assertLess(abs(a[370]),5)
        self.assertLess(abs(a[520]),20)

    def test_repeated_fillers_dont_extend_the_whole_scene(self):
        a,_,_=run("誰にも言わないでね。",*(["うん。"]*9))
        self.assertLess(a[270],-50)
        self.assertLess(abs(a[-1]),20)

    def test_reading_is_not_an_endless_series_of_invitations(self):
        a,_,_=run("目を閉じてね。",*[f"羊が{i}匹。" for i in range(1,14)])
        self.assertLess(np.max(abs(a[330:])),5)
        a,_,_=run("こんにちは。","大丈夫？","うん。","明日は雨かな。")
        self.assertLess(np.max(abs(a)),20)

    def test_time_word_can_be_part_of_the_secret(self):
        a,_,_=run("君にだけ教えるね。","明日、実家に帰るの。","ところで、お昼は？")
        self.assertLess(a[310],-55)
        self.assertAlmostEqual(a[580],0)

    def test_tag_positions_survive(self):
        a,_,_=run("<soft>君にだけ教えるね。</soft>","<whisper>雨が降るよ。</whisper>")
        self.assertLess(abs(a[130]),20)
        self.assertGreater(abs(a[350]),65)

    def test_generic_voice_description_and_explicit_delivery(self):
        text = "君にだけ教えるね。"
        generic = interpret(dict(text=text, instructions="Japanese female voice"))
        self.assertEqual(generic.beat, "hush")
        marked = interpret(dict(text=text, instructions="soft"))
        self.assertIsNone(marked.beat)
        self.assertEqual(marked.kind, "soft")
        self.assertIsNone(interpret(dict(text=text), classic=True).beat)

    def test_no_forecast_of_a_side_change(self):
        a,_,_=run("ねえ、ちょっといい？","右耳から始めよう。")
        self.assertLess(abs(a[120]),12)
        self.assertGreater(a[360],30)

    def test_quiet_bedtime_without_ear_jump(self):
        a,d,_=run("そろそろお布団に入ろう。","目を閉じてね。","おやすみ。")
        self.assertLess(abs(a[100]),25)
        self.assertTrue(30<abs(a[520])<52)
        self.assertGreater(d[520],d[100])

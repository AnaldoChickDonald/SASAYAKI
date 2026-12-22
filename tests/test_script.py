"""Script delivery, clip assembly, and continuous spatial rendering."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

from sasayaki import RATE
from sasayaki.direction import interpret, Cue, plan
from sasayaki.script import render_script, _stereo


class DirectionTests(unittest.TestCase):
    def test_soft_whisper_and_ambiguous_words(self):
        for text, expected in [
            ("<soft>おかえり。</soft>", "soft"),
            ("<soft>[intimate, breathy]おかえり。</soft>", "intimate"),
            ("<WHISPER>三、二、一。</WHISPER>", "whisper"),
            ("<soft>[soft inhale]深呼吸して。</soft>", "breath"),
            ("[耳元で][囁き]ねえ。", "whisper"),
            ("<soft>耳元で囁くね。</soft>", "whisper"),
            ("[kiss]んっ", "kiss"), ("[キス音]", "kiss"),
            ("<whisper>[kiss]</whisper>", "contact"),
            ("キスという言葉の意味は？", "front"),
            ("[no kiss]おはよう。", "front"),
            ("<whisper>動かないで。</whisper>", "hold"),
            ("今日もよく頑張ったね。", "care"),
        ]:
            self.assertEqual(interpret(dict(text=text)).kind, expected, text)
        line = dict(text="<soft>おかえり。</soft>", instructions="soft whisper-like close-mic")
        self.assertEqual(interpret(line).kind, "intimate")

    def test_nonverbal_is_not_always_contact(self):
        for tag, kind in [("[wet mouth and tongue sounds]", "contact"),
                          ("[lip-smacking sounds]", "contact"),
                          ("[吐息]", "breath"), ("[bell]", "hold")]:
            self.assertEqual(interpret(dict(text=tag, nonverbal=True)).kind, kind)
        self.assertEqual(interpret(dict(text="ん", nonverbal=True, id="03_ear_lick_sfx")).kind, "contact")

    def test_inline_accents_preserve_delivery(self):
        for tag in ("soft","whisper"):
            cue = interpret(dict(text=f"<{tag}>大丈夫。[kiss]ここだよ。</{tag}>"))
            self.assertEqual(len(cue.events), 1)
            self.assertEqual(cue.kind, tag)
            a,d,_ = plan([("one",0,RATE*4,cue)], RATE*4, "left")
            self.assertLessEqual(a.max(), 0)
            self.assertGreater(d.max(), d[-1]+.08)
            if tag == "soft":
                self.assertLess(-a.min(), 30)
            else:
                self.assertLess(a.max(), -70)

    def test_contact_respects_previous_side_and_pauses(self):
        kiss = Cue("kiss")
        a, _, _ = plan([("a",0,RATE,kiss)], RATE,"left")
        self.assertGreater(a.min(), -25)
        a, _, _ = plan([("a",0,RATE,Cue("whisper")),("b",RATE,2*RATE,kiss)],2*RATE,"left")
        self.assertAlmostEqual(a[-1], -76.)  # Keep the established whisper bearing.
        x = np.zeros(4*RATE)
        x[2*RATE:] = .1
        a, d, _ = plan([("a",0,len(x),Cue("soft",(.5,)))],len(x),"left",x)
        self.assertGreater(d[300],d[200]+.2)

    def test_lookahead_rest_and_side(self):
        cues = [Cue(x) for x in ("intimate","breath","contact","whisper","soft","hold")]
        spans = [(str(i),i*RATE,(i+1)*RATE,c) for i,c in enumerate(cues)]
        spans.append(("rest", 10*RATE,11*RATE,Cue("hold")))
        left, d, report = plan(spans, 11*RATE,"left")
        right, _, _ = plan(spans, 11*RATE,"right")
        np.testing.assert_allclose(right, -left)
        self.assertEqual(report[1]["cue"],"prepare")
        self.assertGreater(right[200],80)
        self.assertGreater(right[400:600].min(),65)
        self.assertEqual(right[-1], 0)
        self.assertLess(np.max(abs(np.diff(right))), 2)
        self.assertLessEqual(d.max(), .95)

    def test_seams_on_multiple_sweeps(self):
        x = np.random.default_rng(7).normal(0,.08, RATE*3).astype("f")
        spans = [(str(i),i*RATE//2,(i+1)*RATE//2,Cue(k)) for i,k in enumerate(
            ("soft","whisper","contact","breath","care","whisper"))]
        controls = plan(spans,len(x),"left")[:2]
        y = np.concatenate(list(_stereo(x,*controls)))
        with patch("sasayaki.script.BLOCK", RATE//3):
            z = np.concatenate(list(_stereo(x,*controls)))
        np.testing.assert_allclose(y,z,atol=1e-6)


class FileTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)
        self.script = self.path/"lines.json"
        self.timeline = self.path/"timeline.json"
        self.out = self.path/"out.wav"
        self.lines = [dict(id="a",text="<soft>最初</soft>"),
                      dict(id="b",text="<whisper>続き</whisper>")]
        self.clips = [dict(file="a.wav", gap_ms=200,fade_in_ms=20),
                      dict(id="b",file="b.wav", crossfade_ms=35,fade_out_ms=20)]
        for name,rate in [("a",24000),("b",RATE)]:
            x = .14*np.sin(2*np.pi*400*np.arange(rate)/rate)
            sf.write(self.path/(name+".wav"),x,rate)

    def run_files(self, **opts):
        self.script.write_text(json.dumps(dict(lines=self.lines)),encoding="utf-8-sig")
        self.timeline.write_text(json.dumps(dict(clips=self.clips)),encoding="utf8")
        return render_script(self.script,self.timeline,self.out,**opts)

    def test_takes(self):
        report = self.run_files()
        self.assertEqual(report[1]["startSec"],1.165)
        x,sr = sf.read(self.out)
        self.assertEqual((sr,len(x),x.shape[1]),(RATE,103920,2))
        self.assertEqual(sf.info(self.out).subtype,"PCM_24")
        self.assertLess(np.max(abs(x)),1.)
        self.assertLess(np.max(abs(x[:6000])),1e-6)
        self.assertGreater(np.std(x[-12000:,0]),np.std(x[-12000:,1])*3)
        with self.assertRaises(FileExistsError):
            self.run_files()

    def test_timestamps_and_take_order(self):
        self.clips = [dict(id="b",startSec=0,endSec=.6),dict(id="a",startSec=.57,endSec=1)]
        with self.assertRaises(ValueError):
            self.run_files()
        report = self.run_files(master=self.path/"b.wav",side="right")
        self.assertEqual(report[0]["cue"],"whisper")
        self.assertGreater(report[0]["degrees"],65)
        self.assertEqual(sf.info(self.out).frames,RATE)

    def test_bad_inputs_leave_no_output(self):
        for clip in [dict(file="a.wav",crossfade_ms=5,gap_ms=5),dict(id="b",file="../a.wav"),
                     dict(file="a.wav", gain_db=float("nan")),dict(file="wrong.wav"),
                     dict(id="a",file="a.wav",soft_knee=1.)]:
            self.clips = [clip]
            with self.assertRaises(ValueError):
                self.run_files()
            self.assertFalse(self.out.exists())
        self.lines.append(self.lines[0])
        with self.assertRaises(ValueError):
            self.run_files()

    def test_bad_master(self):
        for end in (.5,1.15,-1,float("nan")):
            self.clips = [dict(id="a",startSec=0,endSec=end)]
            with self.assertRaises(ValueError):
                self.run_files(master=self.path/"a.wav")
            self.assertFalse(self.out.exists())

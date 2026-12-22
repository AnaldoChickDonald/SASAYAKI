"""Waveform-aware staging on a fixed master clock."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import numpy as np
import soundfile as sf

from sasayaki.direction import interpret, plan
from sasayaki.dsp import RATE
from sasayaki.script import render_script
from sasayaki.script_sync import HZ, measure
from sasayaki.staging import arrange


def tone(ticks, level=.12, freq=200):
    return level*np.sin(2*np.pi*freq*np.arange(ticks*(RATE//HZ))/RATE)


def quiet(ticks):
    return tone(ticks, 0.)


def air(ticks=30):
    noise = np.random.default_rng(123).normal(0,.017,ticks*(RATE//HZ))
    wave = np.convolve(noise, np.ones(6)/6, "same")
    return wave*(.23+.77*np.hanning(len(wave)))


def trace(*takes, sync=True, side="left"):
    x = np.concatenate([audio for _,audio in takes])
    spans, lines, times = [], [], []
    pos = 0
    for i, (text, audio) in enumerate(takes):
        end = pos+len(audio)
        lines.append(dict(text=text))
        spans.append((str(i),pos,end,interpret(lines[-1])))
        times.append((pos/RATE,end/RATE))
        pos = end
    steps, _ = arrange(lines,times=times)
    original = x.copy()
    result = plan(spans,len(x),side,x,steps=steps,sync=sync)
    np.testing.assert_array_equal(original,x)
    return result


class DetectorTests(unittest.TestCase):
    def test_separate_inhale(self):
        x = np.r_[quiet(12),air(),quiet(10),tone(80),quiet(17)]
        for gain in (1.,.04,2.):
            m = measure(x*gain, 0, len(x))
            self.assertEqual(m.breath, (12,42))
            self.assertEqual((m.onset,m.tail), (52,132))

    def test_false_positives(self):
        rng = np.random.default_rng(2)
        noise = rng.normal(0,.006,30*480)
        cases = (tone(30,.01)*np.hanning(len(noise)), air(6), noise,
                 tone(30,.01,7600), np.diff(noise)*np.hanning(len(noise)-1))
        for event in cases:
            x = np.r_[quiet(10),event,quiet(15),tone(70),quiet(14)]
            self.assertIsNone(measure(x,0,len(x)).breath)
        # Unbroken unvoiced speech followed directly by a vowel.
        x = np.r_[quiet(18),air(),tone(82),quiet(15)]
        self.assertIsNone(measure(x,0,len(x)).breath)

    def test_no_noise_or_click_only_detection(self):
        for x in (quiet(100), tone(10), np.r_[quiet(50),1.,quiet(60)],
                  np.random.default_rng(1).normal(0,.01,RATE)):
            self.assertIsNone(measure(x,0,len(x)))

    def test_word_gap_and_fading_tail(self):
        fading = tone(46)*np.geomspace(1,.014,46*480)
        x = np.r_[quiet(10),tone(28),quiet(6),tone(25),quiet(40),tone(31),fading,quiet(24)]
        m = measure(x,0,len(x))
        self.assertEqual(m.pause,(69,109))
        self.assertGreaterEqual(m.tail,185)


class MotionTests(unittest.TestCase):
    def test_voice_not_clip_start_sets_motion(self):
        one = ("こんにちは。",np.r_[quiet(12),tone(70),quiet(45)])
        def begin(gap):
            # Hold both duration and utterance constant; shift the leading
            # silence only. The scene model itself also uses total duration.
            return trace(one,("君にだけ教えるね。",np.r_[quiet(gap),tone(90),quiet(90-gap)]))
        a,_,rows=begin(25)
        b,_,later=begin(75)
        self.assertEqual(rows[1]["sync"],"gap")
        self.assertAlmostEqual(later[1]["motionWindowSec"][1]-rows[1]["motionWindowSec"][1],.5)
        self.assertGreater(abs(a[150]),abs(b[150])+30)
        self.assertAlmostEqual(a[-1],b[-1])

    def test_breath_drives_sweep_in_both_ears(self):
        seq = (("ちょっといい？",np.r_[quiet(15),tone(76),quiet(50)]),
               ("君にだけ教えるね。",np.r_[air(),quiet(15),tone(95),quiet(10)]))
        left,depth,rows=trace(*seq)
        right,d,_=trace(*seq,side="right")
        self.assertEqual(rows[1]["sync"],"breath")
        self.assertLess(left[171],left[141]-18)
        self.assertLess(left[186],-58)
        self.assertEqual(rows[1]["possibleBreathSec"],[1.41,1.71])
        np.testing.assert_allclose(left,-right)
        np.testing.assert_allclose(depth,d)
        self.assertLess(np.max(abs(np.diff(left))),2.1)

    def test_tag_is_not_enough_to_infer_a_breath(self):
        for start, expected in [(air(), True), (quiet(30), False)]:
            _,_,rows=trace(("こんにちは。",np.r_[tone(90),quiet(50)]),
                           ("[soft inhale]こんにちは。", np.r_[start,quiet(12),tone(100),quiet(13)]))
            self.assertEqual(rows[-1].get("sync")=="breath",expected)
            self.assertEqual(rows[-1]["cue"],"breath")

    def test_hold_through_last_vowel_then_recede(self):
        first = np.r_[quiet(20),tone(90),tone(44)*np.geomspace(1,.016,44*480)]
        seq = (("君にだけ教えるね。", first),
               ("そういえば。", np.r_[tone(125),quiet(30)]))
        a,_,r=trace(*seq)
        self.assertEqual(r[1]["sync"],"tail")
        self.assertLess(a[154],-63)
        self.assertLess(abs(a[154]-a[125]),1.)
        self.assertLess(abs(a[165]-a[125]),3.)
        self.assertLess(abs(a[-1]),1.)
        self.assertGreaterEqual(r[1]["motionWindowSec"][0],r[0]["tailEndSec"]+.2)

    def test_silence_in_phrase_lands_before_final_words(self):
        x = np.r_[quiet(15),tone(38),quiet(65),tone(72),quiet(15)]
        a,d,r=trace(("耳かきしよう。",x),("はい、いくよ。",x),("はい、おしまい。",x))
        for row in r[1:]:
            self.assertEqual(row["sync"],"pause")
        self.assertTrue(30 < abs(a[245]) < 46)
        self.assertGreater(abs(a[335]),60)
        self.assertGreater(abs(a[450]),63)
        self.assertLess(abs(a[540]),6)
        self.assertLess(np.max(abs(np.diff(a))),2.1)
        self.assertGreaterEqual(np.min(d),0.)

    def test_no_gesture_created_by_audio(self):
        x=np.r_[quiet(20),air(),quiet(45),tone(75),quiet(22)]
        for text in ("こんにちは。","動かないで。","[kiss]","耳かきを買ったよ。","[whisper]うん。[kiss]"):
            a,d,r=trace((text,x))
            orig,dep,_=trace((text,x),sync=False)
            np.testing.assert_array_equal(a,orig)
            np.testing.assert_array_equal(d,dep)
            self.assertNotIn("sync",r[0])

    def test_side_change_stays_a_single_crossing(self):
        x = np.r_[quiet(20),tone(60),quiet(38),tone(80),quiet(12)]
        a,d,r=trace(("右耳から。",x),("反対の耳も。",x))
        self.assertGreater(a[160],20)
        self.assertLess(a[-30],-20)
        self.assertEqual(np.count_nonzero(np.diff(np.signbit(a))),1)
        self.assertNotIn("sync",r[-1])

    def test_overlap_and_silence_fall_back(self):
        lines=[dict(text="こんにちは。"),dict(text="君にだけ教えるね。")]
        steps,_=arrange(lines)
        x=np.r_[tone(140),quiet(40),tone(110),quiet(20)]
        spans=[("a",0,160*480,interpret(lines[0])),("b",135*480,len(x),interpret(lines[1]))]
        for audio in (x,x*0):
            actual=plan(spans,len(x),"left",audio,steps=steps)
            old=plan(spans,len(x),"left",audio,steps=steps,sync=False)
            self.assertNotIn("sync",actual[2][1])
            np.testing.assert_array_equal(actual[0],old[0])

    def test_master_duration_and_legacy_modes(self):
        with TemporaryDirectory() as tmp:
            root=Path(tmp)
            x=np.r_[quiet(40),tone(45),quiet(35),tone(90),quiet(10)]
            sf.write(root/"mono.wav",x,RATE)
            lines=root/"lines.json"
            clips=root/"clips.json"
            lines.write_text(json.dumps(dict(lines=[dict(id="a",text="君にだけ教えるね。")])))
            clips.write_text(json.dumps(dict(clips=[dict(id="a",startSec=0,endSec=len(x)/RATE)])))
            for mode in ({},{"classic":True},{"flow":True}):
                rendered=[]
                for sync in (False,True):
                    dest=root/f"take-{len(list(root.glob('take-*.wav')))}.wav"
                    r=render_script(lines,clips,dest,master=root/"mono.wav",sync=sync,**mode)
                    y,sr=sf.read(dest)
                    self.assertEqual((sr,y.shape),(RATE,(len(x),2)))
                    self.assertTrue(np.isfinite(y).all() and np.max(abs(y))<1)
                    self.assertEqual("sync" in r[0],sync and not mode)
                    rendered.append(y)
                self.assertEqual(np.array_equal(*rendered),bool(mode))

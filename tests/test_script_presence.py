"""Continuity, cue authority, acoustic limits and isolation for scene staging."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

from sasayaki.direction import interpret, plan
from sasayaki.dsp import RATE
from sasayaki.script import _stereo, _ramp, render_script
from sasayaki.script_input import plan_script
from sasayaki.script_presence import animate, directivity, feelings
from sasayaki.staging import arrange


def scene(*texts, times=None, side="left"):
    lines = [dict(text=t) for t in texts]
    cues = [interpret(x) for x in lines]
    if times is None:
        times = [(i*2.5,i*2.5+2) for i in range(len(lines))]
    steps,_ = arrange(lines,cues=cues,times=times)
    states = feelings(lines,cues,steps,times)
    spans = [(str(i),round(a*RATE),round(b*RATE),cues[i]) for i,(a,b) in enumerate(times)]
    a,d,rows = plan(spans,spans[-1][2],side,steps=steps,expression=states)
    for row,step in zip(rows,steps):
        row.update(scene=step.scene,phase=step.action)
    face = animate(a,d,rows,states)
    return states,a,d,face,rows


class PresenceTests(unittest.TestCase):
    def test_fades_and_reacts_to_new_feeling(self):
        s,a,d,face,rows = scene("照れちゃう。","うん。","ほんとに？","すごく嬉しいよ。","そうだね。")
        self.assertEqual([m.mood for m in s],["shy","shy","shy","joy","joy"])
        self.assertTrue(s[0].strength>s[1].strength>s[2].strength)
        self.assertTrue(s[2].warmth < s[3].warmth)
        self.assertLess(d[340],0)
        self.assertGreater(d[860],0)
        self.assertLess(a[360],-5)
        self.assertGreater(rows[0]["turnDb"],rows[1].get("turnDb",0.))
        self.assertLessEqual(face.max(),1.31)

    def test_acknowledgements_cannot_refresh_emotion(self):
        s,*_ = scene("よく頑張ったね。", *(["うん。"]*10))
        self.assertTrue(s[1].mood)
        self.assertFalse(s[-1].mood)
        self.assertFalse(any(m.fresh for m in s[1:]))

    def test_short_pauses_only_and_no_state_leak(self):
        for times in ([(0,2),(5.1,7)],[(0,2),(1.9,4)]):
            s,*_ = scene("嬉しいよ。","うん。",times=times)
            self.assertFalse(s[-1].mood)
        self.assertFalse(scene("うん。")[0][0].mood)

    def test_explicit_and_negative_cues_win(self):
        for text in ("そういえば。","話は変わるけど。","そのままの位置で。","嬉しくないよ。",
                     "『照れちゃう』って言った。","<soft>だいすき。</soft>","[kiss]","今日は天気がいいね。"):
            s,*_ = scene("やったね！",text,"うん。")
            self.assertTrue(s[0].mood)
            self.assertFalse(s[1].mood,text)
            self.assertFalse(s[2].mood,text)

    def test_turn_does_not_change_ear_or_reopen_scene(self):
        lines = ("君にだけ教えるね。","照れちゃう。","うん。","ところで、明日は？")
        _,a,d,f,rows = scene(*lines)
        _,r,e,g,_ = scene(*lines,side="right")
        self.assertIsNotNone(f)
        np.testing.assert_allclose(r,-a)
        np.testing.assert_allclose(g,f)
        np.testing.assert_allclose(e,d)
        self.assertTrue(np.all(a[120:660]<-50))
        self.assertLessEqual(np.max(a),0.)
        self.assertAlmostEqual(a[-1],0.)
        self.assertNotIn("emotion",rows[-1])
        self.assertLessEqual(np.max(abs(np.diff(a))),2.)

    def test_no_micro_motion_during_crossing(self):
        *_,r = scene("右耳から始めるね。","今度は反対の耳も。")
        self.assertEqual(r[1]["cue"],"cross")
        self.assertNotIn("turnDb",r[1])

    def test_pause_and_short_voice_are_respected(self):
        s,a,d,_,rows = scene("お疲れさま。")
        rows[0].update(pauseSec=[.3,1.7])
        self.assertIsNone(animate(a,d,rows,s))
        self.assertIsNone(scene("照れちゃう。",times=[(0,.34)])[3])

    def test_preview_resets_and_does_not_contain_source(self):
        with TemporaryDirectory() as tmp:
            p=Path(tmp)/"story.txt"
            p.write_text("照れちゃう。\nほんとに？\nところで。",encoding="utf8")
            out=plan_script(p)
            self.assertTrue(out[1]["carried"])
            self.assertNotIn("emotion",out[-1])
            self.assertNotIn("ほんとに",json.dumps(out,ensure_ascii=False))
            self.assertTrue(all("emotion" not in r for r in plan_script(p,presence=False)))


class RenderingTests(unittest.TestCase):
    def test_turn_is_symmetric_with_bounded_treble_loss(self):
        # Check the transfer at the strongest setting without any HRTF change.
        gain=1-10**(-1.30/20)
        x=np.zeros(201,dtype="f")
        x[100]=1
        directivity(x,np.full(len(x),gain,dtype="f"))
        np.testing.assert_allclose(x,x[::-1])
        self.assertAlmostEqual(float(x.sum()),1.,places=6)
        db=20*np.log10(abs(np.fft.rfft(x,n=RATE)))
        self.assertGreater(db[1000],-.04)
        self.assertLess(db[8000],-.5)
        self.assertGreater(db.min(),-1.301)
        self.assertLess(db.max(),.001)

    def test_uniform_control_clock_padding_and_subblocks(self):
        data=np.random.default_rng(21).uniform(-80,80,301)
        for start,end in [(-6144,95153),(12,21),(36995,177120)]:
            ref=np.interp(np.arange(start,end),np.arange(len(data))*480,data)
            np.testing.assert_allclose(_ramp(data,start,end),ref,atol=2.e-5)

    def test_stereo_no_block_seams(self):
        s,a,d,f,rows = scene("お疲れさま。","うん。","照れちゃう。")
        x=np.random.default_rng(777).normal(0,.03,(len(a)-1)*480).astype("f")
        before=x.copy()
        y=np.concatenate(list(_stereo(x,a,d,f)))
        with patch("sasayaki.script.BLOCK",RATE//3+123):
            z=np.concatenate(list(_stereo(x,a,d,f)))
        np.testing.assert_array_equal(x,before)
        np.testing.assert_allclose(y,z,atol=2e-6)
        self.assertEqual(len(x),len(y))

    def test_render_legacy_and_new_modes(self):
        with TemporaryDirectory() as tmp:
            d=Path(tmp)
            src=d/"lines.json"
            clips=d/"clips.json"
            src.write_text(json.dumps(dict(lines=[dict(id="a",text="照れちゃうね。")])))
            clips.write_text(json.dumps(dict(clips=[dict(id="a",file="a.wav")])))
            sf.write(d/"a.wav",.09*np.sin(np.arange(RATE*2)*.04),RATE)
            for name,mode in [("current",{}),("flow",dict(flow=True)),("classic",dict(classic=True))]:
                ys=[]
                for enabled in (False,True):
                    target=d/f"{name}-{enabled}.wav"
                    rows=render_script(src,clips,target,presence=enabled,**mode)
                    self.assertEqual("emotion" in rows[0],enabled and not mode)
                    x,sr=sf.read(target)
                    self.assertEqual(x.shape,(2*RATE,2))
                    self.assertTrue(np.isfinite(x).all() and abs(x).max()<1)
                    ys.append(x)
                self.assertEqual(np.array_equal(*ys),bool(mode))

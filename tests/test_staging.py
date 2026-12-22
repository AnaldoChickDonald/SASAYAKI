import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import numpy as np
import soundfile as sf

from sasayaki import staging
from sasayaki.direction import interpret, plan
from sasayaki.dsp import RATE
from sasayaki.script_input import plan_script, render_text
from sasayaki.script import render_script


def run(*sentences, side="left", llm=None):
    lines = [dict(text=t) for t in sentences]
    spans = [(str(i), i*2*RATE, (i+1)*2*RATE, interpret(line)) for i,line in enumerate(lines)]
    with patch("sasayaki.script_llm.suggestions", return_value=llm):
        steps, _ = staging.arrange(lines, llm_port=8081 if llm else None)
    a, d, _ = plan(spans, len(spans)*2*RATE, side, steps=steps)
    return a[150::200], d[150::200], steps


class SceneTests(unittest.TestCase):
    def test_fetch_then_same_ear(self):
        a,d,s = run("耳かきしてあげる。","綿棒を取ってくるね。","ええと。","お待たせ。",
                    "はい、いくよ。","どうかな？","おしまい。",side="right")
        self.assertEqual([x.action for x in s],["approach","fetch","away","resume","work","check","leave"])
        self.assertGreater(a[0],28)
        self.assertTrue(a[1]==a[2]==a[-1]==0)
        self.assertTrue(28<a[3]<45 and min(a[4:6])>60)
        self.assertGreater(d[4], d[3])

    def test_no_bounce_during_a_lead_in(self):
        a,_,s = run("ちょっといい？","廊下に誰もいないね。","君にだけ教えるね。")
        self.assertTrue(12<abs(a[0])<25 and abs(a[0]-a[1])<5 and abs(a[2])>60)
        self.assertEqual(s[1].action,"prepare")

    def test_only_a_pair_implies_bedtime(self):
        self.assertEqual(run("電気を消すね。")[2][0].scene,"chat")
        self.assertEqual(run("まだ起きてたの？","電気、消すね。")[2][-1].scene,"sleep")
        self.assertEqual(run("まだ起きてたの？","ところで。","電気、消すね。")[2][-1].scene,"chat")
        self.assertEqual(run("顔が赤いよ。","測ってみようか。")[2][-1].scene,"nursing")

    def test_prop_can_establish_scene(self):
        _,_,s = run("体温計を取ってくるね。","お待たせ。","測るよ。")
        self.assertEqual([x.scene for x in s],["nursing"]*3)

    def test_distinct_scenes(self):
        cases = [("肩をほぐすね。","massage",37,50),("おでこを見せてね。","nursing",22,34),
                 ("添い寝しようか。","sleep",33,47),("よしよし。","comfort",32,45)]
        for text, scene, lo, hi in cases:
            a,d,steps = run("ちょっといい？",text,"ゆっくり。","そういえば、明日は？")
            self.assertEqual(steps[0],staging.Step(scene,"prepare"))
            self.assertTrue(0 < abs(a[0]) < abs(a[1]) < abs(a[2]))
            self.assertTrue(lo < abs(a[2]) < hi)
            self.assertEqual(a[-1],0)

    def test_hold_during_secret_then_change_topic(self):
        a,_,s=run("ねえ、ちょっといい？","君にだけ教えるね。","明日、発表なの。","半分こしよっか。","ところで。")
        self.assertTrue(10<abs(a[0])<25)
        self.assertTrue(min(abs(a[1:4]))>58)
        self.assertEqual(a[-1],0)
        self.assertLess(abs(run("ねえ、ちょっといい？","明日は雨が降るよ。")[0][0]),10)

    def test_no_repeated_approach_during_reading(self):
        a,_,_=run("おやすみ。",*[f"羊が{i}匹。" for i in range(12)])
        self.assertLess(max(abs(a[2:])),5)

    def test_keep_explicit_and_reject_false_triggers(self):
        a,_,_=run("<soft>こんにちは。</soft>","右耳で囁くね。","もう近づかないで。",
                  "映画の『君にだけ教えるね』","耳かきの予約をしよう。",llm=["private"]*5)
        self.assertTrue(abs(a[0])<20 and a[1]>65 and max(abs(a[2:]))<5)

    def test_no_expired_return(self):
        steps,_=staging.arrange([dict(text=t) for t in ("耳かきしよう。","取ってくるね。","お待たせ。")],
                                times=[(0,2),(2,4),(20,21)])
        self.assertEqual(steps[-1].scene,"chat")

    def test_use_model_only_when_corroborated(self):
        a,_,_=run("今日はね。","あのさ。","うふふ。",llm=["chat","private","chat"])
        self.assertLess(max(abs(a)),25)
        a,_,s=run("今なら大丈夫。","まだ誰も知らないよ。",llm=["private","private"])
        self.assertTrue(30<abs(a[0])<50 and abs(a[1])>65)
        steps = staging._resolve(["",""],["private"]*2,[(0,1),(12,13)])
        self.assertEqual(steps,["",""])


class TextTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.d = Path(tmp.name)
        self.source = self.d/"dialogue.txt"
        self.source.write_text("綿棒を取ってくるね。\n\nお待たせ。\nはい、いくよ。\n",encoding="utf-8-sig")

    def test_preview_does_not_connect_or_leak_text(self):
        out = self.d/"scene.json"
        with patch("sasayaki.script_llm._request") as req:
            report=plan_script(self.source,out)
            req.assert_not_called()
        self.assertEqual([s["phase"] for s in report], ["fetch","resume","work"])
        self.assertNotIn("綿棒",out.read_text("utf8"))
        self.assertRaises(ValueError,plan_script,self.source,out)

    def test_malformed_model_reply_reverts(self):
        expected=plan_script(self.source)
        model={"data":[{"id":"test"}]}
        for reply in (["ear"],["ear","chat","execute"],"bad",["ear",{},"out"]):
            response={"choices":[{"message":{"content":json.dumps(dict(roles=reply))}}]}
            with patch("sasayaki.script_llm._request", side_effect=[model,response]):
                report = plan_script(self.source,llm_port=1024)
            self.assertEqual(report,[dict(r,planner="fallback") for r in expected])
        with patch("sasayaki.script_llm._request",side_effect=TimeoutError):
            self.assertEqual(plan_script(self.source,llm_port=1024)[0]["planner"],"fallback")

    def test_valid_model_payload_excludes_paths_and_instructions(self):
        path=self.d/"lines.json"
        path.write_text(json.dumps({"lines":[dict(text=t,id="sensitive", instructions="metadata")
                                             for t in ("まだ誰も知らないの。","今ならいいよ。")]}))
        with patch("sasayaki.script_llm._request", side_effect=[{"data":[{"id":"test"}]},
                   {"choices":[{"message":{"content":'{"roles":["private","private"]}'}}]}]) as req:
            result=plan_script(path,llm_port=7777)
        self.assertEqual(result[1]["planner"],"llm")
        self.assertEqual(result[1]["phase"],"work")
        self.assertNotIn("sensitive",str(req.call_args))
        self.assertNotIn("metadata",str(req.call_args))

    def test_chunk_failure_discards_all_results(self):
        self.source.write_text("話そうよ。\n"*42,encoding="utf8")
        with patch("sasayaki.script_llm._request",return_value={"data":[{"id":"test"}]}), \
             patch("sasayaki.script_llm._batch",side_effect=[["private"]*40, TimeoutError]):
            result=plan_script(self.source,llm_port=7777)
        self.assertTrue(all(r["scene"]=="chat" and r["planner"]=="fallback" for r in result))

    def test_speech_then_render(self):
        def take(port,body,dest):
            self.assertEqual(body["voice"],"test")
            sf.write(dest,.1*np.sin(.05*np.arange(RATE)),RATE)
        out=self.d/"out.wav"
        meta={"data":[dict(id="irodori-test", defaults={"voice":"test"})]}
        with patch("sasayaki.desktop.get_json",return_value=meta), patch("sasayaki.script_input._speak",side_effect=take):
            result=render_text(self.source,out,tts_port=8080)
            self.assertEqual(sf.info(out).channels,2)
            self.assertEqual(result[-1]["phase"],"work")
            self.assertRaises(ValueError,render_text,self.source,out,tts_port=8080)

    def test_timeline_order_and_repeated_id(self):
        text=self.d/"lines.json"
        text.write_text(json.dumps({"lines":[dict(id="a",text="どうかな？"),dict(id="b",text="耳かきするね。")]}))
        clips=self.d/"clips.json"
        clips.write_text(json.dumps({"clips":[dict(id=k,file="a.wav") for k in "aba"]}))
        sf.write(self.d/"a.wav",np.zeros(RATE),RATE)
        report=render_script(text,clips,self.d/"out.wav")
        self.assertEqual(report[0]["scene"],"chat")
        self.assertEqual(report[2]["phase"],"check")

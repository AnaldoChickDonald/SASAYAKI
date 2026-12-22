"""Ear intensity selection, continuity and fixed overrides."""
import json
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

from sasayaki import Scene, EarSettings, RATE, ear, render
from sasayaki.script import _stereo


class AutoIntensity(unittest.TestCase):
    def test_random_ear_is_stable_until_return(self):
        from unittest.mock import patch
        x = np.zeros(RATE, dtype="f")
        for side, other in (("left","right"), ("right","left")):
            with patch("sasayaki.core.choice", side_effect=[side,other]) as pick:
                s = Scene()
                s.delivery("うん。", request="囁いて")
                for req in ("囁いて", "耳かきして", "ささやいてくれる？", "そっと囁いて", "耳元に来て", "耳元で話して", "息を吹きかけて"):
                    self.assertEqual(s.resolve(req), side+"-ear",req)
                for req in ("囁かないで","囁いてほしくない","「囁いて」って言われた","そのまま囁いて","正面で囁いて"):
                    self.assertEqual(s.resolve(req), "front",req)
                s.render(x, request="囁いて", commit=False)
                self.assertEqual(s.position, "front")
                s.commit()
                self.assertEqual(s.position, side+"-ear")
                self.assertEqual(s.resolve("耳元に来て"),side+"-ear")
                self.assertEqual(s.resolve("反対の耳で囁いて"),other+"-ear")
                self.assertEqual(pick.call_count,1)
                s.render(x, request="正面に戻って")
                self.assertEqual(s.resolve("囁いて"),other+"-ear")
                self.assertEqual(s.resolve("右耳で囁いて"),"right-ear")
                self.assertEqual(s.resolve("左耳で囁いて"),"left-ear")
            with patch("sasayaki.core.choice",return_value=side):
                s = Scene()
                s.render(x, listener="囁いて", reply="うん。")
                self.assertEqual(s.position,side+"-ear")
                s = Scene()
                s.render(x, reply="耳かきしてあげるね。")
                s.render(x, reply="はい、反対側もやるね。")
                self.assertEqual(s.position,other+"-ear")
            for text in ("みんなには内緒だよ。","耳かきしてあげるね。"):
                with patch("sasayaki.core.choice",return_value=side):
                    s=Scene()
                    s.render(x,reply=text)
                    self.assertEqual(s.position,side+"-ear")

    def test_live_choices(self):
        x = (.005*np.sin(.13*np.arange(RATE))).astype("f")
        scene = Scene()
        for text, wanted in [("ちょっと耳貸して。", "standard"),
                             ("続きだよ。", "standard"),
                             ("耳かきしてあげるね。", "intimate"),
                             ("反対側もやるね。", "intimate")]:
            scene.render(x, reply=text)
            self.assertEqual(scene.last_path["earIntensity"], wanted)
        for setting in ("natural","standard","intimate"):
            s = Scene(ear_settings=EarSettings(setting, False))
            s.render(x,reply="耳かきしてあげるね。")
            self.assertEqual(s.last_path["earIntensity"], setting)
        s = Scene(position="right-ear")
        s.render(x,request="囁いて",reply="うん。")
        self.assertEqual(s.last_path["earIntensity"], "intimate")
        s.render(x,reply="一緒に寝ようか。",commit=False)
        self.assertEqual(s.last_path["earIntensity"], "intimate")
        s.render(x,reply="一緒に寝ようか。")
        self.assertEqual(s.last_path["earIntensity"], "natural")
        for text, requested in [("耳元でささやくね。","intimate"),("「囁いて」って言われた。","standard")]:
            s = Scene(position="left-ear")
            s.render(x,reply=text)
            self.assertEqual(s.last_path["earIntensity"],requested)

    def test_scripts_change_smoothly_within_ear_only(self):
        rows = [dict(startSec=i, endSec=i+1, scene=s, cue="work")
                for i,s in enumerate(["sleep","private","ear"])]
        track = ear.envelope(rows, 301, EarSettings())
        np.testing.assert_allclose(track[[50,150,250]], [-1,0,1])
        self.assertLess(np.abs(np.diff(track)).max(), .08)
        self.assertEqual([r["earIntensity"] for r in rows], ["natural","standard","intimate"])
        x = (.006*np.sin(.08*np.arange(RATE*3))).astype("f")
        angle = np.full(301, -71.)
        depth = np.full(301, .78)
        def audio(a, opt):
            return np.concatenate(list(_stereo(x, a, depth, report=[r.copy() for r in rows], ear_settings=opt)))
        y = audio(angle,EarSettings())
        for i,setting in enumerate(["natural","standard","intimate"]):
            mid = slice(i*RATE+14000,i*RATE+33000)
            np.testing.assert_allclose(y[mid],audio(angle,EarSettings(setting))[mid],atol=2e-6)
        np.testing.assert_array_equal(audio(angle*0,EarSettings()),audio(angle*0,EarSettings("intimate")))
        np.testing.assert_array_equal(render(x,position="left-ear"),
                                      render(x,position="left-ear",ear_settings=EarSettings("standard")))

    def test_demo_matches_active_setting(self):
        root = Path(__file__).resolve().parents[1]/"demo"/"scenes"
        data = json.loads((root/"scene-data.js").read_text(encoding="utf8").split(" = ",1)[1].strip().rstrip(";"))
        for key, scene in data.items():
            for mode in ("chat", "script"):
                paths = scene["versions"]
                target = dict(secret="standard", care="intimate").get(key,"natural")
                self.assertEqual(paths[mode],paths[mode+"-"+target])
                length = sf.info(root/f"{key}-dry.wav").frames
                for level in ("natural","standard","intimate"):
                    f = root/f"{key}-{paths[mode+'-'+level]}.wav"
                    self.assertEqual(sf.info(f).frames,length)
                    if scene["probe"]:
                        self.assertEqual(paths[mode+"-"+level], mode)
                        self.assertEqual(sf.info(root/f"{key}-probe-{level}.wav").frames,length)
            self.assertEqual(scene["probe"], key in ("sleep","rest","bye"))

"""Direction-free demonstrations and live context boundaries."""
import json
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
import numpy as np
import soundfile as sf

from sasayaki import RATE, Scene, staging

DEMO = Path(__file__).resolve().parents[1] / "demo" / "scenes"


class SituationTests(TestCase):
    def test_mirrored_care_and_cancellation(self):
        x = np.zeros(RATE, dtype="f")
        for side, other in (("left", "right"), ("right", "left")):
            s = Scene(secret_side=side)
            s.render(x, reply="耳かきしてあげるね。", commit=False)
            self.assertEqual(s.position, "front")
            s.render(x, reply="反対側もやるね。")
            self.assertEqual(s.position, "front")
            for text, at in (("耳かきしてあげるね。", side), ("痛くない？", side),
                             ("はい、反対側もやるね。", other), ("反対側もやるね。", other)):
                s.render(x, reply=text)
                self.assertEqual(s.position, at+"-ear")
            s.render(x, reply="はい、おしまい。")
            self.assertEqual(s.position, "front")

    def test_expiry_and_priority(self):
        x = np.zeros(RATE, dtype="f")
        with patch("sasayaki.core.monotonic", return_value=0) as now:
            s = Scene()
            s.render(x, reply="耳かきしてあげるね。")
            now.return_value = 30.
            s.render(x, reply="反対側もやるね。")
            self.assertEqual(s.position, "front")
        for scene in [Scene(motion="off"), Scene(adaptive=False)]:
            scene.render(x, reply="ちょっと耳貸して。実はね。")
            self.assertEqual(scene.position, "front")
        pinned = Scene("right-side")
        pinned.render(x, reply="ちょっと耳貸して。")
        self.assertEqual(pinned.position, "right-side")
        s = Scene()
        s.render(x, reply="ちょっと耳貸して。", gesture="still")
        self.assertEqual(s.position, "front")
        for text in ("「耳貸して」って言った。", "耳を貸してほしくない。", "ぎゅっとしないで。",
                     "反対側もやるね。", "もう少しそっちに寄ってもいい？"):
            s = Scene()
            s.render(x, reply=text)
            self.assertEqual(s.position, "front", text)
            self.assertNotEqual(staging.arrange([dict(text=text)])[0][0].scene, "private")

    def test_five_scripts(self):
        items = json.loads((DEMO/"lines.json").read_text(encoding="utf8"))
        self.assertEqual(list(items), ["secret","care","sleep","rest","bye"])
        for key, lines in items.items():
            self.assertTrue(all(set(l)=={"text","start","end"} for l in lines))
            self.assertFalse(any(set("左右<>[]") & set(l["text"]) for l in lines))
            reference = sf.info(DEMO/(key+"-dry.wav"))
            for mode in ("chat", "script"):
                x,r = sf.read(DEMO/(key+"-"+mode+".wav"))
                self.assertEqual((x.shape,r), ((reference.frames,2),RATE))
                self.assertTrue(np.isfinite(x).all() and abs(x).max()<1)
                def balance(i):
                    row = lines[i]
                    a,b = round(row["start"]*r),round(row["end"]*r)
                    left,right = x[a:b].std(axis=0)
                    return left/right
                if key=="secret":
                    # The new chat take returns to center for the final line.
                    # Script mode keeps the reveal at the same ear.
                    self.assertGreater(balance(1), 3.)
                    if mode == "script":
                        self.assertGreater(balance(-1), 4.)
                    else:
                        self.assertLess(balance(-1), 1.5)
                if key=="care":
                    self.assertGreater(balance(1), 4.)
                    self.assertLess(balance(-1), .25)
                if key=="sleep":
                    self.assertGreater(balance(-1), 1.5)
                if key=="bye":
                    self.assertAlmostEqual(balance(-1), 1., delta=.12)
        def phases(name):
            return [p.action for p in staging.arrange([dict(text=r["text"]) for r in items[name]])[0]]
        self.assertEqual(phases("bye")[2], "leave")
        self.assertEqual(phases("rest")[-2:], ["approach","work"])
        self.assertEqual(phases("sleep")[-1], "maintain")

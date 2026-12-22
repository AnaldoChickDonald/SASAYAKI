"""Release checks for the independent ear options and their entry points."""
from dataclasses import asdict
from pathlib import Path
import json
import tempfile
import unittest

import numpy as np
import soundfile as sf

from sasayaki import EarSettings, Scene, RATE, convert_wav, render
from sasayaki.desktop import Profile, save_preset, read_preset
from sasayaki.script import _stereo
from sasayaki.server import Server


class EarOptionTests(unittest.TestCase):
    def setUp(self):
        self.x = (.004*np.sin(np.arange(RATE)*.086)).astype("f")

    def test_f_default_and_sides(self):
        for pos in ("left-ear", "right-ear"):
            variants = [render(self.x, position=pos, ear_settings=EarSettings(s))
                        for s in ("natural", "standard", "intimate")]
            np.testing.assert_array_equal(variants[1], render(self.x, position=pos))
            separation = [abs(np.log(y[:,0].std()/y[:,1].std())) for y in variants]
            self.assertLess(separation[0], separation[1])
            self.assertLess(separation[1], separation[2])
            quiet = Scene(pos, ear_settings=EarSettings("standard", False)).render(self.x)
            self.assertGreater(variants[1].std(), quiet.std()*1.8)
        for pos in ("near", "front", "back", "right-side"):
            np.testing.assert_array_equal(render(self.x, position=pos),
                render(self.x, position=pos, ear_settings=EarSettings("intimate", False)))

    def test_script_and_wav(self):
        for flag in (False, True):
            def process(boost):
                return np.concatenate(list(_stereo(self.x, np.full(101, -70.), np.full(101, .77),
                    fidelity=flag, ear_settings=EarSettings("standard", boost))))
            self.assertGreater(process(True).std(), 1.8*process(False).std())
        with tempfile.TemporaryDirectory() as tmp:
            src, dst = Path(tmp)/"in.wav", Path(tmp)/"out.wav"
            sf.write(src, self.x, RATE, subtype="FLOAT")
            opts = dict(position="left-ear", ear_settings=EarSettings("natural", False))
            convert_wav(src, dst, **opts)
            np.testing.assert_allclose(sf.read(dst)[0], render(self.x, **opts), atol=2e-7)

    def test_persistence_and_relay(self):
        ears = EarSettings("intimate", False)
        with tempfile.TemporaryDirectory() as tmp:
            state = Path(tmp)/"state.json"
            old = asdict(Profile())
            del old["ear_settings"]
            state.write_text(json.dumps(old), encoding="utf8")
            self.assertEqual(Profile.load(state).ear_settings, EarSettings())
            p = Profile(ear_settings=ears)
            p.save(state)
            self.assertEqual(Profile.load(state), p)
            preset = state.with_suffix(".sasayaki")
            save_preset(preset, p)
            self.assertEqual(read_preset(preset).ear_settings, ears)
        with Server("http://127.0.0.1:8080", 0, ear_settings=ears) as relay:
            self.assertEqual(relay.snapshot()[-1], ears)
            relay.configure({"mode":"Emotion"}, ear_settings=EarSettings())
            self.assertEqual(relay.snapshot()[-1], EarSettings())
        with self.assertRaises(ValueError):
            EarSettings("invalid")
        with self.assertRaises(ValueError):
            EarSettings("natural", 1)

    def test_demo_alignment(self):
        folder = Path(__file__).resolve().parents[1]/"demo"/"ear"
        clips = [sf.read(folder/(name+".wav")) for name in ("natural","standard","intimate","unboosted")]
        self.assertTrue(all(r == RATE and y.shape == (round(5.8*RATE),2)
                            and np.max(abs(y)) < 1 for y,r in clips))
        base = clips[1][0]
        for i in (0,2,3):
            np.testing.assert_array_equal(base[:2*RATE],clips[i][0][:2*RATE])
            self.assertGreater(np.max(abs(base-clips[i][0])), 1e-5)

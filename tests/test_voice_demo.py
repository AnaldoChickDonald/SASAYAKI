"""Regression checks for the four isolated public voice scenes."""
import hashlib
import json
from pathlib import Path
import unittest

import numpy as np
import soundfile as sf

from sasayaki import Scene
from sasayaki.quality import finish


FOLDER = Path(__file__).resolve().parents[1] / "demo" / "voices"


class VoiceTests(unittest.TestCase):
    def test_voice_comparison(self):
        data = (FOLDER / "tracks.js").read_text(encoding="utf-8")
        rows = json.loads(data.removeprefix("const scenes = ").strip().removesuffix(";"))
        self.assertEqual([row["id"] for row in rows], ["secret", "shy", "sleep", "joy"])
        filenames = set()
        for row in rows:
            self.assertEqual(Scene().delivery(row["line"]), row["style"])
            clips = []
            for mode, track in zip(("irodori", "standard", "emotion"), row["tracks"], strict=True):
                filename = row["id"] + "-" + mode + ".wav"
                self.assertEqual(track["file"], filename)
                filenames.add(filename)
                path = FOLDER / filename
                self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(), track["sha256"])
                x, rate = sf.read(path)
                self.assertEqual(rate, 48000)
                self.assertEqual(len(x)/rate, track["seconds"])
                self.assertEqual(x.ndim, 1 if mode=="irodori" else 2)
                self.assertTrue(np.isfinite(x).all() and .1 < abs(x).max() < 1.)
                clips.append(x)
            raw, standard, emotion = clips
            scene = Scene(secret_side='left')
            reference = scene.render(raw, reply=row["line"], comfort=True)
            finish(reference, "", "normal")
            self.assertEqual(scene.last_gesture, row["cue"])
            expected = [[round(a,3),round(d,4)] for a,d in scene.last_path["points"]]
            self.assertEqual(row["tracks"][1]["path"], expected)
            for track in row["tracks"][1:]:
                self.assertAlmostEqual(len(track["path"])/25, track["seconds"], delta=.041)
                if row["id"] != "secret":
                    self.assertTrue(0 < track["arrive_s"] < track["leave_s"] < track["seconds"])
                    self.assertGreater(track["face_db"], 0)
                    self.assertLess(track["degrees"], 0)
                    self.assertEqual(track["path"][-1], [0, 0])
                    i = round(25*(track["arrive_s"] + track["leave_s"])/2)
                    self.assertAlmostEqual(track["path"][i][0], track["degrees"], places=2)
                    self.assertEqual(track["path"][i][1] < 0, row["id"] == "shy")
                    mid = round(rate*(track["arrive_s"]+track["leave_s"])/2)
                    clip = standard if track is row["tracks"][1] else emotion
                    self.assertGreater(np.std(clip[mid-480:mid+480]), .001)
            np.testing.assert_allclose(standard, reference, atol=1.3e-7)
            self.assertFalse(np.array_equal(standard, emotion))
            if row["id"] == "secret":
                for x in (standard, emotion):
                    levels = np.mean(abs(x[round(rate*row["arrival"]):]), axis=0)
                    self.assertGreater(levels[0], 4*levels[1])
        self.assertEqual({p.name for p in FOLDER.glob("*.wav")}, filenames)

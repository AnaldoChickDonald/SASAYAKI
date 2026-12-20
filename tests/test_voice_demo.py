"""Regression checks for the four isolated public voice scenes."""
import hashlib
import json
from pathlib import Path
import unittest

import numpy as np
import soundfile as sf

from sasayaki import Scene
from sasayaki.gesture import gesture_for


FOLDER = Path(__file__).resolve().parents[1] / "demo" / "voices"


class VoiceTests(unittest.TestCase):
    def test_voice_comparison(self):
        data = (FOLDER / "tracks.js").read_text(encoding="utf-8")
        rows = json.loads(data.removeprefix("const scenes = ").strip().removesuffix(";"))
        self.assertEqual([row["id"] for row in rows], ["secret", "shy", "sleep", "joy"])
        filenames = set()
        for row in rows:
            self.assertEqual(Scene(motion="active").delivery(row["line"]), row["style"])
            self.assertEqual(gesture_for("", row["line"]), row["cue"])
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
            scene = Scene(motion="active")
            reference = scene.render(raw, reply=row["line"], comfort=True)
            np.testing.assert_allclose(standard, reference, atol=1.3e-7)
            self.assertFalse(np.array_equal(standard, emotion))
            if row["id"] == "secret":
                for x in (standard, emotion):
                    levels = np.mean(abs(x[round(rate*row["arrival"]):]), axis=0)
                    self.assertGreater(levels[0], 4*levels[1])
        self.assertEqual({p.name for p in FOLDER.glob("*.wav")}, filenames)

import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

import numpy as np

from sasayaki import Scene, Tuning
from sasayaki.desktop import Profile, read_preset, save_preset


class TuningTests(TestCase):
    x = .1*np.sin(np.arange(48000)*.02)

    def test_file(self):
        p = Profile(character="Shy", tuning=Tuning(90, 123, 110, 35))
        with TemporaryDirectory() as folder:
            path = Path(folder)/"shy.sasayaki"
            save_preset(path, p)
            self.assertEqual(read_preset(path), p)
            data = json.loads(path.read_text())
            for key, value in [("speed", 131), ("lean", True), ("retreat", -1),
                               ("variation", 101), ("config", "invalid")]:
                bad = dict(data, tuning=dict(data["tuning"], **{key: value}))
                path.write_text(json.dumps(bad))
                with self.assertRaises(ValueError):
                    read_preset(path)
            p.save(path)
            self.assertEqual(Profile.load(path), p)
            data = json.loads(path.read_text())
            del data["tuning"]
            path.write_text(json.dumps(data))
            self.assertEqual(Profile.load(path), Profile(character="Shy"))

    def test_repetition_and_preview(self):
        for variation in (0, 60):
            s = Scene(tuning=Tuning(variation=variation))
            results = [s.render(self.x, reply="えへへ。") for i in range(6)]
            np.testing.assert_array_equal(results[0], results[3])
            preview = s.render(self.x, reply="えへへ。", commit=False)
            third = s.render(self.x, reply="えへへ。")
            np.testing.assert_array_equal(preview, third)
            self.assertEqual(np.array_equal(third, results[0]), variation == 0)

    def test_priority(self):
        settings = Tuning(0, 150, 70, 100)
        for opts in (dict(request="右耳に来て"), dict(request="動かないで"),
                     dict(gesture="lean_in"), dict(gesture="ease_back")):
            a = Scene().render(self.x, reply="えへへ。", **opts)
            b = Scene(tuning=settings).render(self.x, reply="えへへ。", **opts)
            np.testing.assert_array_equal(a, b)
        for motion in ("off", "normal"):
            a = Scene(motion=motion).render(self.x, reply="えへへ。")
            b = Scene(motion=motion, tuning=settings).render(self.x, reply="えへへ。")
            self.assertEqual(np.array_equal(a, b), motion == "off")

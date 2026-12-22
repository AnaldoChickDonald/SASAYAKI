import json
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

import numpy as np
import soundfile as sf

from sasayaki.comparison import Comparison
from sasayaki.desktop import Profile, save_preset, read_preset
from sasayaki.quality import finish
from sasayaki.server import Server


class ReleaseTests(TestCase):
    def test_support_report(self):
        from sasayaki.launcher import support_report
        p = Profile(enabled=True, config="private-name.json", port=50999, original="http://localhost:16543")
        with patch("sasayaki.desktop.audio_check", side_effect=RuntimeError("sensitive")):
            report = support_report(p, True)
        self.assertIn("audio_self_test=failed", report)
        self.assertIn("relay=running", report)
        for private in ("private-name", "50999", "localhost", "16543", "sensitive"):
            self.assertNotIn(private, report)

    def test_preset_strips_connection(self):
        p = Profile(mode="Emotion", character="Gentle", cleanup="strong",
                    enabled=True, port=11111, config="client.json")
        with TemporaryDirectory() as folder:
            path = Path(folder)/"voice.sasayaki"
            save_preset(path, p)
            self.assertEqual(read_preset(path), Profile(mode="Emotion", character="Gentle", cleanup="strong"))
            data = json.loads(path.read_text())
            self.assertEqual(set(data), {"motion","mode","cleanup","character"})
            for key, value in [("port", 1234), ("mode", "other"), ("cleanup", "other")]:
                path.write_text(json.dumps(dict(data, **{key:value})))
                with self.assertRaises(ValueError):
                    read_preset(path)

    def test_strengths(self):
        x = np.zeros(48000, "f")
        for offset, hz in [(2400, 230), (19200, 950), (35000, 360)]:
            x[offset:offset+9600] = .2*np.sin(np.arange(9600)*hz*2*np.pi/48000)
        for name, gain in [("normal", .008), ("off", 1.), ("strong", .001)]:
            y = np.column_stack([x,x])
            result = finish(y, cleanup=name)
            self.assertEqual(result.get("interior", 0), int(name!="off"))
            np.testing.assert_allclose(y[19200:28800, 0], x[19200:28800]*gain, atol=1e-6)
            np.testing.assert_array_equal(y[:18000, 0], x[:18000])
        with self.assertRaises(ValueError):
            finish(y, cleanup="maybe")

    def test_shared_source(self):
        wav = BytesIO()
        sf.write(wav, .1*np.sin(np.arange(96000)*.05), 48000, format="WAV")
        comp = Comparison()
        with Server("http://localhost:18185", 0, acting=True) as s, patch.object(
                comp, "_fetch", return_value=wav.getvalue()) as fetch:
            raw = comp.prepare(s, "嬉しい！", "", "Cheerful", "off", raw=True)
            self.assertIsNone(raw[1])
            a = comp.prepare(s, "嬉しい！", "", "Cheerful", "normal")
            b = comp.prepare(s, "嬉しい！", "", "Natural", "strong")
            self.assertIsNone(b[3])
            self.assertNotEqual(a[0], b[0])
            self.assertEqual(fetch.call_count, 1)
            comp.prepare(s, "新しい台詞", "右耳に来て", "Natural", "normal")
            self.assertEqual(fetch.call_count, 2)
            comp.clear()
            self.assertIsNone(comp.audio)
            self.assertFalse(s.sessions or s.previews)

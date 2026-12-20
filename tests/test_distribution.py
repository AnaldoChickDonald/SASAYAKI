"""Checks for the published demo files, documentation and command line."""
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

import numpy as np
import soundfile as sf

from sasayaki import RATE, Scene, render


ROOT = Path(__file__).resolve().parents[1]
DEMO = ROOT / "demo"


class DistributionTests(unittest.TestCase):
    def test_demo_audio(self):
        source, rate = sf.read(DEMO / "source.wav", dtype="float32")
        self.assertEqual((source.shape, rate), ((8 * RATE,), RATE))
        for path in ("front", "back"):
            with self.subTest(path=path):
                file = DEMO / (path + ".wav")
                meta = sf.info(file)
                self.assertEqual((meta.samplerate, meta.channels, meta.subtype),
                                 (RATE, 2, "PCM_24"))
                audio, _ = sf.read(file, dtype="float32")
                self.assertEqual(audio.shape, (len(source), 2))
                self.assertTrue(np.isfinite(audio).all())
                self.assertLess(np.max(np.abs(audio)), 1.0)
                start = np.mean(np.abs(audio[:RATE]), axis=0)
                end = np.mean(np.abs(audio[-RATE:]), axis=0)
                self.assertGreater(start[1], start[0] * 4)
                self.assertGreater(end[0], end[1] * 4)
                expected = render(source, position="right-ear", to="left-ear",
                                  via=path, seconds=6.5)
                np.testing.assert_allclose(audio, expected, atol=5e-6)

    def test_document_links(self):
        for filename in ("README.md", "README.en.md", "AGENTS.md", "PERFORMANCE.md", "WINDOWS.md", "demo/voices/README.md", "NOTICES.md"):
            md = (ROOT / filename).read_text(encoding="utf-8")
            for link in re.findall(r"\]\(([^)]+)\)", md):
                if not link.startswith(("https://", "#")):
                    self.assertTrue((ROOT / link).exists(), link)
        player = (DEMO / "index.html").read_text(encoding="utf-8")
        self.assertEqual(set(re.findall(r'data-file="([^"]+)"', player)),
                         {"source.wav", "front.wav", "back.wav"})

    def test_mirrored_dialogue(self):
        x, sr = sf.read(DEMO / "source.wav", frames=24000, dtype="float32")
        for side, other in (("left", "right"), ("right", "left")):
            scene = Scene(side + "-ear")
            for text, target in (
                ("続きを聞かせて", side + "-ear"),
                ("少し離れて", side + "-side"),
                ("もう少し近づいて", side + "-close"),
                ("背後を回って反対の耳元で話して", other + "-ear"),
                ("続きを聞かせて", other + "-ear"),
            ):
                previous = scene.position
                result = scene.render(x, sr, request=text)
                self.assertEqual(scene.position, target)
                ref = render(x, sr, position=previous, to=target, via="back")
                np.testing.assert_allclose(result, ref, atol=1e-6)
            scene.render(x, sr, request="正面に戻って", commit=False)
            self.assertEqual(scene.position, other + "-ear")

    def test_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "left.wav"
            cmd = [sys.executable, "-X", "utf8", "-m", "sasayaki",
                   str(DEMO / "source.wav"), str(output), "--position", "left-ear"]
            subprocess.run(cmd, cwd=ROOT, capture_output=True, check=True)
            x, rate = sf.read(output)
            self.assertEqual((x.shape, rate), ((8 * RATE, 2), RATE))
            self.assertGreater(abs(x[:, 0]).mean(), abs(x[:, 1]).mean() * 4)
            before = output.read_bytes()
            result = subprocess.run(cmd, cwd=ROOT, capture_output=True)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(output.read_bytes(), before)

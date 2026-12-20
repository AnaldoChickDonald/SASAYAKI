import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import numpy as np
import soundfile as sf

from sasayaki import RATE, POSITIONS, Scene, convert_wav, render


class AudioTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.folder = Path(self.tmp.name)
        self.x = np.random.default_rng(72).normal(0, .05, 24000).astype("f")

    def test_presets(self):
        for pos in POSITIONS:
            y = render(self.x, position=pos)
            self.assertEqual(y.shape, (len(self.x),2))
            self.assertEqual(y.dtype, np.float32)
            self.assertTrue(np.isfinite(y).all())
            rms = np.sqrt((y*y).mean(axis=0))
            if pos.startswith("left"):
                self.assertGreater(rms[0], rms[1])
            if pos.startswith("right"):
                self.assertGreater(rms[1], rms[0])
            if pos.endswith("-ear"):
                self.assertGreater(max(rms), 10*min(rms))

    def test_motion(self):
        front, back = [render(self.x, position="right-ear", to="left-ear", via=v)
                       for v in ("front", "back")]
        for y in (front,back):
            self.assertGreater(abs(y[:1000,1]).mean(), abs(y[:1000,0]).mean()*4)
            self.assertGreater(abs(y[-1000:,0]).mean(), abs(y[-1000:,1]).mean()*4)
        self.assertGreater(abs(front-back).max(), .003)

    def test_block_boundary(self):
        x = np.tile(self.x, 5)
        for target in ("right-ear","right-side"):
            opts = dict(position="left-ear", to=target, via="back", seconds=2.35)
            y = render(x, **opts)
            with patch("sasayaki.core.BLOCK", len(x)):
                reference = render(x, **opts)
            np.testing.assert_allclose(y, reference, atol=1e-6)

    def test_short_and_silent(self):
        for size in (1,100,1023,48000):
            self.assertFalse(render(np.zeros(size,"f"), to="left-side").any())
        self.assertLess(abs(render(np.ones(4096,"f"),position="near")).max(), 1)

    def test_scene(self):
        a,b = Scene(),Scene()
        a.render(self.x,request="左耳に来て")
        a.render(self.x,request="耳元で話してもらえる？")
        self.assertEqual(a.position,"left-ear")
        self.assertEqual(b.position,"front")
        a.render(self.x,request="ありがとう。")
        self.assertEqual(a.position,"left-ear")
        dest = a.resolve("反対の耳元で話せる？")
        a.render(self.x,to=dest,commit=False)
        self.assertEqual(a.position,"left-ear")
        a.commit(dest)
        self.assertEqual(a.position,"right-ear")
        self.assertEqual(a.resolve("少し離れて"),"right-side")
        self.assertEqual(a.resolve("正面に戻って"),"front")
        self.assertEqual(a.resolve("左耳に来ないで"),"right-ear")

    def test_files(self):
        for rate, subtype, ch in [(16000,"PCM_16",1),(44100,"PCM_24",2),(48000,"FLOAT",1),(96000,"PCM_32",2)]:
            src = self.folder/"入力.wav"
            dst = self.folder/f"{rate}.wav"
            sf.write(src,np.tile(self.x,(ch,5)).T,rate,subtype=subtype)
            actual = convert_wav(src,dst,position="right-ear",to="left-ear")
            info = sf.info(dst)
            self.assertEqual((info.channels,info.samplerate,info.subtype),(2,RATE,"PCM_24"))
            self.assertEqual(actual,round(len(self.x)*5*RATE/rate))
            data, _ = sf.read(src,dtype="float32")
            ref = render(data,rate,position="right-ear",to="left-ear")
            np.testing.assert_allclose(sf.read(dst)[0],ref,atol=3e-6)

    def test_non_destructive(self):
        src,dst = self.folder/"in.wav", self.folder/"out.wav"
        sf.write(src,self.x,RATE)
        before = src.read_bytes()
        with self.assertRaises(FileExistsError):
            convert_wav(src,src)
        for opts in [dict(seconds=-1),dict(position="bogus"),dict(via="bogus")]:
            with self.assertRaises(ValueError):
                convert_wav(src,dst,**opts)
            self.assertFalse(dst.exists())
        self.assertEqual(src.read_bytes(),before)

    def test_bad_data(self):
        for bad in (np.zeros(3,"i2"),np.zeros(0),np.zeros((2,3)),np.array([np.nan])):
            with self.assertRaises(ValueError):
                render(bad)
        for i,bank in enumerate([np.ones((1,2)),np.zeros((360,2,128))]):
            path = self.folder/f"{i}.npy"
            np.save(path,bank)
            with self.assertRaises(ValueError):
                render(self.x,hrir=path)

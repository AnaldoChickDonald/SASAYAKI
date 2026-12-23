import asyncio
import unittest
import numpy as np
from examples.barge_in import InterruptibleCall


class InterruptTests(unittest.IsolatedAsyncioTestCase):
    async def test_stale_tts_and_late_playback_callback(self):
        stops, played = [], []
        call = InterruptibleCall(lambda: stops.append(True))
        block, started, release = asyncio.Event(), asyncio.Event(), asyncio.Event()

        async def synth(text):
            if text == 'old':
                await block.wait()
            return np.zeros(48000, dtype='f'), 48000

        async def play(audio, rate):
            self.assertEqual((audio.shape[1], rate), (2, 48000))
            played.append(True)
            if len(played) == 1:
                started.set()
                await release.wait()
            return True

        old = asyncio.create_task(call.say(call.speech_started(), 'old', synth, play))
        await asyncio.sleep(0)
        epoch = call.speech_started()
        block.set()
        self.assertFalse(await old)
        self.assertFalse(played)
        active = asyncio.create_task(call.say(epoch, 'はい。', synth, play, request='左耳に来て'))
        await asyncio.wait_for(started.wait(), 5)
        new = call.speech_started()
        self.assertEqual(call.scene.position, 'front')
        self.assertTrue(await call.say(new, 'うん。', synth, play, request='右耳に来て'))
        release.set()
        self.assertFalse(await active)
        self.assertEqual(call.scene.position, 'right-ear')
        self.assertEqual((len(stops), len(played)), (3, 2))

    async def test_resume_from_frames_actually_heard(self):
        call = InterruptibleCall(lambda: None)
        started, release = asyncio.Event(), asyncio.Event()
        async def synth(text):
            return np.zeros(48000, dtype='f'), 48000
        async def wait(audio, rate):
            started.set()
            await release.wait()
            return True
        async def done(audio, rate):
            return True
        task = asyncio.create_task(call.say(call.speech_started(), "はい", synth, wait, request="左耳へ"))
        await asyncio.wait_for(started.wait(), 3)
        epoch = call.speech_started(played_frames=12000)
        release.set()
        self.assertFalse(await task)
        self.assertTrue(await call.say(epoch, "うん", synth, done))
        path = call.scene.last_path["points"]
        self.assertTrue(-90 < path[0][0] < 0)
        self.assertAlmostEqual(path[-1][0], path[0][0])
        self.assertTrue(await call.say(epoch, "うん", synth, done, request="右耳へ"))
        self.assertTrue(-90 < call.scene.last_path["points"][0][0] < 0)
        self.assertEqual(call.scene.position, 'right-ear')

    async def test_cancelled_or_failed_playback_flushes_only_current_audio(self):
        stops = []
        call = InterruptibleCall(lambda: stops.append(True))
        async def synth(text):
            return np.zeros(48000, dtype='f'), 48000
        async def hanging(audio, rate):
            started.set()
            await asyncio.Event().wait()
        async def broken(audio, rate):
            raise OSError("device closed")

        for stale in (False, True):
            started = asyncio.Event()
            epoch = call.speech_started()
            task = asyncio.create_task(call.say(epoch, "はい", synth, hanging, request="左耳へ"))
            await asyncio.wait_for(started.wait(), 3)
            if stale:
                call.speech_started(played_frames=0)
            before = len(stops)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            self.assertEqual(len(stops)-before, 0 if stale else 1)
            self.assertEqual(call.scene.position, "front")

        epoch = call.speech_started()
        before = len(stops)
        with self.assertRaises(OSError):
            await call.say(epoch, "はい", synth, broken)
        self.assertEqual(len(stops), before + 1)

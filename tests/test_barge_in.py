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

"""Example for apps that already own VAD, TTS and interruptible playback."""
import asyncio
import copy
from sasayaki import Scene, RATE


class InterruptibleCall:
    """One instance per call. Invoke all methods on one asyncio event loop."""

    def __init__(self, stop_and_flush):
        self.scene = Scene()
        self._stop = stop_and_flush
        self._epoch = 0
        self._busy = None

    def speech_started(self):
        """Invalidate old responses immediately, even before transcription."""
        self._epoch += 1
        self._busy = None
        self._stop()
        return self._epoch

    async def say(self, epoch, text, synthesize, play, *, request=""):
        """Await each complete phrase. play must resolve True only after playback."""
        if epoch != self._epoch:
            return False
        if self._busy == epoch:
            raise RuntimeError("Await the previous phrase first")
        self._busy = epoch
        try:
            pcm, rate = await synthesize(text)
            if epoch != self._epoch:
                return False
            # A stale worker must never overwrite the next turn's pending path.
            candidate = copy.copy(self.scene)
            stereo = await asyncio.to_thread(
                candidate.render, pcm, rate, request=request, reply=text,
                turn=str(epoch), commit=False)
            if epoch != self._epoch:
                return False
            # Start playback immediately, before the first await in play().
            finished = await play(stereo, RATE)
            if not finished or epoch != self._epoch:
                return False
            candidate.commit()
            self.scene = candidate
            return True
        finally:
            if self._busy == epoch:
                self._busy = None

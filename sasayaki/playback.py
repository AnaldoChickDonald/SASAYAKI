"""Playback coordination for apps that already own VAD, TTS and interruptible playback."""
import asyncio
import copy
from .core import Scene, RATE


class InterruptibleCall:
    """One instance per call. Invoke all methods on one asyncio event loop."""

    def __init__(self, stop_and_flush):
        self.scene = Scene()
        self._stop = stop_and_flush
        self._playing = None
        self._epoch = 0
        self._busy = None

    def speech_started(self, *, played_frames=None):
        """Invalidate old responses immediately, even before transcription.

        Pass 48 kHz frames actually heard from the current phrase, sampled
        just before stopping. Omit the count if the device cannot report it.
        """
        self._epoch += 1
        self._busy = None
        current, self._playing = self._playing, None
        self._stop()
        if current is not None and played_frames is not None:
            self.scene.resume_from(current.last_path, played_frames)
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
                turn=str(epoch))
            if epoch != self._epoch:
                return False
            # Start playback immediately, before the first await in play().
            self._playing = candidate
            try:
                finished = await play(stereo, RATE)
            except (asyncio.CancelledError, Exception):
                # A previous turn can finish unwinding after the next one starts.
                if self._playing is candidate:
                    self._playing = None
                    try:
                        self._stop()
                    except Exception as error:
                        asyncio.get_running_loop().call_exception_handler({
                            "message": "Failed to flush interrupted audio", "exception": error})
                raise
            if not finished or epoch != self._epoch:
                return False
            self.scene = candidate
            return True
        finally:
            if self._busy == epoch:
                self._playing = None
                self._busy = None

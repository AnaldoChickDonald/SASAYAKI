"""Wire these callbacks into an existing VAD, output device and TTS engine."""
from sasayaki import InterruptibleCall


def connect(player, synthesize):
    """player.play waits for actual completion. Both callbacks run on the asyncio loop."""
    call = InterruptibleCall(player.stop_and_flush)

    def on_speech_start():
        # Count 48 kHz frames heard since this phrase began, not queued frames.
        return call.speech_started(played_frames=player.played_frames())

    async def on_reply(epoch, phrases):
        for text in phrases:
            if not await call.say(epoch, text, synthesize, player.play):
                break

    return on_speech_start, on_reply

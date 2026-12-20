"""Synchronous TTS adapter. One instance per conversation."""
from functools import wraps
from io import BytesIO

import numpy as np
import soundfile as sf

from .core import RATE, Scene


def binaural_tts(synthesize, *, scene=None):
    """Wrap a synth(text, ...) returning WAV bytes or (PCM, Hz).

    The wrapper consumes request locally and returns the same kind of result.
    State advances after encoding. Use Scene directly to wait for playback.
    """
    if scene is None:
        scene = Scene()

    @wraps(synthesize)
    def speak(text, *args, request="", **kwargs):
        result = synthesize(text, *args, **kwargs)
        wav = isinstance(result, (bytes, bytearray))
        if wav:
            with sf.SoundFile(BytesIO(result)) as src:
                if src.format not in ("WAV", "WAVEX", "RF64"):
                    raise ValueError("Expected WAV bytes")
                audio, rate = src.read(dtype="float32"), src.samplerate
        else:
            audio, rate = result
            audio = np.asarray(audio)
            if audio.dtype == np.int16:
                audio = audio.astype("float32") / 32768
        target = scene.resolve(request)
        y = scene.render(audio, rate, request=request, reply=text, commit=False)
        if wav:
            out = BytesIO()
            sf.write(out, y, RATE, format="WAV", subtype="PCM_24")
            output = out.getvalue()
        else:
            output = y, RATE
        scene.commit(target)
        return output

    return speak

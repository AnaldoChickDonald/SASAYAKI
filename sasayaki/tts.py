"""Synchronous TTS adapter. One instance per conversation."""
from functools import wraps
from io import BytesIO
from inspect import signature

import numpy as np
import soundfile as sf

from .core import RATE, Scene
from .dialogue import validate
from .gesture import validate_gesture
from .quality import finish
from .interference import cleanup_name


def binaural_tts(synthesize, *, scene=None, acting=False, cleanup="normal"):
    """Wrap a synth(text, ...) returning WAV bytes or (PCM, Hz).

    The wrapper consumes request locally and returns the same kind of result.
    Enable acting only with a synth that accepts instructions as a keyword.
    State advances after encoding. Use Scene directly to wait for playback.
    """
    cleanup_name(cleanup)
    if scene is None:
        scene = Scene()

    @wraps(synthesize)
    def speak(text, *args, request="", sasayaki_gesture="auto",
              sasayaki_listener="", sasayaki_turn="", **kwargs):
        validate(sasayaki_listener, sasayaki_turn)
        validate_gesture(sasayaki_gesture)
        applied = ""
        if acting and not kwargs.get("instructions"):
            instruction = scene.delivery(text, request=request, gesture=sasayaki_gesture,
                                         listener=sasayaki_listener, turn=sasayaki_turn)
            if instruction:
                bound = signature(synthesize).bind_partial(text, *args) if args else None
                if bound is None or "instructions" not in bound.arguments:
                    applied = kwargs["instructions"] = instruction
        result = synthesize(text, *args, **kwargs)
        return render_result(result, scene, text, request, sasayaki_gesture, applied, cleanup,
                             listener=sasayaki_listener, turn=sasayaki_turn)

    return speak


def render_result(result, scene, text, request, sasayaki_gesture, applied, cleanup="normal", *, listener="", turn=""):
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
    y = scene.render(audio, rate, request=request, reply=text, commit=False,
                     gesture=sasayaki_gesture, delivery=applied, comfort=True, listener=listener, turn=turn)
    quality = finish(y, applied, cleanup)
    if wav:
        out = BytesIO()
        sf.write(out, y, RATE, format="WAV", subtype="PCM_24")
        output = out.getvalue()
    else:
        output = y, RATE
    scene.commit()
    scene.last_quality = quality
    return output

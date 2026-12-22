"""Bounded-memory WAV conversion. One mono temp track for timing and overlap."""
from pathlib import Path
import os
import tempfile
import numpy as np
import soundfile as sf
import soxr

from .ear import EarSettings
from .core import BLOCK, RATE, _bank, _blocks, _last_voice, _mono


def _prepare(src, tmp):
    if src.format not in ("WAV", "WAVEX", "RF64") or not len(src):
        raise ValueError("Expected a nonempty WAV file")
    if src.channels not in (1, 2) or not 8000 <= src.samplerate <= 192000:
        raise ValueError("Use mono or stereo WAV, 8–192 kHz")
    converter = (soxr.ResampleStream(src.samplerate, RATE, 1, dtype="float32")
                 if src.samplerate != RATE else None)
    size = end = 0
    for block in src.blocks(blocksize=BLOCK, dtype="float32"):
        mono = _mono(block)
        if converter is not None:
            mono = converter.resample_chunk(mono, last=src.tell() == len(src))
        active = _last_voice(mono)
        if active:
            end = size+active
        size += len(mono)
        if size*6 > 4294967000:
            raise ValueError("Output exceeds the 4 GiB WAV limit")
        tmp.write(mono.tobytes())
    if not size:
        raise ValueError("No audio after resampling")
    return size, end


def convert_wav(source, output, *, position="front", to=None, via="front",
                seconds=None, hrir=None, ear_settings=EarSettings()):
    """Write a new 48 kHz stereo PCM24 WAV and return its frame count."""
    output = Path(output)
    if output.suffix.lower() != ".wav":
        raise ValueError("Output must have a .wav extension")
    if output.exists() or output.is_symlink():
        raise FileExistsError(f"Output already exists: {output}")
    bank = _bank(hrir)
    with tempfile.TemporaryFile() as tmp:
        with sf.SoundFile(str(source)) as src:
            size, end = _prepare(src, tmp)

        def read(a, b):
            tmp.seek(4*a)
            return np.frombuffer(tmp.read(4*(b-a)), dtype="f")

        with tempfile.TemporaryDirectory(dir=output.parent) as directory:
            stage = Path(directory) / "render.wav"
            with sf.SoundFile(str(stage), "w", RATE, 2, subtype="PCM_24") as dst:
                for frames in _blocks(read, size, end, position,
                                      position if to is None else to, via, seconds, bank, ear_settings=ear_settings):
                    dst.write(frames)
            # Both files are on the same volume. Never replace an existing name.
            if os.name == "nt":
                stage.rename(output)
            else:
                os.link(stage, output)
    return size

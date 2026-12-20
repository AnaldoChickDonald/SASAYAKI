"""Same Japanese requests, two starting sides. Use only the synthetic demo."""
from pathlib import Path

import numpy as np
import soundfile as sf

from sasayaki import RATE, Scene

ROOT = Path(__file__).resolve().parents[1]
REQUESTS = (
    "続きを聞かせて",
    "少し離れて",
    "もう少し近づいて",
    "背後を回って反対の耳元で話して",
    "続きを聞かせて",
)


def main():
    source, sr = sf.read(ROOT / "demo" / "source.wav", dtype="float32")
    assert sr == RATE
    # Reuse the same timbre for all five turns. Short fades avoid clicks.
    cue = source[:2 * sr].copy()
    cue[-2400:] *= np.linspace(1, 0, 2400)
    silence = np.zeros((sr // 4, 2), dtype="float32")
    out = Path("turns-comparison")
    out.mkdir(exist_ok=False)
    for side in ("left", "right"):
        scene = Scene(side + "-ear")
        clips = []
        for index, request in enumerate(REQUESTS):
            old = scene.position
            clips.append(scene.render(cue, sr, request=request))
            print(f"{index * 2.25:4.2f}s  {request}  {old} -> {scene.position}")
            if index < len(REQUESTS) - 1:
                clips.append(silence)
        sf.write(out / f"from-{side}.wav", np.concatenate(clips), RATE, subtype="PCM_24")


if __name__ == "__main__":
    main()

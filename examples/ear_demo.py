"""Rebuild the four headphone comparisons from the approved acted take."""
from io import BytesIO
from pathlib import Path
import sys

import soundfile as sf

from examples.render_voice_demo import TAKES, verified
from sasayaki import EarSettings, Scene


def build(folder):
    name, _, digest, *_ = TAKES["secret"]
    x, rate = sf.read(BytesIO(verified(Path(folder)/(name+".wav"), digest)), dtype="float32")
    dest = Path(__file__).resolve().parents[1] / "demo" / "ear"
    dest.mkdir(exist_ok=True)
    for key in ("natural", "standard", "intimate", "unboosted"):
        opts = EarSettings("standard", False) if key == "unboosted" else EarSettings(key)
        y = Scene(ear_settings=opts).render(x, rate, to="left-ear", seconds=3.52, comfort=True)
        sf.write(dest/(key+".wav"), y, 48000, subtype="PCM_24")


if __name__ == "__main__":
    build(sys.argv[1])

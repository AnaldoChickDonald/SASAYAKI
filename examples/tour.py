from pathlib import Path
import numpy as np
import soundfile as sf

root = Path(__file__).resolve().parents[1]/"demo"
pieces = []
for name in ("secret", "care", "sleep"):
    x, rate = sf.read(root/"scenes"/(name+"-script.wav"))
    assert rate == 48000 and x.shape[1] == 2
    if name == "sleep":
        x = x[:round(8.82*rate)]
    # Match the listening page with a single linked gain per scene.
    pieces.append(x * {"secret": 0.578096, "care": .61235, "sleep": 0.498884}[name])
    if name != "sleep":
        pieces.append(np.zeros((21600, 2)))
audio = np.concatenate(pieces)
assert 29 < len(audio)/rate < 31 and np.max(np.abs(audio)) < 1
sf.write(root/"tour.wav", audio, rate, subtype="PCM_24")
print(len(audio)/rate, "seconds", np.max(np.abs(audio[-480:])))

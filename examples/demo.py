"""Generate original chimes and air noise. No recorded audio or network."""
from pathlib import Path
import numpy as np
import soundfile as sf
from sasayaki import RATE, convert_wav


def main():
    folder = Path("demo-generated")
    folder.mkdir(exist_ok=True)
    t = np.arange(8*RATE)/RATE
    rng = np.random.default_rng(91)
    air = np.convolve(rng.standard_normal(len(t)),np.hanning(12)/5.5,"same")
    x = .048*air*(.75+.25*np.cos(2*np.pi*.62*t))
    for i,note in enumerate((76,83,85,83,80,78,76,71,73,78,80,83,85,83,76,71)):
        age = np.maximum(t-.5*i,0)
        phase = 2*np.pi*440*2**((note-69)/12)*age
        x += .12*(1-np.exp(-age*130))*np.exp(-age*3.1)*(
            np.sin(phase)+.3*np.sin(2.01*phase)+.09*np.sin(4.07*phase))
    x *= np.clip(np.minimum(t,8-t)/.3,0,1)
    source = folder/"source.wav"
    with source.open("xb") as f:
        sf.write(f,x,RATE,format="WAV",subtype="PCM_24")
    for route in ("front","back"):
        convert_wav(source,folder/(route+".wav"),position="right-ear",to="left-ear",
                    via=route,seconds=6.5)


if __name__ == "__main__":
    main()

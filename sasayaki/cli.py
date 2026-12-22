"""Console front-end, usable without any TTS engine."""
import argparse
from . import ear
from . import POSITIONS, RATE, convert_wav


def main():
    p = argparse.ArgumentParser(prog="sasayaki", description="WAV → バイノーラル音声 (48 kHz / 24 bit)")
    p.add_argument("source", help="入力 WAV")
    p.add_argument("output", help="新しく作成する WAV（上書き不可）")
    p.add_argument("--position", choices=POSITIONS, default="front", help="開始位置")
    p.add_argument("--to", choices=POSITIONS, help="移動先（省略すると固定）")
    p.add_argument("--via", choices=("front", "back"), default="front", help="左右を横切る経路")
    p.add_argument("--seconds", type=float, help="移動秒数（省略すると音声長に合わせる）")
    p.add_argument("--hrir", help="既定は KU100。外部 .npy または synthetic を指定可能")
    ear.add_options(p)
    args = p.parse_args()
    args.ear_settings = ear.EarSettings(args.intensity, args.whisper_boost)
    del args.intensity, args.whisper_boost
    if not args.to and args.seconds is not None:
        p.error("--seconds には --to が必要です")
    try:
        n = convert_wav(**vars(args))
    except (OSError, ValueError, RuntimeError, EOFError) as exc:
        p.error(str(exc))
    print(f"{args.output}  {n/RATE:.3f} s / 48 kHz / stereo PCM24")

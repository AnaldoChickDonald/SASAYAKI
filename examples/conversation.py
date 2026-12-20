"""Offline conversation adapter. Pass one WAV per generated reply."""
from pathlib import Path
import argparse
import soundfile as sf
from sasayaki import RATE, Scene


def main():
    parser = argparse.ArgumentParser(description="会話ごとに位置を引き継いでWAVを変換")
    parser.add_argument("folder", type=Path, help="新規の出力フォルダ")
    parser.add_argument("--turn", nargs=2, action="append", required=True,
                        metavar=("USER_REQUEST", "REPLY_WAV"))
    args = parser.parse_args()
    args.folder.mkdir(exist_ok=False)
    scene = Scene()
    for index, (request, path) in enumerate(args.turn, 1):
        x, rate = sf.read(path, dtype="float32")
        target = scene.resolve(request)
        y = scene.render(x, rate, request=request, to=target, commit=False)
        dest = args.folder / f"{index:03d}-{target}.wav"
        sf.write(dest, y, RATE, subtype="PCM_24")
        scene.commit(target)
        print(dest)


if __name__ == "__main__":
    main()

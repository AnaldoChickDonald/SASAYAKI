"""Example for an existing local /v1/audio/speech endpoint serving WAV."""
from argparse import ArgumentParser
import json
from pathlib import Path
from urllib.request import Request, urlopen

from sasayaki import Scene, binaural_tts
from sasayaki.mode import add_mode_options


def main():
    parser = ArgumentParser()
    parser.add_argument("--url", required=True, help="Full local speech endpoint")
    parser.add_argument("--model", required=True)
    parser.add_argument("--voice", required=True)
    parser.add_argument("--folder", type=Path, required=True)
    parser.add_argument("--turn", nargs=2, action="append", required=True,
                        metavar=("REQUEST", "REPLY"))
    add_mode_options(parser)
    args = parser.parse_args()

    def synthesize(text, *, instructions=None):
        body = {"model": args.model, "voice": args.voice, "input": text,
                "response_format": "wav"}
        if instructions:
            body["instructions"] = instructions
        req = Request(args.url, data=json.dumps(body).encode(),
                      headers={"Content-Type": "application/json"})
        with urlopen(req, timeout=60) as response:
            return response.read()

    speak = binaural_tts(synthesize, scene=Scene(motion=args.motion), acting=args.mode == "Emotion")
    args.folder.mkdir(exist_ok=False)
    for i, (request, reply) in enumerate(args.turn, 1):
        wav = speak(reply, request=request)
        with (args.folder / f"{i:03d}.wav").open("xb") as dest:
            dest.write(wav)


if __name__ == "__main__":
    main()

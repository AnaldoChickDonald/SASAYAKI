"""Local Standard-mode adapters. Run from the source root with python -m examples.other_engines."""
import argparse
from http.client import HTTPConnection
import json
from pathlib import Path
from urllib.parse import urlencode

from sasayaki import binaural_tts


def post(port, path, params, body=None):
    conn = HTTPConnection("127.0.0.1", port, timeout=60)
    try:
        headers = {"Content-Type": "application/json"} if body is not None else {}
        conn.request("POST", path + "?" + urlencode(params), body, headers)
        response = conn.getresponse()
        if response.status != 200:
            raise RuntimeError(f"{path} returned HTTP {response.status}")
        return response.read()
    finally:
        conn.close()


def adapter(engine, port, speaker, model=0):
    if engine not in ("voicevox", "style-bert-vits2"):
        raise ValueError("Unknown engine")
    if not 1 <= port <= 65535 or min(speaker, model) < 0:
        raise ValueError("Invalid port, speaker or model")

    @binaural_tts
    def speak(text):
        if engine == "voicevox":
            query = post(port, "/audio_query", dict(text=text, speaker=speaker))
            if not isinstance(json.loads(query), dict):
                raise ValueError("Expected an audio query object")
            return post(port, "/synthesis", dict(speaker=speaker), query)
        return post(port, "/voice", dict(text=text, model_id=model, speaker_id=speaker))
    return speak


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--engine", choices=("voicevox", "style-bert-vits2"), required=True)
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--speaker", type=int, required=True)
    parser.add_argument("--model", type=int, default=0)
    parser.add_argument("--text", required=True)
    parser.add_argument("--request", default="")
    parser.add_argument("--out", required=True, type=Path)
    args = parser.parse_args()
    if args.out.exists():
        parser.error("Select a new output file")
    speak = adapter(args.engine, args.port, args.speaker, args.model)
    wav = speak(args.text, request=args.request)
    with args.out.open("xb") as dest:
        dest.write(wav)


if __name__ == "__main__":
    main()

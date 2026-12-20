"""Shared mode names and local control of a running SASAYAKI proxy."""
import argparse
from http.client import HTTPConnection, HTTPException
import json


MODES = ("Standard", "Emotion")


def mode_name(value):
    if isinstance(value, str):
        for name, kana in zip(MODES, ("スタンダード", "エモーション")):
            if value.strip().casefold() in (name.casefold(), kana):
                return name
    raise ValueError("Choose Standard or Emotion")


def add_mode_options(parser):
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--mode", type=mode_name, choices=MODES, default="Standard",
                       help="Standard keeps caller instructions (default). "
                            "Emotion fills in missing Irodori delivery cues.")
    group.add_argument("--acting", action="store_const", dest="mode", const="Emotion",
                       help="Alias for --mode Emotion")


def _request(port, mode=None):
    conn = HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        if mode is None:
            conn.request("GET", "/health")
        else:
            conn.request("POST", "/mode", json.dumps({"mode": mode}),
                         {"Content-Type": "application/json", "X-Sasayaki-Control": "mode"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"Proxy returned HTTP {response.status}")
        status = json.loads(response.read(4096))
        if (not isinstance(status, dict) or status.get("service") != "sasayaki"
                or status.get("status") != "ok" or status.get("mode") not in MODES):
            raise ValueError("Expected a SASAYAKI v0.5+ proxy")
        return status["mode"]
    finally:
        conn.close()


def current_mode(port, desired=None):
    if not 1 <= port <= 65535:
        raise ValueError("Invalid port")
    if desired is not None:
        desired = mode_name(desired)
    current = _request(port)
    if desired is not None and desired != current:
        current = _request(port, desired)
        if current != desired:
            raise ValueError("Mode change not confirmed")
    return current


def main():
    parser = argparse.ArgumentParser(description="Show or switch the live proxy mode until restart.")
    parser.add_argument("mode", nargs="?", type=mode_name, choices=MODES)
    parser.add_argument("--port", type=int, default=18086, help="SASAYAKI proxy port")
    args = parser.parse_args()
    try:
        print("SASAYAKI", current_mode(args.port, args.mode))
    except (OSError, ValueError, HTTPException) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

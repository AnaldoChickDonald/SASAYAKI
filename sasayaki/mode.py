"""Shared mode names and local control of a running SASAYAKI proxy."""
import argparse
from http.client import HTTPConnection, HTTPException
import json

from .interference import STRENGTHS, cleanup_name
from .character import CHARACTERS, character_name
from .gesture import MOTIONS, motion_name


MODES = ("Standard", "Emotion")


def mode_name(value):
    if isinstance(value, str):
        for name, kana in zip(MODES, ("スタンダード", "エモーション")):
            if value.strip().casefold() in (name.casefold(), kana):
                return name
    raise ValueError("Choose Standard or Emotion")


def add_mode_options(parser):
    motion = parser.add_mutually_exclusive_group()
    motion.add_argument("--motion", choices=MOTIONS, type=motion_name, default="normal",
                        help="Spontaneous movement level (default normal)")
    motion.add_argument("--no-gestures", action="store_const", dest="motion", const="off",
                        help="Alias for --motion off")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--mode", type=mode_name, choices=MODES, default="Standard",
                       help="Standard keeps caller instructions (default). "
                            "Emotion fills in missing Irodori delivery cues.")
    group.add_argument("--acting", action="store_const", dest="mode", const="Emotion",
                       help="Alias for --mode Emotion")


def _request(port, changes=None):
    conn = HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        if changes is None:
            conn.request("GET", "/health")
        else:
            conn.request("POST", "/mode", json.dumps(changes),
                         {"Content-Type": "application/json", "X-Sasayaki-Control": "mode"})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"Proxy returned HTTP {response.status}")
        status = json.loads(response.read(4096))
        if (not isinstance(status, dict) or status.get("service") != "sasayaki"
                or status.get("status") != "ok" or status.get("mode") not in MODES):
            raise ValueError("Expected a SASAYAKI v0.5+ proxy")
        return status
    finally:
        conn.close()


def settings(port, mode=None, motion=None, character=None, cleanup=None):
    if not 1 <= port <= 65535:
        raise ValueError("Invalid port")
    changes = {}
    if mode is not None:
        changes["mode"] = mode_name(mode)
    if motion is not None:
        changes["motion"] = motion_name(motion)
    if character is not None:
        changes["character"] = character_name(character)
    current = _request(port)
    if cleanup is not None:
        if "cleanup" not in current:
            raise ValueError("Cleanup control requires SASAYAKI v0.9.3+")
        changes["cleanup"] = cleanup_name(cleanup)
    if character is not None and current.get("character") not in CHARACTERS:
        raise ValueError("Character presets require SASAYAKI v0.9+")
    if motion is not None and current.get("motion") not in MOTIONS:
        raise ValueError("Motion control requires SASAYAKI v0.6+")
    if any(current[k] != v for k, v in changes.items()):
        current = _request(port, changes)
        if any(current.get(k) != v for k, v in changes.items()):
            raise ValueError("Settings change not confirmed")
    return current


def current_mode(port, desired=None):
    return settings(port, desired)["mode"]


def main():
    parser = argparse.ArgumentParser(description="Show or switch the live proxy mode until restart.")
    parser.add_argument("mode", nargs="?", type=mode_name, choices=MODES)
    parser.add_argument("--motion", choices=MOTIONS, type=motion_name)
    parser.add_argument("--character", choices=CHARACTERS, type=character_name)
    parser.add_argument("--cleanup", choices=STRENGTHS.values())
    parser.add_argument("--port", type=int, default=18086, help="SASAYAKI proxy port")
    args = parser.parse_args()
    try:
        status = settings(args.port, args.mode, args.motion, args.character, args.cleanup)
        print("SASAYAKI", status["mode"], "motion", status.get("motion", "unavailable"),
              "character", status.get("character", "unavailable"), "cleanup", status.get("cleanup", "unavailable"))
    except (OSError, ValueError, HTTPException) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()

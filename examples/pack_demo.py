"""Bundle the player and PCM files into a shareable offline HTML file."""
from base64 import b64encode
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def bundle():
    directory = ROOT / "demo"
    html = (directory / "index.html").read_text(encoding="utf-8")
    for name in ("source.wav", "front.wav", "back.wav"):
        uri = "data:audio/wav;base64," + b64encode((directory / name).read_bytes()).decode("ascii")
        html = html.replace(f'data-file="{name}"', f'data-file="{uri}"')
    license_text = (ROOT / "LICENSE").read_text(encoding="utf-8")
    return html.replace("</html>", f"<!--\n{license_text}-->\n</html>")


if __name__ == "__main__":
    output = ROOT / "dist" / "SASAYAKI-demo.html"
    output.parent.mkdir(exist_ok=True)
    with output.open("x", encoding="utf-8", newline="\n") as stream:
        stream.write(bundle())
    print(output)

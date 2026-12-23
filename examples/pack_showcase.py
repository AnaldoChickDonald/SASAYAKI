"""Package a local showcase with the two offline players and their credits."""
from pathlib import Path
import re
import zipfile

root = Path(__file__).resolve().parents[1]
version = re.search(r'^version = "([^"]+)"', (root/"pyproject.toml").read_text(), re.M)[1]
dest = root/"dist"/f"SASAYAKI-{version}-Showcase.zip"
dest.parent.mkdir(exist_ok=True)
names = ["demo/showcase.mp4", "demo/showcase.jpg", "cover.png", "demo/tour.wav", "guide.svg", "AGENTS.md", "demo/index.html", "demo/source.wav", "demo/front.wav", "demo/back.wav",
         "index.html", "README.md", "README.en.md", "GUIDE.md", "GUIDE.en.md", "WINDOWS.md", "WINDOWS.en.md",
         "ENGINES.md", "PERFORMANCE.md", "LICENSE", "NOTICES.md", "RELEASE_NOTES.md",
         "demo/voices/index.html", "demo/voices/tracks.js", "demo/voices/README.md",
         "demo/story/lines.json", "demo/story/time.json"]
names += [f"demo/conversation-{side}.{ext}" for side in ("a", "b") for ext in ("mp4", "jpg")]
names += ["demo/scenes/scene-data.js", "demo/scenes/lines.json"]
names += [f"demo/scenes/{key}-{mode}.wav" for key in ("secret","care","sleep","rest","bye")
          for mode in ("dry","chat","script")]
names += ["demo/scenes/"+filename for filename in (
    "secret-chat-natural.wav",
    "secret-chat-intimate.wav",
    "secret-script-natural.wav",
    "secret-script-intimate.wav",
    "care-chat-natural.wav",
    "care-chat-standard.wav",
    "care-script-natural.wav",
    "care-script-standard.wav",
    "sleep-probe-natural.wav",
    "sleep-probe-standard.wav",
    "sleep-probe-intimate.wav",
    "rest-probe-natural.wav",
    "rest-probe-standard.wav",
    "rest-probe-intimate.wav",
    "bye-probe-natural.wav",
    "bye-probe-standard.wav",
    "bye-probe-intimate.wav",
)]
names += [f"demo/ear/{key}.wav" for key in ("natural", "standard", "intimate", "unboosted")]
names += [f"demo/story/{key}.wav" for key in ("mono", "auto", "direct", "script")]
names += [f"demo/voices/{key}-{mode}.wav" for key in ("secret", "shy", "sleep", "joy")
          for mode in ("irodori", "standard", "emotion")]
with zipfile.ZipFile(dest, "w", zipfile.ZIP_DEFLATED) as archive:
    for name in names:
        if name.endswith(".md"):
            # Source examples are optional and not part of the listening ZIP.
            text = (root/name).read_text(encoding="utf8")
            text = re.sub(r"\[([^\]]+)\]\((examples/[\w-]+\.py)\)", r"\1 (Source ZIP · `\2`)", text)
            text = text.replace("](skills/sasayaki-muse-talk/SKILL.md)",
                                "](https://github.com/AnaldoChickDonald/SASAYAKI/blob/main/skills/sasayaki-muse-talk/SKILL.md)")
            archive.writestr(name, text)
        else:
            archive.write(root/name, name)
print(dest, len(names))

"""Build a fresh portable Windows directory. Run from the repository root."""
from importlib.metadata import distribution
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile


def build():
    root = Path(__file__).resolve().parents[1]
    version = re.search(r'^version = "([^"]+)"', (root / "pyproject.toml").read_text(), re.M)[1]
    name = f"SASAYAKI-{version}-Windows-x64"
    dist = root / "dist"
    dist.mkdir(exist_ok=True)
    if (dist / (name + ".zip")).exists():
        raise FileExistsError("Move the previous ZIP before rebuilding")
    stage = Path(tempfile.mkdtemp(dir=dist, prefix="win-"))
    launcher = stage / "launch.py"
    launcher.write_text("from sasayaki.launcher import main\nmain()\n", encoding="utf-8")
    subprocess.run([sys.executable, "-m", "PyInstaller", "--onedir", "--windowed", "--noupx",
                    "--name", "SASAYAKI", "--log-level", "WARN", "--paths", str(root),
                    "--specpath", str(stage), "--distpath", str(stage), "--workpath", str(stage / "work"),
                    "--collect-data", "sasayaki", "--collect-all", "_soundfile_data",
                    "--hidden-import", "_cffi_backend", str(launcher)], cwd=root, check=True)
    app = stage / "SASAYAKI"
    for lang in ("ja", "en"):
        subprocess.run([str(app / "SASAYAKI.exe"), "--self-test", "--lang=" + lang],
                       check=True, timeout=45)
    for f in ("LICENSE", "NOTICES.md", "PERFORMANCE.md", "WINDOWS.md", "WINDOWS.en.md"):
        shutil.copyfile(root / f, app / ("はじめに.txt" if f == "WINDOWS.md" else f))
    licenses = app / "licenses"
    licenses.mkdir()
    shutil.copyfile(root / "guide.svg", app / "guide.svg")
    shutil.copytree(root / "tools" / "runtime-notices", licenses / "runtime")
    shutil.copyfile(Path(sys.base_prefix) / "LICENSE.txt", licenses / "Python.txt")
    for pkg in ("numpy", "soxr", "cffi", "pycparser", "soundfile", "typing_extensions", "pyinstaller"):
        d = distribution(pkg)
        for file in d.files:
            if ".." in file.parts or not file.name.lower().startswith(("copying", "license", "notice")):
                continue
            target = licenses / file
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(d.locate_file(file), target)
    # Corresponding library sources are staged separately from the application.
    sources = licenses / "sources"
    sources.mkdir()
    for filename in ("libsndfile-1.2.2.tar.xz", "soxr-1.2.0.tar.gz", "soundfile-0.14.0.tar.gz"):
        shutil.copyfile(dist / "sources" / filename, sources / filename)
    # Distribution includes the renderer, never a user's voices or local state.
    for path in app.rglob("*"):
        if (path.suffix.lower() in {".wav", ".ogg", ".flac", ".mp3", ".gguf", ".sasayaki"}
                or path.name.lower() in {"desktop.json", "trial.json", "clips.json"}):
            raise ValueError(f"Unexpected local asset in distribution: {path.name}")
    result = shutil.make_archive(str(dist / name), "zip", stage, "SASAYAKI")
    print(result)
    print(app / "SASAYAKI.exe")


if __name__ == "__main__":
    build()

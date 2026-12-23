# SASAYAKI

[日本語](README.md)

Turn Japanese speech from Irodori or another TTS engine into binaural audio. Dialogue and script cues guide distance and direction. Rendering runs locally on the CPU without an LLM.

**[Compare the original and binaural audio in 35 seconds](https://analdochickdonald.github.io/SASAYAKI/)**　 [A secret](https://analdochickdonald.github.io/SASAYAKI/#conversation-a)　 [Switching ears](https://analdochickdonald.github.io/SASAYAKI/#conversation-b)

## Get started

- **Muse calls (experimental)** — [Set up muse-talk with SASAYAKI](skills/sasayaki-muse-talk/SKILL.md) for Japanese Irodori voices. iPhone listening tests are pending.
- **Ask an AI** — [Copy setup instructions](https://analdochickdonald.github.io/SASAYAKI/#setup) for an assistant with access to your PC.
- **Python and HTTP API** — Run the command below in a Python 3.10+ virtual environment, then [connect your app](GUIDE.en.md).
- **Windows** — [Download the ZIP](https://github.com/AnaldoChickDonald/SASAYAKI/releases/download/v0.13.4-beta/SASAYAKI-0.13.4b1-Windows-x64.zip), extract it and launch SASAYAKI.exe. [Windows guide](WINDOWS.en.md)

```sh
python -m pip install "https://github.com/AnaldoChickDonald/SASAYAKI/releases/download/v0.13.4-beta/sasayaki_audio-0.13.4b1-py3-none-any.whl#sha256=dc4bdc4d3a904723101656f73293031dd10095b3f0bd33c4754334b0f4dc8716"
```

Bring your own TTS engine or convert existing WAV files.

[Example settings](https://analdochickdonald.github.io/SASAYAKI/#settings) · [User guide](GUIDE.en.md) · [Engines](ENGINES.md) · [Release](https://github.com/AnaldoChickDonald/SASAYAKI/releases/tag/v0.13.4-beta) · [Feedback](https://github.com/AnaldoChickDonald/SASAYAKI/issues/new/choose)

[MIT code](LICENSE) · [CC BY-SA 3.0 KU100 data and processed demos](NOTICES.md)

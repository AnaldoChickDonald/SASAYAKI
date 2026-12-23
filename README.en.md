# SASAYAKI

[日本語](README.md)

Turn Japanese speech from Irodori or another TTS engine into binaural audio. Dialogue and script cues guide distance and direction. Rendering runs locally on the CPU without an LLM.

**[Compare the original and binaural audio in 35 seconds](https://analdochickdonald.github.io/SASAYAKI/)**　 [A secret](https://analdochickdonald.github.io/SASAYAKI/#conversation-a)　 [Switching ears](https://analdochickdonald.github.io/SASAYAKI/#conversation-b)

## Try Muse calls (experimental)

In Japanese [muse-talk](https://github.com/nyosegawa/muse-talk), ask the Irodori voice to come closer or switch ears. **Standard** keeps the acting intact. **Emotion** asks for a whisper at the ear. Calls on iPhone are untested.

[Choose a mode and copy instructions](https://analdochickdonald.github.io/SASAYAKI/#muse-talk) · [Integration guide](skills/sasayaki-muse-talk/SKILL.md)

For the default setup, copy this into Muse.

```text
Get the latest main from https://github.com/AnaldoChickDonald/SASAYAKI
and follow skills/sasayaki-muse-talk/SKILL.md to set up Japanese muse-talk
with SASAYAKI in Standard mode (--mode Standard).
Keep my voice, persona and memory in my existing space. Ask if the target is unclear.
For a new space use the bundled sample and keep it private to me.
Check left/right audio and delivery with Irodori. Send the results and mobile link.
```

## Set up on your PC

- **Ask an AI** — [Copy setup instructions](https://analdochickdonald.github.io/SASAYAKI/#setup) for an assistant with access to your PC.
- **Python and HTTP API** — Run the command below in a Python 3.10+ virtual environment, then [connect your app](GUIDE.en.md).
- **Windows** — [Download the ZIP](https://github.com/AnaldoChickDonald/SASAYAKI/releases/download/v0.13.4-beta/SASAYAKI-0.13.4b1-Windows-x64.zip), extract it and launch SASAYAKI.exe. [Windows guide](WINDOWS.en.md)

```sh
python -m pip install "https://github.com/AnaldoChickDonald/SASAYAKI/releases/download/v0.13.4-beta/sasayaki_audio-0.13.4b1-py3-none-any.whl#sha256=dc4bdc4d3a904723101656f73293031dd10095b3f0bd33c4754334b0f4dc8716"
```

Bring your own TTS engine or convert existing WAV files.

[Example settings](https://analdochickdonald.github.io/SASAYAKI/#settings) · [User guide](GUIDE.en.md) · [Engines](ENGINES.md) · [Release](https://github.com/AnaldoChickDonald/SASAYAKI/releases/tag/v0.13.4-beta) · [Feedback](https://github.com/AnaldoChickDonald/SASAYAKI/issues/new/choose)

[MIT code](LICENSE) · [CC BY-SA 3.0 KU100 data and processed demos](NOTICES.md)

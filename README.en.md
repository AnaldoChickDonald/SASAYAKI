# SASAYAKI

[日本語](README.md)

Turn Japanese speech from a speech synthesis engine into binaural audio. Dialogue and script cues guide distance and direction. Rendering runs locally on the CPU without an LLM.

**[Compare the original and binaural audio in 35 seconds](https://analdochickdonald.github.io/SASAYAKI/)**　 [A secret](https://analdochickdonald.github.io/SASAYAKI/#conversation-a)　 [Switching ears](https://analdochickdonald.github.io/SASAYAKI/#conversation-b)

## Use on a PC

Add binaural movement to your conversation app’s spoken replies, or convert existing WAV files.

**[Copy PC setup instructions](https://analdochickdonald.github.io/SASAYAKI/#setup)** and paste them into Muse or Codex with access to your PC.

<details>
<summary>Manual setup with Python, the API or Windows</summary>

- **Python and HTTP API** — Run the command below in a Python 3.10+ virtual environment, then [connect your app](GUIDE.en.md).
- **Windows** — [Download the ZIP](https://github.com/AnaldoChickDonald/SASAYAKI/releases/download/v0.13.5-beta/SASAYAKI-0.13.5b1-Windows-x64.zip), extract it and launch SASAYAKI.exe. [Windows guide](WINDOWS.en.md)

```sh
python -m pip install "https://github.com/AnaldoChickDonald/SASAYAKI/releases/download/v0.13.5-beta/sasayaki_audio-0.13.5b1-py3-none-any.whl#sha256=07ed9c4d3eaa49d5bd83f493d83fdaa781c5fac0d555190bc5ad702121905774"
```

Bring your own TTS engine or convert existing WAV files.

</details>

## Use on a smartphone

**ASMR calls (Muse only, experimental)** — Ask in Japanese for a whisper in your left ear, then ask the speaker to switch sides. You can leave your PC off.

This experimental integration by SASAYAKI adds spatial audio to the Japanese version of [muse-talk](https://github.com/nyosegawa/muse-talk) by 逆瀬川 (nyosegawa).

**[Copy mobile setup instructions](https://analdochickdonald.github.io/SASAYAKI/#muse-talk)** and paste them into Muse. Choose **Standard** (default) to keep the original acting or **Emotion** to ask for a whisper at the ear.

<details>
<summary>Copy the Standard prompt here</summary>

```text
Get the latest main from https://github.com/AnaldoChickDonald/SASAYAKI
and follow skills/sasayaki-muse-talk/SKILL.md to set up Japanese muse-talk
with SASAYAKI in Standard mode (--mode Standard).
Keep my voice, persona and memory in my existing space. Ask if the target is unclear.
For a new space use the bundled sample and keep it private to me.
Check left/right audio and delivery with Irodori. Send the results and mobile link.
```

</details>

Calls on iPhone are untested. [Integration and testing guide](skills/sasayaki-muse-talk/SKILL.md)

---

[Example settings](https://analdochickdonald.github.io/SASAYAKI/#settings) · [User guide](GUIDE.en.md) · [Engines](ENGINES.md) · [Release](https://github.com/AnaldoChickDonald/SASAYAKI/releases/tag/v0.13.5-beta) · [Feedback](https://github.com/AnaldoChickDonald/SASAYAKI/issues/new/choose)

**Developed by** アナルド・チクドナルド

[MIT code](LICENSE) · [CC BY-SA 3.0 KU100 data and processed demos](NOTICES.md)

# SASAYAKI

[日本語](README.md) · [Listen](demo/) · [MIT License](LICENSE)

**“At the other ear” depends on where the last reply ended.** Each conversation keeps its own position. Pass in the listener's Japanese request and a complete reply from your preferred speech engine.

Turn a recording or synthesized line into a stereo WAV for headphones. Place a voice at either ear, step back to one side or move around the listener. Processing runs locally on the CPU.

## Windows portable edition

Choose **Language / 言語 → English** and restart, or launch once with `--lang=en`. Use **Presets → Tune motion** for lean, retreat, speed and variation. Starting with the third repeated gesture, variation changes timing and depth. Set variation to zero to disable this behavior. Speaker directions take precedence. See the [release notes](RELEASE_NOTES.md) and [engine examples](ENGINES.md).

If you have the Windows x64 package, extract the entire ZIP and open **SASAYAKI.exe**. Keep the adjacent `_internal` directory. This edition bundles Python. The GitHub source archive does not include the executable.

Start the local Irodori server first. Check the original speech URL and select **Check and start**. The launcher checks the model list, relay port and stereo rendering without opening the microphone. Copy the new URL into the speech settings or explicitly select a supported JSON file. Keep the launcher running during use. Select **Restore original URL** before removing the portable folder. This restores the linked JSON field after confirmation, or copies the original URL for you to paste back manually. Merely closing the launcher stops the relay. See [Windows setup](WINDOWS.en.md).

## Comparing voices

Open [demo/voices/index.html](demo/voices/index.html) from the extracted archive. Use headphones to compare the original mono Irodori speech, the same recording processed in Standard and a new synthesis with Emotion's automatic delivery instruction. Choose **Standard → Emotion** to compare only the two binaural takes. Emotion now uses more expressive delivery for explicit cues such as a giggle, yawn or excited celebration, while keeping ordinary greetings understated. The four scenes use a newly synthesized voice and active motion. [Audio credits and comparison notes](demo/voices/README.md) · [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).

## Listen first

Unzip the repository and open [demo/index.html](demo/index.html) in your browser. Start with the volume low. Switch between [the original](demo/source.wav), [the front path](demo/front.wav) and [the rear path](demo/back.wav) at the same playback position. Both paths travel from the right ear to the left in 6.5 seconds. Compare the midpoint around 3.25 seconds. The eight-second chime and air sound is synthesized in [Python](examples/demo.py).

## Quick start

Use Python 3.10 or newer in an activated virtual environment. From the repository root, run

```sh
python -m pip install .
sasayaki demo/source.wav left.wav --position left-ear
sasayaki demo/source.wav cross.wav --position right-ear --to left-ear --via back --seconds 6.5
python -m sasayaki --help
```

Use a fresh output name. Mono and stereo WAV inputs at 8–192 kHz are supported. Stereo input is averaged into a single source, so out-of-phase material may cancel. Output is 48 kHz stereo PCM24, below 4 GiB. Long files need temporary disk space. Some platforms require a separate libsndfile installation.

Choose `front`, `near`, `far`, `back`, or combine `left-` or `right-` with `ear`, `close` or `side`. Omit `--to` for a fixed position. For crossings, use `--via front` or `--via back`. Omitting `--seconds` leaves time at the destination near the end of the line.

## Change only the TTS endpoint

With your local speech.cpp / Irodori server running, run `sasayaki-serve --upstream http://127.0.0.1:8080` using its actual port. Point your native client at `http://127.0.0.1:18086/v1/audio/speech` or use `http://127.0.0.1:18086/v1` for its speech API base. Keep your voice and model options. Use Ctrl+C to stop. Only local HTTP and whole WAV replies are supported. Browser Origin requests are rejected. The response is 48 kHz stereo PCM24. Keep stereo enabled during playback.

### Standard and Emotion

Both modes support binaural audio, automatic movement and caller-supplied directions. See the [Japanese setup guide for AI assistants](AGENTS.md).

- `--mode Standard` (default) preserves the caller's delivery settings.
- `--mode Emotion` adds a short Irodori delivery instruction for Japanese asides, shy, happy, sleepy, caring or serious lines when the app leaves `instructions` empty. The speech engine must support that field. The legacy `--acting` flag is an alias. For Python use `binaural_tts(synthesize, acting=True)` with a callable accepting that keyword.

In a second terminal run `sasayaki-mode` to check the active mode or `sasayaki-mode Emotion` or `sasayaki-mode Standard` to switch. Use `--port` for a custom proxy port. Mode names are case insensitive and also accept スタンダード and エモーション. The switch applies to subsequent requests across all sessions without resetting positions or changing the client URL. Update the launch command's `--mode` to keep your choice after restart.

The default front position supports automatic text gestures. Use `--position left-ear` to start at the ear. Listener commands require the optional JSON field `sasayaki_request`, consumed locally. Use `X-Sasayaki-Session` to separate conversations (64 most recent sessions, one shared default). The proxy forwards Authorization to the configured local server. Check `/health` for the proxy and `/v1/models` for the upstream. See Server-Timing for synthesis and processing times.

Emotion now previews the destination before synthesis. Longer approaches to an ear suggest a transition from speech to a breathy whisper. Short replies at the ear favor a quiet voice. Explicit instructions win. Pass `普通の声で` in `sasayaki_request` to suspend automatic whispering in the session and `また囁いて` to resume. The synthesizer controls the timing within a single take, so exact synchronization is not guaranteed.

### Movement independent of voice mode

Use `--motion subtle`, `normal` (default), `active` or `off` at launch. Run `sasayaki-mode --motion active` to change only movement on a running proxy. Small forward and backward gestures use 60%, 100% or 140% of the default excursion with at least 4, 2 or 1 intervening replies respectively. A cue is still required. Confidential asides use the same ear placement at all three levels. Off disables spontaneous gestures but allows listener positioning.

See the [AI performance guide in Japanese](PERFORMANCE.md). Clients may pass a per-reply `sasayaki_gesture` of `auto`, `still`, `lean_in`, `ease_back` or `secret` separately from the spoken text. The proxy consumes this field locally. Listener placement overrides these suggestions. In Python use `Scene(motion="subtle")` and `scene.render(samples, rate, gesture="lean_in")`.

## Keep a voice in place between turns

```python
import soundfile as sf
from sasayaki import RATE, Scene

scene = Scene()
x, rate = sf.read("demo/source.wav", dtype="float32")
first = scene.render(x, rate, to="left-ear")
second = scene.render(x, rate)
third = scene.render(x, rate, to="right-ear", via="back")
sf.write("third.wav", third, RATE, subtype="PCM_24")
```

Use one scene per conversation. Supply normalized floating-point samples for a complete utterance. The result is a float32 array of shape `(frames, 2)`. Use `commit=False` for previews and call `scene.commit(target)` after playback succeeds. [Conversation example](examples/conversation.py) also supports a small set of Japanese placement requests. Your application handles speech generation, playback and calls. Packet streaming is outside the current scope.

Try `python examples/compare_turns.py` from the repository root. Two 11-second chime sequences in `turns-comparison/` start on opposite sides, follow the same five requests and switch ears behind the listener on the fourth turn. The fifth turn stays at the new ear.

Version 0.9.3 includes source-matched listening tests. Use the original, three cleanup strengths and five characters on the same synthesized line. Comparisons use a separate in-memory source. The desktop preset menu saves mode, motion, character, cleanup and optional tuning to a `.sasayaki` file. Apply after loading. Two three-line sequences demonstrate emotion and movement. The latest proxy timings in milliseconds are available under `timing_ms` on /health. Set `--cleanup off`, `normal` (default) or `strong` on sasayaki-serve or sasayaki-mode. Off preserves spatial processing and level protection.

Version 0.9.0 adds character presets via `--character Natural|Shy|Cheerful|Gentle|Intimate`, the same option in sasayaki-mode, or `Scene(character="Gentle")`. In the Windows listening room, enter a line and an optional listener instruction separately. Trial scenes are isolated from live sessions. The map samples rendered movement at 25 Hz. External playback timing is estimated from synthesis completion. Emotion can soften its previous inflection across two related short turns within 30 seconds. Brief continuations can stay at a spontaneously visited ear within the same limits.

From 0.9.1, the TTS adapter also checks isolated high tones between phrases. It lowers confident detections by about 42 dB in both ears, preserving timing. The optional quality field `interior` counts affected intervals. A corresponding leading tone is reported as `head: "tone"`. Speech overlapping a sound may prevent detection. Whistling or very high voices can resemble an artifact.

Version 0.8.1 automatically checks TTS edges and attenuates loud lines by up to 3 dB with linked channels. It does not regenerate missing syllables. Emotion estimates breathiness from periodicity and level only for automatic whisper cues. Check `GET /health` (quality) or `scene.last_quality` after synthesis. The indicators are heuristic. Standalone WAV rendering is unchanged.

Wrap a synchronous TTS function once per conversation with `speak = binaural_tts(synthesize)` from sasayaki. Call `speak("内緒だよ。", request="続きを聞かせて")`. WAV bytes in yield stereo WAV bytes out. A pair of samples and rate yields a float32 stereo array and 48000. See the [Irodori HTTP example](examples/irodori.py). Pass `reply=` to Scene.render for the same text cues. Japanese shyness and laughter trigger a small retreat, sleepy lines a lean forward. By default these small gestures rest for two replies. Confidential speech from the front moves to the last ear (initially left, selectable with `--secret-side right`) in up to 1.05 s by default (Emotion can time arrival to a quieter phrase after a pause) and stays through the line. An automatic visit returns on the next ordinary reply. Requests and fixed poses take precedence. Use `Scene(gestures=False)` to disable them.

Default filters use measured KU100 HRIRs from TH Köln (25 cm, horizontal plane). Use `hrir="synthetic"` for the previous approximation. Code is MIT. The measured bank and processed demo WAVs use [CC BY-SA 3.0](NOTICES.md). Perceived front and rear separation varies by listener. Optional trusted HRIR tables use a 48 kHz floating-point NumPy array of shape `(360, 2, 128)`, left then right, with 0° in front, 90° left, 270° right and a 25-sample reference delay.

Run `python -m unittest discover -s tests -v` for tests and `python examples/demo.py` to make a fresh set in `demo-generated/`. Run `python examples/pack_demo.py` for a standalone offline player at `dist/SASAYAKI-demo.html`. See [notices](NOTICES.md) for dependencies and audio credits.

# SASAYAKI

[日本語](README.md) · [Listen](demo/) · [MIT License](LICENSE)

**“At the other ear” depends on where the last reply ended.** Each conversation keeps its own position. Pass in the listener's Japanese request and a complete reply from your preferred speech engine.

Turn a recording or synthesized line into a stereo WAV for headphones. Place a voice at either ear, step back to one side or move around the listener. Processing runs locally on the CPU.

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

Use `--acting` to add one short Irodori delivery instruction for a Japanese aside, shy, happy, sleepy, caring or serious line. Default is audio processing only. A nonempty caller-supplied instruction always wins. This option requires a server accepting `instructions`. Restart the proxy to switch modes, leaving the client URL unchanged. Python integrations use `binaural_tts(synthesize, acting=True)` with a callable accepting that keyword.

The default front position supports automatic text gestures. Use `--position left-ear` to start at the ear. Listener commands require the optional JSON field `sasayaki_request`, consumed locally. Use `X-Sasayaki-Session` to separate conversations (64 most recent sessions, one shared default). The proxy forwards Authorization to the configured local server. Check `/health` for the proxy and `/v1/models` for the upstream. See Server-Timing for synthesis and processing times.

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

Wrap a synchronous TTS function once per conversation with `speak = binaural_tts(synthesize)` from sasayaki. Call `speak("内緒だよ。", request="続きを聞かせて")`. WAV bytes in yield stereo WAV bytes out. A pair of samples and rate yields a float32 stereo array and 48000. See the [Irodori HTTP example](examples/irodori.py). Pass `reply=` to Scene.render for the same text cues. Japanese shyness and laughter trigger a small retreat, sleepy lines a lean forward. These small gestures rest for two replies. Confidential speech from the front moves to the last ear (initially left, selectable with `--secret-side right`) in up to 1.05 s and stays through the line. An automatic visit returns on the next ordinary reply. Requests and fixed poses take precedence. Use `Scene(gestures=False)` to disable them.

Default filters use measured KU100 HRIRs from TH Köln (25 cm, horizontal plane). Use `hrir="synthetic"` for the previous approximation. Code is MIT. The measured bank and processed demo WAVs use [CC BY-SA 3.0](NOTICES.md). Perceived front and rear separation varies by listener. Optional trusted HRIR tables use a 48 kHz floating-point NumPy array of shape `(360, 2, 128)`, left then right, with 0° in front, 90° left, 270° right and a 25-sample reference delay.

Run `python -m unittest discover -s tests -v` for tests and `python examples/demo.py` to make a fresh set in `demo-generated/`. Run `python examples/pack_demo.py` for a standalone offline player at `dist/SASAYAKI-demo.html`. See [notices](NOTICES.md) for dependencies and audio credits.

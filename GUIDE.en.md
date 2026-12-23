# SASAYAKI　v0.13.4 Beta

A Python library and local HTTP relay for binaural speech. Use a Python 3.10+ virtual environment.

```sh
python -m pip install "https://github.com/AnaldoChickDonald/SASAYAKI/releases/download/v0.13.4-beta/sasayaki_audio-0.13.4b1-py3-none-any.whl#sha256=dc4bdc4d3a904723101656f73293031dd10095b3f0bd33c4754334b0f4dc8716"
```

Wrap an existing TTS function with `sasayaki.binaural_tts` once per conversation, or start `sasayaki-serve --upstream http://127.0.0.1:8080 --port 18086` with your local server's port. Point only the speech endpoint to `http://127.0.0.1:18086/v1/audio/speech`. Use [Windows setup](WINDOWS.en.md) for a portable app without a Python installation.

[Watch the 35-second comparison and listen to five short scenes](https://analdochickdonald.github.io/SASAYAKI/) with matched takes in mono, line-by-line conversation and full-script staging. A confidence, ear care, bedtime, reassurance and a farewell use no side assignments, acting tags or LLM. In [Bedtime](https://analdochickdonald.github.io/SASAYAKI/?scene=sleep#scenes), the voice leans in slightly on the question. Conversation mode waits for the next line before moving closer. Full-script staging can start the move in the gap after the question. Recognition depends on Japanese phrasing and context. Use the same session for consecutive replies.

[日本語](GUIDE.md) · [Compare three workflows](index.html) · [Voice acting demo](demo/voices/index.html) · [Windows](WINDOWS.en.md) · [MIT License](LICENSE)

Extract the full source or showcase ZIP and open **index.html** in a browser. Wear headphones and start at low volume. Switch during playback to hear the same four Japanese takes, aligned to the same 9.18 seconds.

| Workflow | What to send | Listen for |
| --- | --- | --- |
| 1. Automatic chat | A regular speech request via the local proxy | These four lines stay near the center. A secret can bring the speaker closer. |
| 2. Directed chat | Add a listener utterance or a direction such as `"sasayaki_request": "右耳に来て"` | One request moves the voice to the right ear and the position persists in that session. |
| 3. Script | An entire script, optionally with acting cues or existing recordings | The speaker moves closer to the left during a pause in line two and returns to center on the last line. No LLM required. |

The main branch reads existing whisper tags such as `[whispering]おはよう。` or `<whisper>おはよう。</whisper>` and explicit whisper instructions for spatial motion in Standard. It forwards the original text and instructions. Use tags supported by your speech engine. For mixed kiss and whisper cues, the automatic move is suppressed for the whole utterance. Split the lines to place them separately. Audio alone cannot identify a kiss. Explicit positioning takes priority.

This feature is newer than the v0.13.4 Beta downloads. In a fresh virtual environment run `python -m pip install .` from the root of the main checkout. For Muse, reinstall the integration from the full main checkout.

For chat, Standard keeps the original delivery. Emotion can supply acting instructions to Irodori if none are provided. The script renderer uses the supplied performance. Tags like `<whisper>` can guide placement. The spatial filters alone cannot turn speech into a whisper.

### Local benchmark

| Use | Audio | Processing | With TTS | Range with TTS |
| --- | ---: | ---: | ---: | ---: |
| 1. Standard | 5.52 s | 208 ms | 390 ms | 268–466 ms |
| 2. Standard with direction | 5.52 s | 154 ms | 304 ms | 226–448 ms |
| 1. Emotion | 5.80 s | 144 ms | 276 ms | 232–379 ms |
| 3. Four lines | 9.18 s | 275 ms | 692 ms | 406–981 ms |

Windows, Ryzen 7 7800X3D, RX 9070 XT, speech.cpp 0.19.0, Irodori PDD4 on Vulkan, 48 kHz, no LLM. Median of seven warm runs. Chat used one line about a secret and the proxy's Server-Timing. The script used the four demo lines. Processing alone includes assembly of the four pre-rendered takes. Planning alone took 1.19 ms. With TTS includes saving the WAV and excludes startup, ASR, chat generation and playback.

Try the included recording after installation with `sasayaki-script demo/story/lines.json demo/story/time.json result.wav --master demo/story/mono.wav`.

**Close-ear focus** is automatic in scripts, WAV conversion and the conversation relay. Only when the voice reaches either ear does the renderer tighten proximity and lift sustained quiet whispers by up to 6 dB equally in both channels. Gain eases off around loud peaks and on retreat. Frontal kisses and distant side positions are excluded. Detection uses level and spectral content, so quiet background sounds can also be raised.

**Restore whisper detail (experimental)** is off by default. Enable it in the script menu, add `--fidelity` to a script WAV export, or call `render_script(..., fidelity=True)`. The renderer estimates treble loss for the source breath and KU100 direction, then applies a shared correction before spatialization. It smooths rapid tonal changes during motion. A 4× oversampled peak check sets a single gain across both ears and the entire take to preserve loud exhalations. Output may be quieter. Long renders require temporary disk space (about 23 MB per minute). Timing and motion stay the same. This option cannot recover frequencies missing from the source. It does not affect the live relay.

**“At the other ear” depends on where the last reply ended.** Each conversation keeps its own position. Pass in the listener's Japanese request and a complete reply from your preferred speech engine.

Turn a recording or synthesized line into a stereo WAV for headphones. Place a voice at either ear, step back to one side or move around the listener. Processing runs locally on the CPU.


[Conversation A](https://analdochickdonald.github.io/SASAYAKI/#conversation-a) · [Conversation B](https://analdochickdonald.github.io/SASAYAKI/#conversation-b) · [Copy setup instructions](https://analdochickdonald.github.io/SASAYAKI/#setup)

## Example settings for three listening styles

Start with everyday chat. Movement controls how often and how far the voice moves on its own. Ear intensity controls how close it sounds once it reaches your ear.

| Setting | Everyday chat | Up-close ASMR | Shy character |
| --- | --- | --- | --- |
| Mode | Standard | Emotion | Emotion |
| Movement | Normal | Active | Subtle |
| Ear intensity | Auto | Intimate | Auto |
| Character | Natural | Intimate | Shy |
| Whisper boost | On | On | On |

For a shy voice that whispers very close, keep the Shy settings and change only ear intensity to Intimate. Apply the values individually. These are examples, not built-in presets.

## Ear sound

Ear sound defaults to Auto. Gentle approaches and bedtime scenes use Natural, secrets use Zero distance (F), and ear care or explicit whisper cues use Intimate. Transitions are smoothed. Intimate reduces the far ear by up to an additional 2.5 dB. These settings affect only close ear passages. Plain WAV input without dialogue context uses F in Auto.

Choose a fixed level in advanced settings. Saved fixed levels are preserved. Export again or apply settings to the relay. Quiet whisper lift (on by default), voice acting (Standard / Emotion) and motion frequency are independent.

The five scenes on the showcase page support time-aligned comparison in conversation and script playback. In the three scenes without ear contact, choose “Compare at left ear” for a fixed-position audition. Auto restores the original motion.

### Recommended inputs and limits

- Use headphones and start quietly. Prefer a clean mono speaker. Stereo is averaged to mono, so existing spatial cues or out-of-phase material may disappear.
- Music, effects and simultaneous speakers move together. Turn off whisper lift if background sounds become prominent.
- Script direction needs lines aligned with audio. Plain WAV conversion uses the requested path. No video import or automatic transcription is included. The relay processes complete WAV responses.
- Ear contact is a perceptual effect. Distance and front/back perception vary by listener and equipment.



`sasayaki` / `sasayaki-script` / `sasayaki-serve` · `--intensity auto|natural|standard|intimate` · `--no-whisper-boost`

```python
from sasayaki import EarSettings, Scene, convert_wav
ears = EarSettings("natural", whisper_boost=False)
scene = Scene(ear_settings=ears)
convert_wav("voice.wav", "out.wav", to="left-ear", ear_settings=ears)
```

## Script rendering (0.13.4 Beta)

**Sustain emotion and add subtle head and body motion** is on by default. Short acknowledgements can carry the posture of a shy, happy or reassuring line. Emotional intensity and closeness decay separately on the script clock. Topic changes, explicit directions and longer pauses end the gesture. Nothing carries into a new script.

Small movements stay on the same side. A gentle treble change simulates turning the mouth away, independently of body position. This does not change synthesis settings, pitch or clip duration. Script previews include the estimated mood. The rendered cue sheet can include `emotion`, `carried`, `closeness`, `swayDeg` and `turnDb`.

This setting works with scene staging and the optional local LLM. Uncheck it or use `--no-presence` or Python `presence=False` to compare with 0.11.0. Also turn off audio sync for a 0.10.0 comparison. Older staging modes and the live relay are unchanged.

**Sync motion with breaths, pauses and endings** is enabled by default. The script renderer examines the mono performance in 10 ms frames. It can shift an existing approach into a likely breath or a pause, hold through a fading vowel and ease away in a break. Breath detection is approximate. Uncertain cues retain the original timing. Audio duration, clip timing and speaker side are preserved.

This applies to scene staging with or without a local LLM. Text-only plans, older 0.9.9 and 0.9.7 modes and live speech relay are unaffected. Clear the menu checkbox or use `--no-sync` or Python `sync=False` to compare with 0.10.0. In returned cue sheets `sync` marks a breath candidate, pause, gap or protected tail. `motionWindowSec` gives the planned interval before smoothing. Estimated onset and tail times are in seconds from master zero.

**Scene staging (no LLM)** is the default. It handles private remarks, ear care, massage, nursing, bedtime and comfort. Use the Script rendering menu and a UTF-8 text file with one spoken line per row or a JSON object containing a `lines` array with `text` fields. The scene plan uses provisional timing and excludes the dialogue. To synthesize a WAV directly, run one Irodori model with a default voice at the original local speech URL. This sends the lines and any existing instructions to Irodori. The simple importer inserts 460 ms between takes. Use pre-rendered audio for effects and custom timing.

```sh
sasayaki-script story.txt plan.json --plan
sasayaki-script story.txt output.wav --tts-port 18085
sasayaki-script story.txt output-ai.wav --tts-port 18085 --llm-port 18090
```

**Stage with a local LLM** is optional. This sends dialogue to the chosen port on 127.0.0.1. Use a trusted local server with one model on `/v1/models` and JSON Schema support on `/v1/chat/completions`. Review its logging settings. Long scripts use groups of up to 40 lines or 2,200 characters with shared context. Invalid replies, unavailable models, scripts over 512 lines or lines over 500 characters revert to local scene staging for the entire script. Look for `local`, `llm` or `fallback` in the planner field. Direct synthesis accepts at most 512 lines of 1,000 characters each and 30 minutes of audio. Use `--voice NAME` to specify a registered voice. For WAV export, select Dialogue staging (0.9.9) or use `--flow` for the previous behavior.

### Using existing takes or a master WAV

Untagged Japanese lines use nearby dialogue and pauses. Keep each line in its own clip and render the whole exchange together. A lead-in to a confidence can start a lean before the private remark. A check-in during ear care stays near that ear. A change of subject lets the speaker move back. The renderer examines up to eight preceding clips and three following clips. A small statistical model adjusts angle and proximity. Keep explicit cues where timing matters.

Script rendering now tracks the previous ear, Japanese scene cues and the elapsed time since a close sound. Use `--classic` or `classic=True` to compare against 0.9.7.

Choose **Script rendering** to spatialize [japanese-tts-asmr](https://github.com/shino369/japanese-tts-asmr) offline. Choose the lines JSON, then either the assembly manifest and a folder of WAV takes, or the timestamp JSON produced with `--timeline` and its original master WAV. Choose a new output name. Matching clip IDs are required. No server or per-line placement is needed.

Soft speech moves slightly closer. Whispers approach one ear. A standalone [kiss] moves close to the center. Repeats stay close. A kiss within a whisper stays at that ear. Use [left cheek kiss], [right neck kiss] or [left ear kiss] to specify placement. Timing within one take is approximate. Separate effects into individual takes for precise timing. Use isolated speech, up to 30 minutes. Output is a new 48 kHz stereo PCM24 WAV. The renderer adds spatial cues only and does not synthesize sound effects or change the speaker's delivery.

```sh
sasayaki-script examples/whisper-asmr.json examples/timeline.json stereo.wav --takes work/takes
sasayaki-script examples/whisper-asmr.json work/timeline.json stereo-master.wav --master work/master.wav
```

## Conversational gestures in 0.9.5

Standard and Emotion infer small movements from Japanese replies. The default Natural profile approaches on the same side at about 10–16 degrees. A gentle high-frequency change simulates mouth direction. Secret asides can move all the way to the ear. Explicit placement and holds take priority. Use `Scene(adaptive=False)` for the earlier frontal gestures.

For more context, the local relay and `binaural_tts` accept optional `sasayaki_listener` (current listener text, up to 1024 characters) and `sasayaki_turn` (one ID per reply, up to 80 ASCII letters, digits, dots, hyphens or underscores). Reuse that ID for consecutive parts of one reply. Neither field is passed to the speech engine. Use separate `X-Sasayaki-Session` values per conversation. For `Scene.delivery` and `Scene.render`, use `listener` and `turn`. Direct placement still uses `sasayaki_request` or `request`.

## Windows portable edition

Choose **Language / 言語 → English** and restart, or launch once with `--lang=en`. Use **Presets → Tune motion** for lean, retreat, speed and variation. Starting with the third repeated gesture, variation changes timing and depth. Set variation to zero to disable this behavior. Speaker directions take precedence. See the [release notes](RELEASE_NOTES.md) and [engine examples](ENGINES.md).

If you have the Windows x64 package, extract the entire ZIP and open **SASAYAKI.exe**. Keep the adjacent `_internal` directory. This edition bundles Python. The GitHub source archive does not include the executable.

Start the local Irodori server first. Check the original speech URL and select **Check and start**. The launcher checks the model list, relay port and stereo rendering without opening the microphone. Copy the new URL into the speech settings or explicitly select a supported JSON file. Keep the launcher running during use. Select **Restore original URL** before removing the portable folder. This restores the linked JSON field after confirmation, or copies the original URL for you to paste back manually. Merely closing the launcher stops the relay. See [Windows setup](WINDOWS.en.md).

## Comparing voices

Open [demo/voices/index.html](demo/voices/index.html) from the extracted archive. Use headphones to compare the original mono Irodori speech, the same recording processed in Standard and a new synthesis with Emotion's automatic delivery instruction. Choose **Standard → Emotion** to compare only the two binaural takes. Emotion now uses more expressive delivery for explicit cues such as a giggle, yawn or excited celebration, while keeping ordinary greetings understated. The four scenes use an original synthetic voice with the Natural character and normal motion. The map follows the actual rendering path, with a brief pause near the crest of each conversational gesture. [Audio credits and comparison notes](demo/voices/README.md) · [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).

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

Wrap a synchronous TTS function once per conversation with `speak = binaural_tts(synthesize)` from sasayaki. Call `speak("内緒だよ。", request="続きを聞かせて")`. WAV bytes in yield stereo WAV bytes out. A pair of samples and rate yields a float32 stereo array and 48000. See the [Irodori HTTP example](examples/irodori.py). Pass `reply=` to Scene.render for the same text cues. Japanese shyness and laughter trigger a small retreat, sleepy lines a lean forward. By default these small gestures rest for two replies. Confidential speech from the front moves to one ear (random by default, selectable with `--secret-side left` or `--secret-side right`) in up to 1.05 s by default (Emotion can time arrival to a quieter phrase after a pause) and stays through the line. An automatic visit returns on the next ordinary reply. Requests and fixed poses take precedence. Use `Scene(gestures=False)` to disable them.

Default filters use measured KU100 HRIRs from TH Köln (25 cm, horizontal plane). Use `hrir="synthetic"` for the previous approximation. Code is MIT. The measured bank and processed demo WAVs use [CC BY-SA 3.0](NOTICES.md). Perceived front and rear separation varies by listener. Optional trusted HRIR tables use a 48 kHz floating-point NumPy array of shape `(360, 2, 128)`, left then right, with 0° in front, 90° left, 270° right and a 25-sample reference delay.

Run `python -m unittest discover -s tests -v` for tests and `python examples/demo.py` to make a fresh set in `demo-generated/`. Run `python examples/pack_demo.py` for a standalone offline player at `dist/SASAYAKI-demo.html`. See [notices](NOTICES.md) for dependencies and audio credits.

## Interruptions

The app detects speech, stops output immediately and discards stale buffers. The relay accepts complete WAV phrases only. URL-only clients commit at synthesis time. Use one `sasayaki.InterruptibleCall` per call, passing `played_frames` to `speech_started` to resume from the estimated position heard. See [example](examples/barge_in.py).

For HTTP, check `deferred_playback` in `/health`. Set `X-Sasayaki-Playback: deferred` and a unique `X-Sasayaki-Session` on speech requests. After playback POST JSON to `/playback` with the same session and `X-Sasayaki-Control: playback`. Use `{"id":"<X-Sasayaki-Playback-ID>","finished":true}` for completion. For interruption send `{"id":"<X-Sasayaki-Playback-ID>","played_frames":12000}` instead, using frames actually heard at 48 kHz. Zero discards a phrase. Wait for acknowledgement before requesting the next phrase. Only one pending ID per session is supported. Stale IDs return 409. This does not cancel upstream TTS.

# SASAYAKI for Windows x64

In Standard, existing whisper cues can bring the voice closer without changing the acting instructions. Kiss cues in the same utterance suppress automatic approach.

## Getting started

The portable app is unsigned. Check the source and compare the complete hash from `Get-FileHash .\SASAYAKI-0.13.5b1-Windows-x64.zip` with SHA256SUMS-0.13.5b1.txt. A match checks integrity only. Stop if unsure. Keep Windows protection on.

1. Start Irodori and note the current speech URL. Open SASAYAKI.exe.
2. Verify the top URL and start the relay.
3. Copy the lower URL into the speech app and keep SASAYAKI open. Restore the original URL before stopping.

Help → Support diagnostics shows a preview. Only the displayed fields can be copied. Nothing is sent automatically.

## Ear sound

Ear sound defaults to Auto. Gentle approaches and bedtime scenes use Natural, secrets use Zero distance (F), and ear care or explicit whisper cues use Intimate. Transitions are smoothed. Intimate reduces the far ear by up to an additional 2.5 dB. These settings affect only close ear passages. Plain WAV input without dialogue context uses F in Auto.

Choose a fixed level in advanced settings. Saved fixed levels are preserved. Export again or apply settings to the relay. Quiet whisper lift (on by default), voice acting (Standard / Emotion) and motion frequency are independent.

The five scenes on the showcase page support time-aligned comparison in conversation and script playback. In the three scenes without ear contact, choose “Compare at left ear” for a fixed-position audition. Auto restores the original motion.

### Recommended inputs and limits

- Use headphones and start quietly. Prefer a clean mono speaker. Stereo is averaged to mono, so existing spatial cues or out-of-phase material may disappear.
- Music, effects and simultaneous speakers move together. Turn off whisper lift if background sounds become prominent.
- Script direction needs lines aligned with audio. Plain WAV conversion uses the requested path. No video import or automatic transcription is included. The relay processes complete WAV responses.
- Ear contact is a perceptual effect. Distance and front/back perception vary by listener and equipment.

## Script rendering (0.13.5 Beta)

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

For automatic movement on untagged Japanese dialogue, leave classic staging off. Use one line per clip and render the surrounding dialogue in the same timeline. No extra model download is required.

Japanese scene cues and prior positions affect timing and placement. Select **Use classic staging (0.9.7)** in the menu to compare both versions.

Choose **Script rendering** to spatialize [japanese-tts-asmr](https://github.com/shino369/japanese-tts-asmr) offline. Choose the lines JSON, then either the assembly manifest and a folder of WAV takes, or the timestamp JSON produced with `--timeline` and its original master WAV. Choose a new output name. Matching clip IDs are required. No server or per-line placement is needed.

Soft speech moves slightly closer. Whispers approach one ear. A kiss tag within a whisper stays on the same side. Timing within one take is approximate. Separate effects into individual takes for precise timing. Use isolated speech, up to 30 minutes. Output is a new 48 kHz stereo PCM24 WAV. The renderer adds spatial cues only and does not synthesize sound effects or change the speaker's delivery.

## Conversation relay

1. Extract the whole ZIP. Keep SASAYAKI.exe and _internal together. No Python setup is needed. Start your local Irodori server separately.
2. In Language / 言語 select English and reopen the app. For a single launch use SASAYAKI.exe --lang=en. The Japanese sample lines, listener directions and speech instructions remain Japanese.
3. Enter the same local speech URL your chat app uses, including its path. Start with Standard and the Natural character. Select Check and start.
4. Lower headphone volume and try a preview. The preview uses the first model's default voice. Copy URL and paste it into the speech settings of your chat app. Keep the relay open.
5. Emotion fills empty acting instructions on compatible Japanese speech servers. Choose a character for everyday use. Under Advanced motion or Presets → Tune motion, adjust the motion level, how far the speaker leans in or draws back, speed and repetition variation. Select OK and Apply settings. Saving a preset excludes voices and connection details.
6. To disconnect, choose Restore original URL. Paste the original URL back into your chat app before stopping the relay. If you linked a supported JSON file, close the chat app first and confirm the restoration. Simply exiting stops the relay without reverting the URL.
7. For troubleshooting, check that your speech server supports /v1/models and /v1/audio/speech with complete WAV responses. The client must play stereo. The relay runs on this computer and does not open a microphone.

Settings are stored in %LOCALAPPDATA%\SASAYAKI. To update, close the old version and extract to a new folder. If you want to roll back, restore the original URL first and keep a backup of your old settings.

## Conversational gestures in 0.9.5

Standard and Emotion infer small movements from Japanese replies. The default Natural profile approaches on the same side at about 10–16 degrees. A gentle high-frequency change simulates mouth direction. Secret asides can move all the way to the ear. Explicit placement and holds take priority. Use `Scene(adaptive=False)` for the earlier frontal gestures.

For more context, the local relay and `binaural_tts` accept optional `sasayaki_listener` (current listener text, up to 1024 characters) and `sasayaki_turn` (one ID per reply, up to 80 ASCII letters, digits, dots, hyphens or underscores). Reuse that ID for consecutive parts of one reply. Neither field is passed to the speech engine. Use separate `X-Sasayaki-Session` values per conversation. For `Scene.delivery` and `Scene.render`, use `listener` and `turn`. Direct placement still uses `sasayaki_request` or `request`.

# SASAYAKI for Windows x64

1. Extract the whole ZIP. Keep SASAYAKI.exe and _internal together. No Python setup is needed. Start your local Irodori server separately.
2. In Language / 言語 select English and reopen the app. For a single launch use SASAYAKI.exe --lang=en. The Japanese sample lines, listener directions and speech instructions remain Japanese.
3. Enter the same local speech URL your chat app uses, including its path. Keep Standard and Normal for your first test. Select Check and start.
4. Lower headphone volume and try a preview. The preview uses the first model's default voice. Copy URL and paste it into the speech settings of your chat app. Keep the relay open.
5. Emotion fills empty acting instructions on compatible Japanese speech servers. Under Presets → Tune motion, adjust how far the speaker leans in or draws back, speed and repetition variation. Select OK and Apply settings. Saving a preset excludes voices and connection details.
6. To disconnect, choose Restore original URL. Paste the original URL back into your chat app before stopping the relay. If you linked a supported JSON file, close the chat app first and confirm the restoration. Simply exiting stops the relay without reverting the URL.
7. For troubleshooting, check that your speech server supports /v1/models and /v1/audio/speech with complete WAV responses. The client must play stereo. The relay runs on this computer and does not open a microphone.

Settings are stored in %LOCALAPPDATA%\SASAYAKI. To update, close the old version and extract to a new folder. If you want to roll back, restore the original URL first and keep a backup of your old settings.

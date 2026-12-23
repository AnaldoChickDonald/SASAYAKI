# SASAYAKI v0.13.5 Beta

「[whispering]おやすみ。」といった囁きの指定で、Standard でも声が耳元に近づきます。台詞と既存の演技指示はそのまま音声合成エンジンへ渡します。

- 同じ発話にキスの指定や「ちゅっ」があるときは、タグによる接近を控えます。正面では正面、耳元では同じ耳を保ちます。音だけでキスを識別する機能はありません。
- Python の InterruptibleCall で再生タスクがキャンセルされたり、再生処理が例外を返したりしたときに、該当する再生キューを停止します。
- [試聴ページの左右チェック](https://analdochickdonald.github.io/SASAYAKI/#stereo-check)で、マイクを使わずイヤホンの左右を確認できます。

## ダウンロード

- **Windows x64**　Windows-x64.zip をすべて新しいフォルダーに展開し、SASAYAKI.exe を起動します。未署名です。既存の設定ファイルを削除する必要はありません。
- **Python 3.10 以上**　whl をダウンロードし、仮想環境で `python -m pip install --upgrade ./sasayaki_audio-0.13.5b1-py3-none-any.whl` を実行してください。更新後は中継を再起動します。
- **Muse**　連携済みのスペースは[専用スキル](https://github.com/AnaldoChickDonald/SASAYAKI/blob/v0.13.5-beta/skills/sasayaki-muse-talk/SKILL.md)で再導入します。iPhone 実機での通話は未検証です。
- **試聴**　Showcase.zip はオフライン試聴用です。Voice-Demo は音声の比較用です。

[使い方](https://github.com/AnaldoChickDonald/SASAYAKI/blob/v0.13.5-beta/GUIDE.md)　[クレジットとライセンス](https://github.com/AnaldoChickDonald/SASAYAKI/blob/v0.13.5-beta/NOTICES.md)

## English

Standard follows existing whisper cues in live calls while preserving the original dialogue and acting instructions. Kiss cues in the same utterance suppress automatic approach. InterruptibleCall now flushes current playback on cancellation or failure. The listening page includes a left/right headphone check.

Use the unsigned Windows x64 ZIP or install the Python wheel. Restart the relay after upgrading. The Muse integration is experimental and has not been tested on an iPhone.

---

# SASAYAKI v0.13.4 Beta

Windows 版では、普段の動き方を「キャラクター」だけで選べるようにしました。動きの積極性は「動きの詳細設定…」に移しました。保存済みの設定、音響処理、初期値は従来通りです。

- [イヤホンで試聴](https://analdochickdonald.github.io/SASAYAKI/)　[設定の組み合わせ例](https://analdochickdonald.github.io/SASAYAKI/#settings)　[導入方法](https://github.com/AnaldoChickDonald/SASAYAKI#readme)
- Windows 版は Windows-x64.zip（未署名）を展開して SASAYAKI.exe を起動します。Python 版は wheel、オフライン試聴には Showcase.zip を選んでください。
- [クレジットとライセンス](https://github.com/AnaldoChickDonald/SASAYAKI/blob/v0.13.4-beta/NOTICES.md)

Choose a character on the main Windows screen. Motion level is now under Advanced motion. Existing settings, defaults and audio rendering are unchanged.

# SASAYAKI v0.13.3 Beta

[会話デモ A で内緒話を聴く](https://analdochickdonald.github.io/SASAYAKI/#conversation-a)　[会話デモ B で囁きを聴く](https://analdochickdonald.github.io/SASAYAKI/#conversation-b)　[AIへの導入指示をコピー](https://analdochickdonald.github.io/SASAYAKI/#setup)

- 「小さな声で囁いて」「おやすみって囁いて」などに対応。聞き手の指示を渡せる連携で使えます。
- 内緒話の直後に短い打ち明け話が続くときは同じ耳に留まります。Emotion では「もう一回」で直前の囁きも引き継ぎます。
- [導入方法](https://github.com/AnaldoChickDonald/SASAYAKI#readme)。Python は wheel、Windows は Windows-x64.zip（未署名）、オフライン試聴は Showcase.zip を選んでください。音声合成エンジンは別途必要です。
- 会話デモは収録済みの合成音声です。聞き手は字幕のみ。囁きの音量は試聴用に調整しています。[クレジット](https://github.com/AnaldoChickDonald/SASAYAKI/blob/v0.13.3-beta/NOTICES.md)

Japanese whisper requests now accept more phrasing. A brief disclosure can stay at the same ear, and Emotion can repeat a whispered delivery. The listening page includes two conversation videos and bilingual setup prompts. Start at low volume with headphones.

# SASAYAKI v0.13.2 Beta

添い寝とお別れの演出を配布版にも収録しました。「そっちに行ってもいい？」「もうちょっとくっついていい？」など、直前の会話に合う問いかけに対応します。35秒の動画と、位置指定なしの5場面を聴き比べられます。

再生中断に対応するアプリ向けに、Python の InterruptibleCall と HTTP の再生結果通知を追加。耳元では息の混じった小声を左右同じ倍率で穏やかに補います。処理時間を減らすため、短い音声の無音部分と動かない区間の計算を削減しました。

- 初回導入は [README](https://github.com/AnaldoChickDonald/SASAYAKI#readme) から。Python は wheel、Windows は Windows-x64.zip（未署名）、オフライン試聴は Showcase.zip を選んでください。
- 音声合成エンジンは別途必要です。中継は文単位の WAV に対応します。割り込み検出や再生停止は通話アプリで行います。
- [動画・試聴](https://analdochickdonald.github.io/SASAYAKI/) ・ [クレジット](https://github.com/AnaldoChickDonald/SASAYAKI/blob/v0.13.2-beta/NOTICES.md)

The Python and Windows builds now include the latest dialogue cues. Optional playback acknowledgements retain the heard position during interruptions. A stereo-linked lift helps quiet whispers near the ear. Includes the 35-second comparison and the five interactive scenes. Use headphones at low volume.

### v0.13.2 Beta での計測

Windows 11 の開発機で Irodori-TTS v5 PDD4（speech.cpp、Vulkan、48 kHz）に HTTP 中継を接続し、新規環境にインストールした wheel で確認しました。初回を除いて4種類の短文（1.56〜2.64秒）を各12回、計48回計測。上流の WAV 受信後からステレオ WAV の準備までの追加時間は、中央値35.9 ms、95パーセンタイル53.8 ms、最大58.7 ms。50 ms 以内は40回でした。左右を移動する2.64秒の文では中央値51.4 ms。端末・負荷・台詞によって変わります。音声認識、返答生成、音声合成、通信待ち、デバイスでの再生遅延は含みません。

# SASAYAKI v0.13.1 Beta

台詞だけで動く5場面を追加しました。内緒話の次の一言、耳かき中の反対側への移動、添い寝の距離の持続、お別れのタイミングを調整しました。紹介ページでは同じ位置から原音・会話・台本を切り替えられます。

会話と台本の内容に合わせ、耳元の音響が自然・ゼロ距離（F）・密着の間で滑らかに切り替わります。詳細設定で固定することもできます。紹介ページでは同じ台詞で5場面を比較できます。囁きの自動補正は個別に解除できます。紹介ページの左耳への接近デモで、再生位置を保ったまま4通りを比較できます。Windows・Python・試聴用のファイル名は `0.13.1b1` です。

- 試聴は Showcase ZIP を展開して index.html を開きます。Windows は Windows-x64 ZIP、Python は wheel、開発用は Source ZIP を使います。
- デモ音声には [クレジットと条件](demo/voices/README.md) があります。合成モデル・話者用参照素材は含みません。
- Windows の再ビルドは tools/build_windows.py を使用します。配布物の licenses/sources にある3ファイルを dist/sources に置き、同じ依存バージョンで実行してください。

Use the new ear comparison in the offline Showcase. Default playback keeps the previous F rendering. Ear intensity and whisper gain are independent. See the README for measurements and input limitations.

---

# SASAYAKI v0.13.0 Beta

紹介ページのプレーヤーで、同じ音声を原音・会話の自動演出・指示付き会話・台本演出に切り替えて試せます。演技の比較は別に4場面を収録しました。どちらも同じ新しい合成話者です。README に処理時間と測定条件を追加しました。

- 試聴のみなら Showcase ZIP を展開し、最上位の index.html を開きます。
- Windows アプリは Windows-x64 ZIP、Python は wheel、開発用は Source ZIP です。ファイルのバージョン表記は `0.13.0b1` です。
- 音声デモは CC BY-SA 3.0 です。クレジットと加工内容は [試聴の記録](demo/voices/README.md) にあります。音声合成モデルは付属しません。
- 今回の変更は試聴、説明、配布準備が中心です。台本の先読みは会話中継には適用されません。定位の感じ方には個人差があります。

Extract the Showcase ZIP and open index.html to switch between automatic chat, directed chat and a staged script. Four additional scenes compare Standard and Emotion with a new synthetic voice. Both READMEs include local performance measurements. Beta filenames use 0.13.0b1.

---

# SASAYAKI 0.12.0 ・ ローカル評価版 / Local evaluation build

台本の中で感情と心理的な距離を短い返事にも引き継ぎます。顔の向きと上半身の動きは音声の間や余韻に合わせます。設定は「感情の持続と顔・身体の動き」で切り替えられます。LLMは任意です。

Short responses can retain the posture of the preceding line. A small turn of the head and a change of body position follow the performance. Use `--no-presence` for the prior rendering style.

---

## SASAYAKI 0.11.0 ・ ローカル評価版 / Local evaluation build

音声の息継ぎ候補、台詞内の間、語尾の余韻に合わせて、台本から決めた動きを調整します。デスクトップの「息継ぎ・間・語尾に動きを合わせる」か CLI の `--no-sync` で比較できます。既存WAVの変換には音声認識モデルもLLMも不要です。

Script rendering can now time existing gestures to likely breaths, pauses and fading endings. Disable audio sync to compare with 0.10.0. There is no new runtime dependency.

---

## SASAYAKI 0.10.0 ・ ローカル評価版 / Local evaluation build

台本の場面ごとに準備・接近・滞在・中断・復帰・終了の動きを組み立てます。TXT と lines JSON から演出案を作成でき、ローカル Irodori があればWAVにも書き出せます。ローカルLLMは任意です。標準・0.9.9・0.9.7の各方式はLLMなしで使えます。通話の中継や声の設定は変更しません。

Scene staging adds six situations and an optional local language model. Preview from a script alone or create stereo audio with a local Irodori server. Previous WAV staging modes remain available.

---

## SASAYAKI 0.9.9 ・ ローカル評価版 / Local evaluation build

タグのない日本語の台本に、呼びかけから打ち明け話に移るときの接近、耳かき中の確認、話題を変えたときの後退を追加しました。数え上げのような繰り返しでは接近を更新しません。演出は結合情報の順序と間を使います。台本ごとに状態を初期化し、実時間の通話と中継の動作は変えません。

Untagged Japanese dialogue now uses preceding and upcoming lines to stage approach, short stays and withdrawal. The offline script renderer includes aggregate coefficients. No training audio, transcripts or recognition models are bundled. Explicit performance tags and 0.9.7 classic staging remain available.

---

## SASAYAKI 0.9.8 ・ ローカル評価版 / Local evaluation build

台本から自動演出する際に、直前の声の位置、台詞の種類、耳元の効果音の間隔を考慮します。左右の移動には会話上の手掛かりを使います。短い確認の台詞は直前の耳に残し、場面の切り替わりでは距離を戻します。耳元の演技を確実に指定する場合は、引き続き演技タグや個別の効果音クリップをお使いください。音声合成先と会話用の中継には変更ありません。

Offline script rendering now considers preceding positions and Japanese dialogue cues. Compare with 0.9.7 via **Use classic staging**. No third-party recordings, transcripts, acoustic feature files or speech models are included in this update.

---

## SASAYAKI 0.9.7 ・ 公開候補版 / Release candidate

## 台本から自動演出

Windows の「台本から自動演出」と Python の `sasayaki-script` を追加しました。[使い方](README.md) ・ [Windows 手順](WINDOWS.md)。SHINOさんの台本と音声を使い、演技タグと前後の流れから距離と角度を決めます。個別 WAV と結合後のマスターに対応します。通常の会話モードと既存の試聴デモはこれまで通りです。

**Script rendering** reads japanese-tts-asmr scripts with WAV takes or a timestamped master. See [instructions](README.en.md). Delivery and sound effects must already be present in the input. No third-party tool, model or voice is included with this feature.

---

## SASAYAKI 0.9.6 ・ 公開候補版 / Release candidate

## 声の間に合わせた動きと聴き比べ

喜びは早めに寄り、気遣いや眠気では少し長く留まります。動きの頂点は声の続く箇所を優先し、短い台詞では留まる時間も短くします。動きを推定するための追加の音声合成や外部通信はありません。

[公開用デモ](demo/voices/index.html)は同じ架空の声の合成素材を使い、4場面の Standard と Emotion を Natural・標準で再処理しました。定位図はレンダリング時の軌跡を表示します。イヤホンで「喜び」の短い接近と「眠気」のゆっくりした戻りを比べてください。[比較条件と再配布時のクレジット](demo/voices/README.md)。

- Windows x64 用は `SASAYAKI-0.9.6-Windows-x64.zip` を展開し、[導入手順](WINDOWS.md)に従ってください。
- Python 用は `sasayaki_audio-0.9.6-py3-none-any.whl` です。
- 音声デモは `SASAYAKI-0.9.6-Voice-Demo.zip` を展開して index.html を開くか、単独の HTML を開いてください。

## Timing and listening demo

Conversational gestures favor sustained audio over quiet gaps. Joy has an early, brief hold. Sleepy and caring replies linger a little longer. Short lines have shorter holds. The [offline player](demo/voices/index.html) follows the rendered positions of all eight processed clips. All four scenes use Natural with normal motion. The [demo credits](demo/voices/README.md) apply when sharing the audio. Perceived distance and direction depend on the listener and headphones.

---

## SASAYAKI 0.9.5

## 会話に合わせた動き（0.9.5）

Standard と Emotion の両方で、標準の自発動作が有効です。URL を変更するだけでも、日本語の返答を手掛かりに気遣い、ねぎらい、喜び、軽いからかい、呼びかけ、照れ、おやすみを区別します。例えば「よく頑張ったね」では少し顔を寄せ、「えへへ、照れちゃう」では顔をそらして引きます。短い相づちでは動きを控えます。台詞に「ここだけの話」とあるときの耳元への移動は、正面での小さなしぐさとは別です。

Natural・標準では正面から約10〜16度の範囲で、基本は同じ側に寄ります。方向は直近に指定した側、初期値は左です。距離と顔の向きは声のある区間に合わせて変えます。顔の向きは高音の届き方による近似です。左右指定、静止、動きオフ、手動の演出を優先します。Python で従来の正面動作を使う場合は `Scene(adaptive=False)` を指定してください。

Windows用のファイル名は `SASAYAKI-0.9.5-Windows-x64.zip`、Python用は `sasayaki_audio-0.9.5-py3-none-any.whl` です。[導入と更新](WINDOWS.md) ・ [会話アプリとの連携](README.md)。今回の変更はPC版が対象です。日本語の判定は規則に基づき、聞こえ方には個人差があります。

## Conversational gestures in 0.9.5

Standard and Emotion infer small movements from Japanese replies. The default Natural profile approaches on the same side at about 10–16 degrees. A gentle high-frequency change simulates mouth direction. Secret asides can move all the way to the ear. Explicit placement and holds take priority. Use `Scene(adaptive=False)` for the earlier frontal gestures.

For more context, the local relay and `binaural_tts` accept optional `sasayaki_listener` (current listener text, up to 1024 characters) and `sasayaki_turn` (one ID per reply, up to 80 ASCII letters, digits, dots, hyphens or underscores). Reuse that ID for consecutive parts of one reply. Neither field is passed to the speech engine. Use separate `X-Sasayaki-Session` values per conversation. For `Scene.delivery` and `Scene.render`, use `listener` and `turn`. Direct placement still uses `sasayaki_request` or `request`.

---

## SASAYAKI 0.9.4 ・ 公開候補版 / Release candidate

## 今回試してほしいこと

1. イヤホンを両耳に着け、小さな音量で[内緒話のデモ](demo/voices/index.html)を聴いてください。Standard は原音を使い、Emotion は同じ台詞を演技指示付きで再合成しています。
2. Windows 版では Shy と「照れ」を選び、引く幅を100%から130%に変えて「設定を適用」を押します。同じ台詞で距離の差を確認できます。「感情の持続」で後続の台詞も試せます。
3. 同じ方向への自発的な動きが短い間隔で続くと、3回目から深さと時間が変化します。設定を0に戻すと一定です。感情を検出する頻度や、聞き手が指定した耳への経路は変えていません。
4. Language / 言語から英語表示に切り替えられます。話す言葉や日本語の指示はそのままです。

## 導入と更新

- Windows x64 用のファイル名は `SASAYAKI-0.9.4-Windows-x64.zip` です。ソース ZIP とは別です。[Windows 手順](WINDOWS.md)を参照してください。
- 旧版は終了し、新しいフォルダーに展開します。更新前に設定フォルダーを控えてください。0.9.3 の設定とプリセットは読み込めます。旧版へ戻すときは中継を解除し、退避しておいた旧版の設定を使用してください。
- Python 3.10 以上では `sasayaki_audio-0.9.4-py3-none-any.whl` を使えます。[エンジン別の接続例](ENGINES.md)を追加しました。
- 音声モデルは別途必要です。コードと音響データにはそれぞれ異なる利用条件があります。[同梱物](NOTICES.md)と[試聴音声のクレジット](demo/voices/README.md)を確認してください。

## 検証範囲

この開発機の Irodori で比較試聴用の合成と定位・感情の引き継ぎを確認。Windows 標準音声では WAV 変換を確認しました。VOICEVOX と Style-Bert-VITS2 は模擬サーバーでの確認です。別の未使用 PC での起動、聴感の個人差、各合成エンジンの全バージョンは未検証です。

## English

This candidate adds English desktop controls, configurable spontaneous gestures and subtle timing variation on repeated movements. Choose Language / 言語 → English, then reopen the launcher. Japanese acting cues and speech examples are unchanged. See [Windows setup](WINDOWS.en.md) and [engine examples](ENGINES.md). Keep a copy of your previous settings before updating. This version reads 0.9.3 presets. Older builds may reject customized presets.

Irodori was tested locally. Windows SAPI was tested via WAV files. VOICEVOX and Style-Bert-VITS2 integrations have mock HTTP tests only. Testing on a second, clean PC is still pending.

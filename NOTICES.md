# SASAYAKI · 素材と依存ライブラリ

コード、説明書、試聴プレーヤーと原音 source.wav は [MIT](LICENSE) です。以下の測定データと同梱の加工デモは別条件です。

## KU100 · CC BY-SA 3.0 Unported

- HRIR (HRIR_CIRC360_NF025), Johannes M. Arend, Technische Hochschule Koeln, Germany. Neumann KU100, 25 cm, horizontal circle, 48 kHz. Original metadata license “CC 3.0 BY-SA”.
- [Measurement project](https://audiogroup.web.th-koeln.de/ku100nfhrir.html) · [Original SOFA file](https://sofacoustics.org/data/database/thk/HRIR_CIRC360_NF025.sofa) · [CC BY-SA 3.0 Unported](https://creativecommons.org/licenses/by-sa/3.0/)
- SASAYAKI contributors extracted Data.IR in its original order and converted it to float32 NumPy format (sasayaki/ku100_025_48k.npy). The converted data and bundled processed demos demo/front.wav and demo/back.wav (filtering and movement applied to our synthetic chime) are distributed under the same CC BY-SA 3.0 license.
- 測定データおよび上記加工デモを再配布する際は作者、出典、変更内容、ライセンスを表示し、改変版も同じ条件で共有してください。独自の音源の権利や利用条件は個別に確認してください。

## Irodori Voice Demo

[demo/voices のクレジットと生成条件](demo/voices/README.md) を参照してください。比較用 WAV とその連続試聴版は CC BY-SA 3.0 です。原音は新規の AI 合成音声です。紹介ページの demo/story の比較音声4本も同条件です。立体化した3本および Standard と Emotion には上記 KU100 の加工を含みます。モデルや既存の話者素材は含みません。

## Listening tour

demo/tour.wav is a 29.30 second edit of the secret, ear care and bedtime scripted demos below, with linked gain and pauses. The same speaker credits, KU100 attribution and CC BY-SA 3.0 terms apply.

## Five dialogue scenes

The 32 WAV files in demo/scenes are original Irodori synthetic takes and their conversational and scripted KU100 renders, including fixed levels and left-ear auditions. The [same synthetic speaker, model credits and CC BY-SA 3.0 terms](demo/voices/README.md) apply. Processing includes fades, pauses, position changes and linked gain. The script versions include high-frequency correction.

## Ear focus demo

The four WAVs in demo/ear use the same AI-generated acted secret take credited in [the voice demo notes](demo/voices/README.md), with KU100 filtering, movement, distance and optional whisper gain. CC BY-SA 3.0 applies to all four processed files.

## Windows 版の音声ライブラリ / Windows audio libraries

Windows x64 ZIP の licenses フォルダーには、Python とライブラリのライセンスを収録しています。音声処理に使う下記のライブラリは無保証です。対象ライブラリの変更・交換や、その変更のデバッグに必要なリバースエンジニアリングを制限しません。対応ソースは licenses/sources に同梱します。Python 版を使ってライブラリを差し替えることもできます。

- [Python-SoXR 1.2.0](https://pypi.org/project/soxr/1.2.0/) and its bundled libsoxr (LGPL 2.1 or later), including PFFFT notices.
- [SoundFile 0.14.0](https://pypi.org/project/soundfile/0.14.0/) and [libsndfile 1.2.2](https://github.com/libsndfile/libsndfile/releases/tag/1.2.2) (LGPL 2.1 for libsndfile).

The Windows package includes license texts and library sources under licenses. The libraries come without warranty. You may replace the libraries and reverse engineer for debugging your modifications. Use the Python source release to rebuild with modified dependencies.

## Dependencies

実行時には pip で以下のパッケージをインストールします。各プロジェクトのライセンスが適用されます。

- [NumPy](https://numpy.org/) — 数値演算
- [SoundFile](https://github.com/bastibe/python-soundfile) / [libsndfile](https://github.com/libsndfile/libsndfile) — WAV の読み書き
- [python-soxr](https://github.com/dofuuz/python-soxr) / [SoXR](https://sourceforge.net/projects/soxr/) — サンプルレート変換

外部の音声や測定データを使う場合、利用と再配布の条件はそれぞれの提供元で確認してください。実行環境やネイティブライブラリをまとめて配布する場合も、各依存先の条件を確認してください。

Code, documentation, player and source.wav are MIT licensed. Runtime dependencies are installed separately and retain their respective licenses. Bring your own audio or measurements with appropriate permission.

## Video credits

SASAYAKI-0131.mp4 © 2026 SASAYAKI contributors. Original animated position display, Japanese captions and AAC encoding of demo/tour.wav. The video is under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). KU100 HRIR by Johannes M. Arend, TH Köln, converted and processed as above. [Synthetic voice credits](demo/voices/README.md). The original cover.png is MIT licensed.

The 35-second demo/showcase.mp4 and its poster demo/showcase.jpg © 2026 SASAYAKI contributors are licensed under [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/). New synthetic takes using the demo's Irodori-TTS-v5-Small-PDD-4step speaker, binaural rendering with KU100 HRIR © Johannes M. Arend, TH Köln (source above), loudness matching, phrase gain adjustments, fades, Japanese subtitles and position animation. No voice model or reference recordings are distributed.

## Conversation videos A and B

The two conversation videos in demo/ use original synthetic dialogue generated with Irodori-TTS-v5-Small-PDD-4step, spatialized with the KU100 responses credited above. Stereo gain was adjusted for listening. Video, mix and captions © SASAYAKI contributors, [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/).

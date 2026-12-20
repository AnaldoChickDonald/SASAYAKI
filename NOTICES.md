# SASAYAKI · 素材と依存ライブラリ

コード、説明書、試聴プレーヤーと原音 source.wav は [MIT](LICENSE) です。以下の測定データと同梱の加工デモは別条件です。

## KU100 · CC BY-SA 3.0 Unported

- HRIR (HRIR_CIRC360_NF025), Johannes M. Arend, Technische Hochschule Koeln, Germany. Neumann KU100, 25 cm, horizontal circle, 48 kHz. Original metadata license “CC 3.0 BY-SA”.
- [Measurement project](https://audiogroup.web.th-koeln.de/ku100nfhrir.html) · [Original SOFA file](https://sofacoustics.org/data/database/thk/HRIR_CIRC360_NF025.sofa) · [CC BY-SA 3.0 Unported](https://creativecommons.org/licenses/by-sa/3.0/)
- SASAYAKI contributors extracted Data.IR in its original order and converted it to float32 NumPy format (sasayaki/ku100_025_48k.npy). The converted data and bundled processed demos demo/front.wav and demo/back.wav (filtering and movement applied to our synthetic chime) are distributed under the same CC BY-SA 3.0 license.
- 測定データおよび上記加工デモを再配布する際は作者、出典、変更内容、ライセンスを表示し、改変版も同じ条件で共有してください。独自の音源の権利や利用条件は個別に確認してください。

## Irodori Voice Demo

[demo/voices のクレジットと生成条件](demo/voices/README.md) を参照してください。比較用 WAV とその連続試聴版は CC BY-SA 3.0 です。原音は新規の AI 合成音声です。Standard と Emotion には上記 KU100 の加工を含みます。モデルや既存の話者素材は含みません。

## Dependencies

実行時には pip で以下のパッケージをインストールします。各プロジェクトのライセンスが適用されます。

- [NumPy](https://numpy.org/) — 数値演算
- [SoundFile](https://github.com/bastibe/python-soundfile) / [libsndfile](https://github.com/libsndfile/libsndfile) — WAV の読み書き
- [python-soxr](https://github.com/dofuuz/python-soxr) / [SoXR](https://sourceforge.net/projects/soxr/) — サンプルレート変換

外部の音声や測定データを使う場合、利用と再配布の条件はそれぞれの提供元で確認してください。実行環境やネイティブライブラリをまとめて配布する場合も、各依存先の条件を確認してください。

Code, documentation, player and source.wav are MIT licensed. Runtime dependencies are installed separately and retain their respective licenses. Bring your own audio or measurements with appropriate permission.

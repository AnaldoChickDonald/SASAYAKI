# SASAYAKI · 素材と依存ライブラリ

SASAYAKI のソース、説明書、試聴ページと同梱の WAV 3点には [MIT License](LICENSE) を適用します。[デモ生成スクリプト](examples/demo.py) は正弦波と固定シードの乱数からチャイムと風の音を作ります。録音した声、音声モデル、実測した頭部インパルス応答は配布物に含みません。

実行時には pip で以下のパッケージをインストールします。各プロジェクトのライセンスが適用されます。

- [NumPy](https://numpy.org/) — 数値演算
- [SoundFile](https://github.com/bastibe/python-soundfile) / [libsndfile](https://github.com/libsndfile/libsndfile) — WAV の読み書き
- [python-soxr](https://github.com/dofuuz/python-soxr) / [SoXR](https://sourceforge.net/projects/soxr/) — サンプルレート変換

外部の音声や測定データを使う場合、利用と再配布の条件はそれぞれの提供元で確認してください。実行環境やネイティブライブラリをまとめて配布する場合も、各依存先の条件を確認してください。

The code, documentation, player and three synthesized WAV files are distributed under the MIT License. Runtime dependencies are installed separately and retain their respective licenses. Bring your own audio or measurements with appropriate permission.

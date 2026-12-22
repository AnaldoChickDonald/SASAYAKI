# 音声合成との組み合わせ / Engine compatibility

| 音源 | 組み込み方 | この版で確認した範囲 |
| --- | --- | --- |
| Irodori | Windows 版または HTTP 中継 | 実機で既定音声の合成、比較、感情・位置の引き継ぎ |
| Windows SAPI | 完成した WAV を Python で変換 | Haruka / Zira の 22.05 kHz 音声から 48 kHz・24 bit ステレオへの変換と右耳の定位 |
| VOICEVOX ENGINE | 下の Python 例 | 模擬サーバーで音声クエリ取得、合成、WAV 変換 |
| Style-Bert-VITS2 | 下の Python 例 | 模擬サーバーでモデルと話者の指定、合成、WAV 変換 |

## 接続テストの読み方

VOICEVOX と Style-Bert-VITS2 の専用 API は Python アダプター経由です。Windows 中継の URL 置換だけで使えるのは互換の音声合成 API に限られます。専用 API の実モデルでの合成と声質は未確認です。

- [VOICEVOX の実装](https://github.com/VOICEVOX/voicevox_engine/blob/master/voicevox_engine/app/routers/tts_pipeline.py) に合わせ、音声クエリから合成へ JSON を渡します。
- [Style-Bert-VITS2 の実装](https://github.com/litagin02/Style-Bert-VITS2/blob/master/server_fastapi.py) に合わせ、POST /voice に台詞・モデル番号・話者番号を渡します。
- 模擬応答で日本語と記号の送信、モノラル WAV の変換、左右の指示、破損した WAV の拒否を検証します。再実行はソースのルートで `python -m unittest discover -s tests -p test_other_engines.py`。

## Python で動かす

SASAYAKI のソースを展開し、仮想環境で `python -m pip install .` を実行してから、同じフォルダーで使います。各エンジンを別途起動し、ポート・話者・モデルの番号を自分の環境に合わせてください。出力には新しいファイル名を指定します。

```powershell
python -m examples.other_engines --engine voicevox --port 50021 --speaker 1 --text "おつかれさま。" --request "左耳に来て" --out left.wav
python -m examples.other_engines --engine style-bert-vits2 --port 5000 --model 0 --speaker 0 --text "おかえり。" --request "右耳に来て" --out right.wav
```

接続例 (Source ZIP · `examples/other_engines.py`)は Standard 相当の処理です。台詞はこの PC の合成先に送ります。聞き手の指示は SASAYAKI だけで扱います。合成先のアクセスログには台詞が残る可能性があります。会話では同じ `adapter` の戻り値を会話ごとに使い回すと前の位置を維持します。

Windows 版の URL 変更には OpenAI 互換の音声合成 API と完全な WAV 応答が必要です。この2つのネイティブ API 用の例は、Python から直接呼び出します。演技指示の変換は含みません。

Run the examples from the source root with a local engine. Choose your installed speaker and model IDs. These adapters return stereo WAV via the Python API. They do not implement a desktop relay or Emotion instructions. The two native HTTP integrations have only been tested with mock servers.

参考にした通信仕様は [VOICEVOX ENGINE](https://github.com/VOICEVOX/voicevox_engine#http-リクエストで音声合成するサンプルコード) と [Style-Bert-VITS2](https://github.com/litagin02/Style-Bert-VITS2/blob/master/server_fastapi.py#L134-L153) です。

# SASAYAKI

**「囁いて」で、声が耳元へ。**

SASAYAKI は、日本語の会話や台本に合わせて声の位置と距離を変える Python ライブラリです。Irodori などの音声合成と連携できるローカル HTTP API も付属します。実測 KU100 による音響処理は CPU で動きます。

[35秒の動画と試聴](https://analdochickdonald.github.io/SASAYAKI/) · [導入ガイド](https://github.com/AnaldoChickDonald/SASAYAKI#readme) · [English](https://github.com/AnaldoChickDonald/SASAYAKI/blob/main/README.en.md)

## Install

```sh
python -m pip install ./sasayaki_audio-0.13.2b1-py3-none-any.whl
```

[GitHub Releases](https://github.com/AnaldoChickDonald/SASAYAKI/releases/tag/v0.13.2-beta) から wheel を取得し、ダウンロード先で Python 3.10 以上の仮想環境を使います。

### Python から使う

```python
from sasayaki import convert_wav

convert_wav("voice.wav", "binaural.wav", position="front", to="left-ear")
```

手元のモノラル WAV を、正面から左耳に寄る 48 kHz のステレオ WAV に変換します。出力は新しいファイル名を指定してください。会話中に台詞から位置を決める場合は、既存の音声合成関数を会話ごとに一度だけ包みます。

```python
from sasayaki import binaural_tts

# synthesize(text) は WAV バイト列または (PCM 配列, サンプルレート) を返す既存の関数
speak = binaural_tts(synthesize)
audio = speak("みんなには内緒だよ。")
next_audio = speak("うん。", request="囁いて")
```

### 会話アプリと HTTP API でつなぐ

同じ PC で Irodori などの音声合成サーバーを先に起動します。下の 8080 は実際のポートに置き換えてください。

```sh
sasayaki-serve --upstream http://127.0.0.1:8080 --port 18086 --mode Standard
```

会話アプリの**音声合成先だけ**を `http://127.0.0.1:18086/v1/audio/speech` に変更します。合成側は `POST /v1/audio/speech` で WAV を返し、再生側はステレオ WAV に対応している必要があります。音声合成モデルは別途用意します。

接続先だけを変えた場合は返答文から動きを選びます。聞き手の「囁いて」も反映するには、アプリが `sasayaki_request` または `sasayaki_listener` を渡す必要があります。複数の会話を分けるときは `X-Sasayaki-Session` に会話ごとの ID を設定します。

### Muse などの AI に導入を頼む

[Muse などに渡す手順](https://github.com/AnaldoChickDonald/SASAYAKI/blob/main/AGENTS.md)

> https://github.com/AnaldoChickDonald/SASAYAKI の AGENTS.md を読んで、SASAYAKI Standard を会話アプリの音声合成に組み込んで。耳元の強さは自動で。先に互換性を調べ、元の接続先を控えて、合成先だけを変更してね。人格・記憶・声のモデルはそのままで。「みんなには内緒だよ」のテスト音声でステレオ出力まで確認し、戻し方も教えて。

PC の設定を操作できる AI が対象です。Python を使わずに始める場合は [Windows 簡単導入版](https://github.com/AnaldoChickDonald/SASAYAKI/releases) を選べます。

### License

MIT for code. The included KU100 HRIR data by Johannes M. Arend, TH Köln, is distributed under CC BY-SA 3.0. [Attribution and modifications](https://github.com/AnaldoChickDonald/SASAYAKI/blob/main/NOTICES.md).

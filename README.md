# SASAYAKI

**「囁いて」で、声が耳元へ。**　[English](README.en.md)

Irodori などで合成した日本語の声に、会話や台本に合わせて左右の動きと距離感をつけます。音響処理は PC の CPU で動き、LLM は不要です。

**[🎧 原音と聴き比べる（35秒）](https://analdochickdonald.github.io/SASAYAKI/)**　 [内緒話を聴く](https://analdochickdonald.github.io/SASAYAKI/#conversation-a)　 [左右の切り替えを聴く](https://analdochickdonald.github.io/SASAYAKI/#conversation-b)

## 使い始める

- **AI に頼む**　[導入指示をコピー](https://analdochickdonald.github.io/SASAYAKI/#setup)して、PC を操作できる Muse や Codex に貼り付けます。
- **Python・API**　Python 3.10 以上の仮想環境で下のコマンドを実行し、[接続手順](GUIDE.md)に進みます。
- **Windows**　[ZIP をダウンロード](https://github.com/AnaldoChickDonald/SASAYAKI/releases/download/v0.13.3-beta/SASAYAKI-0.13.3b1-Windows-x64.zip)して展開し、SASAYAKI.exe を起動します。[起動手順](WINDOWS.md)

```sh
python -m pip install "https://github.com/AnaldoChickDonald/SASAYAKI/releases/download/v0.13.3-beta/sasayaki_audio-0.13.3b1-py3-none-any.whl#sha256=ebd286dd42bd9bd987155ed35accecb80f1c3555883ff33cb505b712d25b7af0"
```

音声合成エンジンは別途必要です。手元の WAV ファイルだけでも変換できます。

[設定の組み合わせ例](https://analdochickdonald.github.io/SASAYAKI/#settings)　 [利用ガイド](GUIDE.md)　 [対応エンジン](ENGINES.md)　 [最新版](https://github.com/AnaldoChickDonald/SASAYAKI/releases/tag/v0.13.3-beta)　 [フィードバック](https://github.com/AnaldoChickDonald/SASAYAKI/issues/new/choose)

コードは [MIT](LICENSE)、KU100 と加工デモは [CC BY-SA 3.0](NOTICES.md) です。

# SASAYAKI

**「囁いて」で、声が耳元へ。**　[English](README.en.md)

音声合成エンジンで作った日本語の声に、会話や台本の流れに合わせて左右の動きと距離感をつけます。音響処理は CPU で動き、LLM は不要です。

**[🎧 原音と聴き比べる（35秒）](https://analdochickdonald.github.io/SASAYAKI/)**　 [内緒話を聴く](https://analdochickdonald.github.io/SASAYAKI/#conversation-a)　 [左右の切り替えを聴く](https://analdochickdonald.github.io/SASAYAKI/#conversation-b)

## PCで使う

会話アプリの音声合成エンジンと連携して、返答を自動でバイノーラル化できます。手元の WAV ファイルにも声の動きや距離感を加えられます。

**[PC用の導入文をコピー](https://analdochickdonald.github.io/SASAYAKI/#setup)** して、PC を操作できる Muse 等の AI アシスタントに貼り付けてください。

<details>
<summary>自分で導入する（Python・API ／ Windows）</summary>

- **Python・API**　Python 3.10 以上の仮想環境で下のコマンドを実行し、[接続手順](GUIDE.md)に進みます。
- **Windows**　[ZIP をダウンロード](https://github.com/AnaldoChickDonald/SASAYAKI/releases/download/v0.13.5-beta/SASAYAKI-0.13.5b1-Windows-x64.zip)して展開し、SASAYAKI.exe を起動します。[起動手順](WINDOWS.md)

```sh
python -m pip install "https://github.com/AnaldoChickDonald/SASAYAKI/releases/download/v0.13.5-beta/sasayaki_audio-0.13.5b1-py3-none-any.whl#sha256=07ed9c4d3eaa49d5bd83f493d83fdaa781c5fac0d555190bc5ad702121905774"
```

音声合成には別途エンジンが必要です。既存の WAV だけでも変換できます。

</details>

## スマホで使う

**ASMR 通話は Muse 専用（試験版）**　「左耳で囁いて」「もう一回」「反対の耳で」。会話に合わせて声が耳元に近づいたり、左右に移動したりします。自分の PC を起動しておく必要はありません。

**[スマホ用の導入文をコピー](https://analdochickdonald.github.io/SASAYAKI/#muse-talk)** して、Muse のチャットに貼り付けてください。元の演技を保つなら **Standard**（標準）、耳元で囁くように演技も変えたいなら **Emotion** を選べます。

<details>
<summary>ここで Standard の導入文をコピーする</summary>

日本語の [muse-talk](https://github.com/nyosegawa/muse-talk) を使います。

```text
https://github.com/AnaldoChickDonald/SASAYAKI の最新の main を取得し、
skills/sasayaki-muse-talk/SKILL.md に従って、日本語の muse-talk に
SASAYAKI を Standard モード（--mode Standard）で導入してください。
既存なら声・人格・記憶を保って同じスペースを更新し、対象が曖昧なら確認してください。
新規なら付属サンプルで本人限定のスペースを作成してください。
Irodori で左右の定位と演技を確認し、スマホで開けるリンクと確認結果を教えてください。
```

</details>

iPhone 実機での通話は未検証です。 [連携手順と確認方法](https://github.com/AnaldoChickDonald/SASAYAKI/blob/main/skills/sasayaki-muse-talk/SKILL.md)

---

[設定の組み合わせ例](https://analdochickdonald.github.io/SASAYAKI/#settings)　 [利用ガイド](GUIDE.md)　 [対応エンジン](ENGINES.md)　 [最新版](https://github.com/AnaldoChickDonald/SASAYAKI/releases/tag/v0.13.5-beta)　 [フィードバック](https://github.com/AnaldoChickDonald/SASAYAKI/issues/new/choose)

**開発者**　アナルド・チクドナルド

コードは [MIT](LICENSE)、KU100 と加工デモは [CC BY-SA 3.0](NOTICES.md) です。

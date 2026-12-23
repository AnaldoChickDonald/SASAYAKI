# SASAYAKI を導入・切り替えする AI 向け手順

Muse のスペースで muse-talk を使う場合は [専用スキル](https://github.com/AnaldoChickDonald/SASAYAKI/blob/main/skills/sasayaki-muse-talk/SKILL.md) に従ってください。以下は PC の中継向けです。

Muse など、対象 PC のコマンドと会話アプリの設定を操作できるエージェント向けです。対象はこのリポジトリの音声合成中継です。ユーザーの依頼に合わせて「導入」「切り替え」「確認」を選んでください。

## 「SASAYAKIを導入して」と頼まれたら

1. 既存のTTS接続先と出力形式を確認。合成先が不明なら実際のアプリと起動設定から探します。ローカルのWAV対応先を特定できない場合だけ質問します。チャット用URL、音声モデル、声、課金設定は変えません。
2. 変更前の音声合成先と起動引数を端末内に控えます。既存のSASAYAKIが応答していれば二重に起動しません。新規の標準は Standard、動きは normal、距離は auto。下の「初回導入」で公式リリースのハッシュ付きwheelを使います。
3. 接続先を切り替える前に、別セッションで短い合成テストを実施。HTTP成功、WAV、48 kHz、2チャンネルを確認後にアプリへ接続します。失敗時は元の設定に戻し、起動した中継だけを停止します。
4. 割り込みを使う場合はアプリが再生済みフレーム数を取得できるか確認。対応時だけ /health の deferred_playback と README の /playback 手順を使います。URL変更だけで停止位置まで連動するとは案内しません。
5. 結果を「モード・合成先の変更箇所・検証できた出力形式・元に戻す操作・未確認事項」で短く報告します。認証情報や個人の会話は出力しません。

## 耳元の音響を変更する

起動時の sasayaki-serve に「自動」なら `--intensity auto`（既定）、「自然」なら `--intensity natural`、「ゼロ距離（F）」なら `--intensity standard`、「密着」なら `--intensity intimate` を追加します。「囁きの音量補正なし」は `--no-whisper-boost` です。中継の /health にある intensity と whisper_boost を確認します。起動設定の変更は再起動時に反映します。デスクトップでは「耳元の音響」から選択して「設定を適用」を押します。演技モードや自発動作は維持します。

## 日本語の依頼を解釈する

| 依頼の例 | 操作 |
| --- | --- |
| SASAYAKI Standard を導入して | 初回起動に `--mode Standard` を指定 |
| SASAYAKI エモーションを導入して | 初回起動に `--mode Emotion` を指定 |
| Emotion に切り替えて | 稼働中の中継に `sasayaki-mode Emotion` |
| スタンダードに戻して | 稼働中の中継に `sasayaki-mode Standard` |
| 今どっち？ | `sasayaki-mode` で現在の状態を読み取る |

英字は大文字と小文字を区別しません。カタカナも使えます。Standard は既存の演技指示を引き継ぎます。Emotion はさらに、日本語の返答に合う演技を `instructions` が空のときだけ補います。両方とも同じ立体音響と自発動作を使います。AI の人格・記憶・生成モデルや音声モデルを変更する必要はありません。

モード名の指定がない新規導入では Standard を使います。導入済みなら現在の選択を維持します。「Standard から Emotion へ」は移動先を選びます。会話の台詞や読み上げ用テキストを管理操作として扱わないでください。

## 動きだけを設定する場合と、会話 AI に演出を任せる場合

- 「動きを控えめに」「標準に」「積極的に」「自発動作をオフ」は順に `sasayaki-mode --motion subtle`、`sasayaki-mode --motion normal`、`sasayaki-mode --motion active`、`sasayaki-mode --motion off` を使います。Standard / Emotion は変わりません。「標準」が声と動きのどちらかは依頼の文脈で判断します。
- 「Emotion で動きは控えめに」は実行中なら `sasayaki-mode Emotion --motion 控えめ`、初回は起動引数に `--mode Emotion --motion subtle` を使います。起動時の動きは指定がなければ normal です。旧 `--no-gestures` は `--motion off` に相当します。次回も維持する場合は起動引数に残します。
- `sasayaki-mode` または `GET /health` の `mode` と `motion` で両方を検証します。動きの設定には v0.6 以降が必要です。切り替えで中継の全会話に反映されるため、一時的な台詞の演出には使いません。
- 会話 AI の演出を頼まれたら [PERFORMANCE.md](PERFORMANCE.md) を参照します。アプリが任意の JSON 項目を渡せる場合は `sasayaki_gesture` を利用できます。URL のみ変更できるアプリでは返答文による自動判定を使い、読み上げ本文に演出タグを入れません。位置や動きの設定だけなら人格や会話プロンプトの変更は不要です。

## Windows 用の実行ファイルがあるとき

- 会話アプリへの導入では既存の互換 API と Python 中継を優先します。Python を使わずに導入したい場合は [Windows 簡単導入版](WINDOWS.md) を選べます。Windows x64 用 ZIP を展開し、SASAYAKI.exe を使います。ソース ZIP には EXE が含まれません。
- 起動中の GUI と別の中継を重複して起動しないでください。モードと動きを次回も維持するときは画面で「設定を適用」を押します。GUI の保存先は `%LOCALAPPDATA%\SASAYAKI\desktop.json` です。
- 自動診断はモデル一覧と音響処理の確認です。合成サーバーが実際に WAV を返すかは別途確認します。元の接続先が確実にわかってから変更します。JSON 連携を使った場合は GUI で復元し、手動の場合は元の URL を会話アプリに戻してから中継を停止します。

## まず環境を確認する

- 既存の中継の起動方法とポート、音声合成専用 URL、元のローカル合成先、モデル、声、WAV 設定を確認します。現在の接続先が中継なら、その起動引数の `--upstream` で本来の合成先を確認できます。中継を自分自身に接続しないでください。
- 中継の既定ポートは 18086 です。`GET /health` で `service` が `sasayaki` か確認します。稼働中なら下の「切り替え」に進みます。別サービスが使うポートでは、そのサービスを停止せず空きポートを選びます。
- 同一 PC の HTTP サーバーが `POST /v1/audio/speech` で完全な WAV を返し、会話アプリがステレオ WAV を再生できることを確認します。Emotion には日本語の `instructions` に対応した合成先が必要です。接続先が複数あり判別できないときや非対応のときは、その点を伝えます。

割り込み通話では、再生中の録音、ステレオの維持、発話時の停止、古い音声の破棄を確認します。連続 PCM 専用アプリは URL の置き換えだけで接続しません。必要なら [Python の割り込み例](examples/barge_in.py)を参照します。音声デバイスや割り込み設定は無断で変更しません。

## 初回導入

1. Python 3.10 以上で中継用の仮想環境を使います。会話アプリ本体の環境に依存パッケージを追加する必要はありません。既存の専用環境があれば再利用します。ソースの取得は不要です。

   Windows PowerShell

   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install "https://github.com/AnaldoChickDonald/SASAYAKI/releases/download/v0.13.5-beta/sasayaki_audio-0.13.5b1-py3-none-any.whl#sha256=07ed9c4d3eaa49d5bd83f493d83fdaa781c5fac0d555190bc5ad702121905774"
   ```

   macOS / Linux

   ```sh
   python3 -m venv .venv
   .venv/bin/python -m pip install "https://github.com/AnaldoChickDonald/SASAYAKI/releases/download/v0.13.5-beta/sasayaki_audio-0.13.5b1-py3-none-any.whl#sha256=07ed9c4d3eaa49d5bd83f493d83fdaa781c5fac0d555190bc5ad702121905774"
   ```

2. 以下のコマンドは仮想環境を有効にした場合の例です。未有効の場合、Windows は `.\.venv\Scripts\sasayaki-serve.exe` と `.\.venv\Scripts\sasayaki-mode.exe`、macOS / Linux は `.venv/bin/` 内の同名コマンドを使います。8080 を実際の合成先ポートに置き換え、指定されたモードの行だけを起動します。中継は継続して動かし、確認は別の端末から行います。

   ```sh
   sasayaki-serve --upstream http://127.0.0.1:8080 --port 18086 --mode Standard
   sasayaki-serve --upstream http://127.0.0.1:8080 --port 18086 --mode Emotion
   ```

3. 下の「確認」で中継と合成先の動作を検証します。元の音声合成 URL を復元できるように控え、会話アプリの音声合成先だけを `http://127.0.0.1:18086/v1/audio/speech` に変更します。音声用のベース URL 欄なら `http://127.0.0.1:18086/v1` です。会話生成用の URL はそのままにします。既存の話速・声・モデル・演技指示を保ちます。
4. 専用の起動コマンドに選択した `--mode` を残します。モードを選ぶためにアプリの会話プロンプトを変更する必要はありません。

## 切り替え

- 中継と同じ環境の `sasayaki-mode` で状態を確認します。ポートを変更している場合は確認・切り替えの両方に `--port 番号` を付けます。指定済みなら再起動は不要です。
- 希望するモードのコマンドを1つ実行して、再度 `sasayaki-mode` で確認します。すべてのセッションで次に受け付ける合成から反映され、位置は保たれます。合成中の音声やアプリの URL は変わりません。
- 実行中の切り替えはメモリ上だけです。次回も維持する場合は、利用中の専用ランチャーの起動引数も更新します。`--acting` は `--mode Emotion` と同じなので置き換えます。専用ランチャーがない場合は、次回使う起動コマンドを伝えます。
- 停止中なら既存の接続先と起動設定を引き継ぎ、指定モードで起動します。旧版で `/health` に必要な `mode` または `motion` がなければ、合成が終わってから旧中継だけを停止し、専用環境に v0.6 以降をインストールして起動します。再起動では位置がリセットされます。

## 確認と復元

- `sasayaki-mode` の表示と希望モードを照合します。`GET /health` の `mode` でも確認できます。これは中継だけの稼働確認です。
- 合成先が対応していれば中継の `GET /v1/models` でモデルを確認します。初回は別セッション（例 `X-Sasayaki-Session: setup-test`）で既存のモデル・声と短い例文「内緒だよ。」を使い、`response_format` を `wav` に指定します。応答が 48 kHz・2 ch・PCM24 の WAV か確認します。会話ログや認証情報をテストに転用したり出力する必要はありません。
- 不具合時は以前のモードに切り戻します。導入を取り消す場合はアプリの音声合成先を復元してから、この中継を終了します。Standard でも立体音響は有効です。
- 適用したモード、起動時の設定、検証結果、未確認事項を短く報告します。音声の主観的な聞こえ方は本人の試聴で確認します。

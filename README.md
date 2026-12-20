# SASAYAKI

**「反対の耳で話して」が、ひとつ前の声の位置で変わる。**

[English](README.en.md) · [試聴用 WAV](demo/) · [Python で会話に組み込む](#会話に組み込む) · [MIT License](LICENSE)

SASAYAKI は、音声をヘッドホン向けのステレオに変換する Python ライブラリとコマンドラインツールです。Irodori などで合成した台詞や、自分で録音した声をそのまま使えます。変換はローカルで完結し、GPU や音声モデルは不要です。

会話アプリでは、利用者の指示文と合成済みの返答を `Scene` に渡します。「少し離れて」なら左右を保ったまま距離を取り、「続きは？」ならその場から話し続けます。音声認識や会話生成の仕組みは自由に選べます。

## Irodori と聴き比べる

ZIP を展開し、[demo/voices/index.html](demo/voices/index.html) をブラウザーで開いてください。イヤホンを両耳に着け、まずは「内緒話」で **3つを順に聴く** を押します。次に「喜び」で、位置を固定したときの演技を聴き比べてみてください。

- Irodori 原音はモノラル。Standard は同じ WAV に立体音響を適用しています。
- Emotion は同じ合成声・台詞で演技を自動補完し、再合成して立体化しています。
- 声の違いに集中するなら「Standard → Emotion」で2本だけを続けて再生できます。Emotion は「えへへ」の照れ笑い、「ふわぁ」のあくびや弾んだ喜びなど、台詞に合うときに演技を強めます。普段の挨拶は控えめに保ちます。
- 「照れ」「眠気」では正面で引く・寄る動きが分かります。4場面とも動きは「積極的」です。

[比較条件・音声のクレジット](demo/voices/README.md) ・ `python examples/pack_voice_demo.py` で dist に単独 HTML、音量をそろえた連続 WAV、配布用 ZIP を生成できます。WAV を共有する際はクレジットも添えてください。

## Windows でかんたんに始める

Windows x64 用の **SASAYAKI-0.8.1-Windows-x64.zip** を入手済みの方は、すべて展開して **SASAYAKI.exe** を開きます。Python やコマンド操作は不要です。GitHub のソース ZIP には実行ファイルは含まれません。

1. 同じ PC で Irodori を起動します。SASAYAKI の上の欄が今の音声合成先と同じか確認し、「診断して開始」を押します。迷ったら Standard と「標準」で始めます。
2. 「URL をコピー」で会話アプリの音声合成先に貼り付けます。対応する設定ファイルなら「設定 JSON で連携」も選べます。
3. 次回は音声サーバーを起動し、SASAYAKI.exe を開きます。中継中は画面を開いたまま使います。

**元に戻すには**「元の接続先に戻す」を選びます。JSON 連携は確認後に元の URL に戻します。手動で接続した場合はコピーされた元の URL を貼り付けてから停止します。終了だけでは接続先は変わりません。

[Windows の使い方と復元手順](WINDOWS.md) · [AI に導入を頼む](AGENTS.md)

<details>
<summary>ソースから Windows 版を作成する場合</summary>

リポジトリ直下で Windows x64 の Python と Tk を使います。開発用にはインストール後の `sasayaki-desktop` でも起動できます。

```powershell
python -m venv .venv-pack
.\.venv-pack\Scripts\python.exe -m pip install pyinstaller numpy soundfile soxr
.\.venv-pack\Scripts\python.exe tools/build_windows.py
```

実行ファイルの自己診断後に dist 内に ZIP を作成します。以前の同名 ZIP は先に別の場所に保管します。配布前に [依存先の条件と同梱物](NOTICES.md) を確認してください。

</details>

## 試聴と演技の確認

開始後、左耳・右耳・内緒話を選び「試聴」を押します。Windows の既定の出力で小さめに再生します。初回はイヤホンの音量を下げてください。「停止」で再生を止められます。試聴は先頭モデルの既定の声を使います。会話アプリ独自の話者指定は反映されません。毎回正面から始まり、会話の位置や感情は変えません。合成中は中継が順番待ちになるため、通話前の確認がおすすめです。

「直近の合成指示」は試聴を含む最後の成功時に送った指示です。会話アプリが演技を指定した場合はそちらを優先します。実際の声の変化は音声モデルにより異なります。

音声合成の中継では左右のバランスを保ち、耳元で最大約2.2 dB音量を抑えます。Emotion では声をひそめる指示を送った接近時に、台詞の間と音量の低下から耳元に着く時刻を推定します。判別できない場合は通常の移動時間を使います。照れや喜びなどは30秒以内の次の短い相づちに限り、弱めの演技で引き継ぎます。合成の追加呼び出しはありません。

### 音声チェック（0.8.1）

Standard と Emotion の中継・試聴、Python の binaural_tts で自動的に働きます。合成は1回のままです。元のファイルや音声の長さ、左右のバランスは変えません。

- 端の約15ミリ秒以内に孤立した短い音があり、十分な無音で本編と分かれている場合に抑えます。発話が端まで続くときは冒頭最大3ミリ秒、語尾最大15ミリ秒をフェードします。欠けた音節は復元できません。長い余計な発話は誤って台詞を消さないよう残します。
- 120ミリ秒区間の音量が高いときは、台詞全体を左右同じ倍率で最大3 dB下げます。小さな声は持ち上げません。耳元の距離に合わせた従来の減衰とは別に働きます。
- Emotion が自動で囁きを指示したときだけ、音の周期性、強さ、強弱から「囁きの特徴あり」「声の響きが強め」「囁き判定保留」を表示します。接近時は発声区間の最後の約3分の1を調べます。音響的な目安で、声の自然さや発音の正しさは判定できません。自動再合成は行いません。
- 直近の成功時の結果は GET /health の quality または Python の scene.last_quality でも確認できます。head と tail は clean / fade / isolated、whisper は off / breathy / voiced / uncertain、gain_db は今回の音量補正量です。初回合成前は null です。

## Muse などの AI に頼む

PC を操作できる AI に、初回はこのリポジトリの URL または展開したフォルダと、次のどちらかを伝えてください。手順は [AI 向け導入ガイド](AGENTS.md) にあります。

| モード | そのまま使える依頼文 | 声の演技 |
| --- | --- | --- |
| **Standard**（スタンダード） | SASAYAKI Standard を導入して。 | 今の話し方とアプリの演技指示を保ちます。 |
| **Emotion**（エモーション） | SASAYAKI Emotion を導入して。 | 演技指示が空のとき、日本語の返答に合う演技を Irodori に伝えます。 |

どちらもバイノーラル化し、内緒話で耳元に寄ります。迷ったら Standard から試してください。Emotion には `instructions` に対応した音声合成サーバーが必要です。

導入後は同じ AI に **「Emotion に切り替えて」**、**「スタンダードに戻して」** と頼めます。AI が下記コマンドを実行する仕組みです。読み上げる台詞にモード名が含まれても設定は変わりません。

### 近づくときの囁き

Emotion は、合成前に声の移動先を予測します。耳元へ移る長めの台詞は話し声から徐々に囁きに、短い返事や耳元での続きは小声に寄せます。正面で軽く身を寄せるときは、他の演技がなければ息まじりの柔らかい声を選びます。試聴ページの「内緒話」で最後の「君の分も取ってあるんだ」を比べてください。

内緒話は返答だけで判定できます。「左耳に来て」「普通の声で」「また囁いて」など聞き手の指定を使うには、アプリが `sasayaki_request` を渡す必要があります。普通の声を指定すると、その会話で再び囁きを希望するまで自動の囁きを止めます。位置指定と声の指定は別々に働きます。

既存の演技指示がある場合はそれを優先します。追加の合成はありません。移動のタイミングは合成後に決まるため、囁きの開始と到着は厳密には同期しません。声や台詞により効果は変わります。

### 動きの積極性を選ぶ

Standard と Emotion のどちらでも同じ設定を使えます。AI には「Emotion で動きは控えめに」「声の設定はそのままで、動きだけ積極的に」と頼めます。返答ごとの演出には [会話 AI 向け演出ガイド](PERFORMANCE.md) の短い指示文と連続した会話例を使ってください。

| 動き | 実行中の切り替え | 正面で寄る・引く幅の設定値 | 再び小さく動くまでに空ける返答数 |
| --- | --- | --- | --- |
| 控えめ | `sasayaki-mode --motion subtle` | 標準の60% | 4回 |
| 標準（既定） | `sasayaki-mode --motion normal` | 100% | 2回 |
| 積極的 | `sasayaki-mode --motion active` | 140% | 1回 |
| オフ | `sasayaki-mode --motion off` | 自発動作なし | — |

幅は音響処理のパラメーターです。実際に感じる距離には個人差があります。動くきっかけがなければ間隔が過ぎても動きません。内緒話はオフ以外で同じ耳元に寄ります。どの設定でも聞き手の位置指定を優先します。

起動例は `sasayaki-serve --upstream http://127.0.0.1:8080 --mode Emotion --motion subtle` です。起動中は `sasayaki-mode --motion 控えめ` など、日本語でも切り替えられます。状態確認は `sasayaki-mode` です。次回も使うには起動コマンドに `--motion` を残します。`--no-gestures` は `--motion off` と同じです。

## まずは8秒、聴き比べる

イヤホンかヘッドホンを着けて、低めの音量からお試しください。左右の違いを確かめるには、端末側のモノラル再生をオフにします。

| 試聴音 | 聴きどころ |
| --- | --- |
| [01 原音](demo/source.wav) | 中央で鳴るチャイムと風の音。録音を使わずに生成しました。 |
| [02 正面を通る](demo/front.wav) | 右耳から顔の前を通り、左耳に届きます。 |
| [03 背後を回る](demo/back.wav) | 同じ右耳から背中側を通り、左耳に届きます。 |

**ヘッドホンで比較するには** リポジトリの ZIP を展開して [demo/index.html](demo/index.html) をブラウザーで開きます。インストール不要で、再生位置を保ったまま音源を切り替えられます。経路の違いが出やすいのは **3.25秒付近** です。GitHub のファイル画面では HTML のソースが表示されます。

## 会話アプリの接続先だけを変える

同じ PC で稼働する speech.cpp ＋ Irodori など、OpenAI 互換の `POST /v1/audio/speech` が WAV を返す環境で使えます。アプリ側には音声合成の URL を変更でき、ステレオ WAV をそのまま再生できる機能が必要です。音声合成エンジンと音声モデルは別途用意します。

1. 下の手順で SASAYAKI をインストールします。今までの音声サーバーはそのまま起動します。
2. 次のコマンドの 8080 を使用中の音声サーバーのポートに置き換えます。Windows の場合はリポジトリのフォルダで実行します。

```powershell
.\.venv\Scripts\sasayaki-serve.exe --upstream http://127.0.0.1:8080 --mode Standard
```

仮想環境を有効にした場合は `sasayaki-serve --upstream http://127.0.0.1:8080` でも起動できます。停止は Ctrl+C です。

3. 音声合成用の接続先だけを変更します。モデル、声、読み上げ速度、指示文は引き継がれます。

| アプリが求める URL | 設定例 |
| --- | --- |
| 音声合成の完全な URL | `http://127.0.0.1:18086/v1/audio/speech` |
| API のベース URL | `http://127.0.0.1:18086/v1` |
| ホストとポートのみ | `http://127.0.0.1:18086` |

既定は正面です。右耳から始める場合は起動時に `--position right-ear` を付けます。ポートの変更は `--port 18086`、感情に応じた動きの停止は `--no-gestures` です。元に戻すには先にアプリの URL を元に戻してから中継を終了します。

### モードの指定と切り替え

起動時は `--mode Standard`（既定）または `--mode Emotion` を指定します。従来の `--acting` は `--mode Emotion` と同じです。両方を同時には指定できません。

```sh
sasayaki-serve --upstream http://127.0.0.1:8080 --mode Emotion
```

**動作中は別の端末で、目的に合うコマンドを1つ実行します。** Windows で仮想環境を有効にしていない場合は `sasayaki-mode` を `.\.venv\Scripts\sasayaki-mode.exe` に置き換えます。

| 操作 | コマンド |
| --- | --- |
| 現在のモードを確認 | `sasayaki-mode` |
| 演技を自動補完 | `sasayaki-mode Emotion` |
| 自動補完を止める | `sasayaki-mode Standard` |

英字の大小、スタンダード、エモーションに対応します。中継のポートを変更した場合は `--port 番号` を付けます。切り替えはこの中継の全会話に適用されます。音声の位置と接続先 URL を保ち、次に受け付けるリクエストから反映します。再起動すると起動時の指定に戻るため、次回も維持するには起動コマンドの `--mode` も変更します。

どちらのモードでも「内緒だよ」「ここだけの話」などで正面から耳元に寄ります。Emotion では、内緒話・照れ・喜び・眠気・気遣い・真剣な話に合わせて、返答文から短い指示を1つ選び、合成リクエストに添えます。追加の LLM 呼び出しはありません。アプリが空でない `instructions` を指定した場合はそのまま優先します。判定できない台詞や引用、疑問、否定表現では指示を控えます。日本語の定型表現による判定のため、誤判定することもあります。

**どこまで自動になるか**　返答文だけでバイノーラル化と正面での自発動作が働きます。聞き手の発言は通常の TTS リクエストに含まれません。「左耳に来て」などに反応させるには JSON に `"sasayaki_request": "左耳に来て"` を追加します。この項目は合成サーバーには送りません。同じ会話の状態を維持するには任意のヘッダー `X-Sasayaki-Session` に同一の識別子を指定します。未指定の場合は全リクエストが同じ会話になります。最近の64会話までメモリに保持し、終了でリセットします。処理成功時に位置が確定します。

**対応範囲**　PC 内の HTTP 専用です。Origin を送信するブラウザーや別端末からの直接接続、ストリーミング、MP3、PCM 生データには未対応です。JSON は最大1 MiB、上流 WAV は最大32 MiB。出力は48 kHz ステレオ PCM24。応答を一つずつ処理するので、短い断片ごとに呼ぶとそのたびに1返答として扱われます。Authorization は指定したローカル音声サーバーに転送します。中継は会話本文や音声をファイルに記録しません。

`GET /health` は中継の起動確認と現在のモード・動きの確認、`GET /v1/models` は上流の確認に使えます。応答の `Server-Timing` は上流の応答取得と WAV 変換をミリ秒で示します。

## 最初の WAV を作る

Python 3.10 以上を用意し、展開したフォルダで実行します。仮想環境を使い、同梱の原音を左耳に配置してみましょう。

**Windows / PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install .
.\.venv\Scripts\sasayaki.exe demo/source.wav left.wav --position left-ear
```

**macOS / Linux**

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
sasayaki demo/source.wav left.wav --position left-ear
```

デスクトップの環境によっては libsndfile が別途必要です。コマンドの一覧は `python -m sasayaki --help` で確認できます。以下の例は仮想環境を有効にして実行します。Windows で有効化を省く場合は `sasayaki` と `python` を上記の実行ファイルのパスに置き換えてください。

### 正面から近づく、背後を回る

```sh
sasayaki demo/source.wav approach.wav --position front --to right-ear
sasayaki demo/source.wav cross.wav --position right-ear --to left-ear --via back --seconds 6.5
```

| 位置 | 指定値 |
| --- | --- |
| 正面、正面の近く、正面の遠く、背後 | `front` · `near` · `far` · `back` |
| 左右の耳元 | `left-ear` · `right-ear` |
| 左右の近く | `left-close` · `right-close` |
| 少し離れて横に立つ | `left-side` · `right-side` |

- `--position` は開始位置です。省略時は正面で、`--to` がなければ同じ位置に留まります。
- 左右を横切る経路は `--via front` または `--via back` で選びます。既定は正面です。
- `--seconds` は音声の長さ以内で指定します。省略時は末尾の無音を考慮し、最後のひと言に余裕を残して到着します。自動設定の上限は12.2秒です。
- 入力は 8〜192 kHz のモノラルまたはステレオ WAV。左右を平均して一つの音源にするため、逆相の成分は消えます。声だけのモノラルがおすすめです。
- 出力は **48 kHz / 24 bit PCM / ステレオ**。既存ファイルは上書きしません。長い WAV は一時ディスクを使って分割処理します。出力は 4 GiB 未満です。

## 会話に組み込む

### 合成関数を一度包む

Irodori 等の既存の同期関数が WAV バイト列か `(音声配列, サンプルレート)` を返す場合、会話の開始時に一度だけ次のように設定します。

```python
from sasayaki import binaural_tts

speak = binaural_tts(synthesize)  # Standard。Emotion は acting=True を指定
first = speak("ここだけの話だよ。")
second = speak("うん、聞いてるよ。", request="左耳に来て")
```

返答文だけが合成関数に渡ります。省略可能な request は位置判定用です。WAV 入力は WAV バイト列、配列入力（正規化浮動小数点または int16）は float32 配列とサンプルレートの組で返ります。再生先は48 kHz・2チャンネルに設定します。生成成功時に状態が進むため、再生中断に対応する場合は下の Scene を使います。

Python からは `speak = binaural_tts(synthesize, acting=True)` で Emotion を有効にします。合成関数が `instructions` キーワードを受け取れる場合に使ってください。次のサンプルでも末尾に `--mode Emotion` を付けられます。

[既存の Irodori サーバーで試す例](examples/irodori.py) は /v1/audio/speech 互換の WAV 応答用です。URL・モデル・声は利用中の値に合わせてください。合成サーバーは別途起動します。

```sh
python examples/irodori.py --url http://127.0.0.1:8080/v1/audio/speech --model MODEL --voice VOICE --folder turns --turn "どうしたの" "内緒だよ。" --turn "左耳に来て" "うん。"
```

### 自発的な動き

`scene.render(x, sr, request=聞き手の指示, reply=返答文)` でも利用できます。正面で内緒話を検出すると、直近の側の耳元に通常は最長1.05秒で移動します。Emotion の接近時は、間のあとに声が弱くなる位置を推定できると、その時刻に合わせます。最初は左耳です。右耳を優先する場合は `--secret-side right` または `Scene(secret_side="right")` を使います。0.45秒未満の発話は接近を省き、短い発話では移動時間を発話長の65%までに収めます。台詞の間は耳元に留まり、内緒話が続く限り同じ側に留まります。自発的に寄ったときだけ次の通常の返答で正面へ戻ります。指定した耳や離れた位置を勝手に変えることはありません。

照れ・笑いでは少し引き、眠気などでは少し寄ります。これらの小さな動きは0.9秒以上の返答が対象で、最大2.6秒で元に戻り、標準ではその後2返答は控えます。明示した位置、引用、疑問文などでは抑制します。「動かないで」で停止し「動いていい」で再開します。`Scene(gestures=False)` で無効化できます。音声だけから感情は推定しません。

### 発話ごとに制御する

会話ごとに一つの `Scene` を作り、音声合成エンジンが出力した発話を一つずつ渡します。位置を変える指示がなければ、次の台詞も同じ場所から聞こえます。

```python
import soundfile as sf
from sasayaki import RATE, Scene

scene = Scene()
x, sr = sf.read("demo/source.wav", dtype="float32")  # 実際には合成済みの台詞
first = scene.render(x, sr, request="左耳に来て")
second = scene.render(x, sr, request="続きを聞かせて")
third = scene.render(x, sr, request="背後を回って右耳に来て")
assert scene.position == "right-ear"
sf.write("third.wav", third, RATE, subtype="PCM_24")
```

[3つの発話を書き出すサンプル](examples/conversation.py) は、新しい出力フォルダを指定して実行できます。

```sh
python examples/conversation.py turns --turn "左耳に来て" demo/source.wav --turn "続きを聞かせて" demo/source.wav --turn "背後を回って右耳に来て" demo/source.wav
```

- 配列の入力は −1〜1 の浮動小数点、出力は形状 `(frames, 2)` の float32 です。
- `request` は日本語の限られた表現をルールで判定します。左右の指定がない耳元への移動は直近の側を使い、初回は右になります。アプリで行き先を決める場合は `to` と `via` を使えます。
- 再生中断に備えるには `scene.render(x, sr, request=request, reply=text, commit=False)` で作成し、再生成功後に `scene.commit()` を呼びます。次のプレビューで前の未確定状態は破棄されます。
- 発話単位の音響処理に対応しています。会話生成、音声合成、通話接続、短いパケットのリアルタイム処理は含みません。

### 同じ指示を左右から試す

[比較用サンプル](examples/compare_turns.py) を `python examples/compare_turns.py` で実行すると、`turns-comparison/` に各11秒の WAV が2本できます。開始位置だけを変え、同じチャイムを5つの返答に見立てます。下の時刻は各返答の開始、表の位置はその返答の到着先です。

| 開始 | 指示文 | 左耳スタート | 右耳スタート |
| --- | --- | --- | --- |
| 0.00秒 | 続きを聞かせて | 左耳 | 右耳 |
| 2.25秒 | 少し離れて | 左に立つ | 右に立つ |
| 4.50秒 | もう少し近づいて | 左の近く | 右の近く |
| 6.75秒 | 背後を回って反対の耳元で話して | 右耳 | 左耳 |
| 9.00秒 | 続きを聞かせて | 右耳のまま | 左耳のまま |

## 音響と制約

標準で TH Köln の KU100 実測データ（25 cm・水平360方向）を使い、距離や反射を計算で補います。従来の近似モデルは `hrir="synthetic"` または `--hrir synthetic` で選べます。ピッチと話速は操作しません。前後や距離の感じ方は耳の形や再生環境によって変わります。

任意で `--hrir table.npy` または `Scene(hrir="table.npy")` に信頼できる外部の頭部インパルス応答を指定できます。48 kHz、浮動小数点、形状 `(360, 2, 128)`、チャンネル順は左・右、0度が正面、90度が左、270度が右、基準遅延25サンプルです。SOFA の直接入力には対応していません。

## テストとデモの再生成

```sh
python -m unittest discover -s tests -v
python examples/demo.py
```

試聴ページと同梱 WAV を一つにまとめる場合は、標準ライブラリだけで動く `python examples/pack_demo.py` を実行します。生成した `dist/SASAYAKI-demo.html` は単体で開けます。

デモの出力先は `demo-generated/` です。既存の WAV は上書きしません。

## ライセンス

コードは [MIT](LICENSE)、KU100 と加工デモは [CC BY-SA 3.0](NOTICES.md) · [依存ライブラリと素材の扱い](NOTICES.md)

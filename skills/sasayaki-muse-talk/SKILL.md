---
name: sasayaki-muse-talk
description: Museの日本語版muse-talkにSASAYAKIを導入し、Irodori音声を立体化する。新規・既存スペースへの導入、Standard と Emotion の切り替え、連携の診断・解除に対応。iPhoneでのイヤホン試聴、左右の切り替え、ASMR通話を頼まれたときに使う。
---

# Museで話す声を耳元へ

Museのスペースを作成できるエージェント向け。作業場所はMuseのLinux VM。PCの常駐サーバー、公開トンネル、APIキーは不要。日本語のirodori-cpuが対象。声のモデル、人物設定、記憶はどちらのモードでも維持する。

- **Standard（初期設定）** は元の演技指示で合成した声に距離と動きを付ける。既存の囁きタグや styleByEmotion の囁き指定を位置の手掛かりにする。キスを含む発話ではタグによる接近を控える。
- **Emotion（希望時）** は合成前に耳元への移動を予測し、Irodoriの演技指示に囁きを加える。「眠そうに」など元の指定があれば併記する。一息の台詞は冒頭から、区切りのある長めの台詞は近づくにつれて囁くよう促す。正面に戻れば耳元の指示を外す。実際の声色や変化のタイミングは声と台詞によって異なる。

## Museに送る依頼文

> https://github.com/AnaldoChickDonald/SASAYAKI を ~/SASAYAKI に取得し、skills/sasayaki-muse-talk/SKILL.md に従って日本語のmuse-talkとSASAYAKIを一緒に導入して。付属サンプルで本人用の新しいスペースを作り、iPhoneで試せるように左右の音声を確認してリンクを教えて。

耳元で声色も変えたい場合は「Emotionで、耳元に近づいたら囁き声にして」を依頼文に加える。既存のスペースなら次のように頼める。

> SASAYAKI の main を最新にして、skills/sasayaki-muse-talk/SKILL.md に従って今の日本語の muse-talk を Emotion に切り替えて。声とキャラクターはそのままで、同じスペースで確認して。

## 最初の確認

- スキルの更新時は取得元が上記の公式リポジトリで、main に未反映の作業がないことを確認してから `git -C "$HOME/SASAYAKI" pull --ff-only`。既存の編集は上書きしない。

- 新規なら、スペース名・既存の同名スペースの有無を確認。指定がない試聴では日本語の付属サンプルを提案する。人物や声の新規生成は希望されたときだけ。
- 既存なら対象を特定し、同意なく別のスペースを変更しない。診断・解除なら下の該当項目へ進む。
- 新規の初回は、上流の確認手順に合わせて、モデル（未導入なら約1.7 GB）、音声認識、SASAYAKI用Python依存関係、スペースの作成・本人向け反映と試験発話をまとめて説明し、必要な承認を一度に得る。一般公開や他人との共有はしない。

## セットアップ

1. [muse-talk](https://github.com/nyosegawa/muse-talk) の `skills/muse-talk/SKILL.md` と必要な references を読む。検証したリビジョンは `d94ebbfad83c415b0c47af8d5764ecb4513d7f65`。新規の例は次の通り。既存の作業ツリーは上書きしない。

```sh
test -d "$HOME/muse-talk/.git" || git clone --depth 1 https://github.com/nyosegawa/muse-talk.git "$HOME/muse-talk"
git -C "$HOME/muse-talk" log -1 --format=%H
```

2. 新規では上流の手順に沿って日本語のスペースを構築する。サンプルなら付属の顔と voice.gguf を使う。irodori-tts-v5-mf と fast-24k を準備し、予備のchibi-ttsも残す。スペースはMuseの作成ツールで用意する。テンプレートだけでは動かない。次の組み込みを、テンプレートをコピーした後、最終ビルドの前に実行する。既存ならコピーを省略し、まず現状を確認する。
3. 最新の main 一式を使う。スキルと同じリポジトリの `sasayaki/live_tags.py` が必要。Python 3.10以上と pip または uv が必要。下の S は実際のスペースの絶対パスに置き換え、K は**このスキルを取得した場所**に合わせる。character.json の install.spaceDir と install.repoDir を照合する。操作対象はスペースの server/src/talk.ts のみ。VM内の専用ディレクトリに依存ライブラリ、変更前のファイル、スペース専用の音声スクリプトを置く。共有のmuse-talk本体は書き換えない。

```sh
K="$HOME/SASAYAKI/skills/sasayaki-muse-talk"
S="$HOME/workspace/ts-spaces/muse-talk"
# 次のうち、依頼に合う1行だけ実行
python3 "$K/scripts/setup_space.py" install --space "$S"                  # 初回はStandard、更新時は前回の設定
python3 "$K/scripts/setup_space.py" install --space "$S" --mode Emotion  # 囁きの演技を追加
python3 "$K/scripts/setup_space.py" install --space "$S" --mode Standard # 元の演技に戻す
```

モードの切り替えは同じスペースで行い、旧版からの更新時も手順4で再ビルドする。動きの初期設定は Natural。希望があれば install に `--character Intimate` などを指定する。ほかに Natural、Shy、Gentle、Cheerful が使える。既存の連携で無指定なら設定を保持する。ハッシュ付きの公式wheelを隔離した場所に導入し、合成テスト信号で左右を検査する。エラーを無視しない。上流の音声スクリプトが非対応なら無理に適用せず、検証済みリビジョンの別コピーで新規に試すか、互換性を確認する。既存スペースを巻き戻さない。

4. 上流の手順でビルドし、本人のスペースに反映する。別のスペースが使用中の共通音声サーバーの音声を切り替える場合は、そちらの通話が終わるまで待つ。通常の起動準備は上流のまま行う。

```sh
python3 "$HOME/muse-talk/scripts/speak-reply.py" --config "$S/server/src/character.json" --setup
python3 "$K/scripts/setup_space.py" check --space "$S"
```

5. スペースの talk アクションに `{"text":"左耳で囁いて"}` を渡す。getTurn の返答だけで成功にせず、最大1分待って実際のターン番号で次を確認する。続いて「反対の耳でお願い」を試す。テストは会話履歴に残る。番号は固定しない。

```sh
python3 "$K/scripts/setup_space.py" check --space "$S" --turn "$TURN_ID"
```

check の mode が希望どおりで、全行が 2 ch、48000 Hz、無音でないことを確認する。L-R は有声音後半の左右の音量差。左耳を指定してプラス、反対に移った後はマイナスになるか確認。タスクが出力した files[] で stereo、start、end、mode、delivery も見られれば確認する。delivery は合成時に依頼した演技。original は元の指示、whisper は囁き、approach は途中からの囁き、emotion はその他の演技、fallback は元の指示への復帰を示す。prepareMs は演技判定、spatialMs は合成後の追加処理。声色は実際に聴いて確認する。音声や会話を外部の診断サービスに送らない。

## iPhoneで試す

スペースへのリンクを本人に渡す。PCでの成功とiPhoneでの実聴結果を分ける。

1. iPhoneのMuseアプリで開く。イヤホンを小音量にして、まずマイクをオフにしたまま文字で「左耳で囁いて」→「もう一回」→「反対の耳でお願い」→「正面に戻って」と送る。左右の差と同じ耳での繰り返しを確認する。
2. 本人がマイクを許可し、日本語の認識モデルの準備後に同じ順で発話。認識文・左右差・音切れを確認する。マイク使用中だけ中央に寄る場合は、マイクを止めた文字入力時と比較。可能なら有線ステレオイヤホンでも試す。端末側の設定変更は本人に任せる。
3. 自動演出は「みんなには内緒だよ、って言ってみて」で試せる。判定には実際の返答文を使う。Emotionでは「左耳でおやすみって囁いて」→「普通の声に戻して」→「もう一回」も試す。「囁かないで」でもその位置で追加の囁きを止められる。再開は「囁いて」。

## 診断と解除

- 追加の演技指示でIrodoriが400または422を返した場合は、元の指示で1回再試行する。予備のchibi-ttsはモノラルでEmotionの対象外。準備中や生成が間に合わないときはIrodoriの準備完了後に新しいターンで再確認。WAVがあるだけでは実際の再生経路は断定できない。生成そのものの失敗時は上流の予備動作に従う。立体化だけ失敗した場合は元の音声を保存する。
- 1文ずつ処理し、生成位置の記録はスペース単位で最新1件のみ。連続するターンIDかつ45秒以内なら前回生成した位置を引き継ぐ。再生中断・予備音声への切替を端末から通知する機能はない。位置がずれたときは「正面に戻って」。再起動でPython環境が変わった場合は同じ install で再検査する。
- 解除時や今回の変更でビルドに失敗した場合は下記を実行し、再ビルド・反映後に元の音声を確認。別の編集を検知したら上書きせず差分を確認する。上流を更新する前にも解除する。解除後もバックアップと依存ファイルはVM内に残る。

```sh
python3 "$K/scripts/setup_space.py" restore --space "$S"
```

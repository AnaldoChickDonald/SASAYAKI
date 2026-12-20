# SASAYAKI • 声の聴き比べ

index.html を開き、イヤホンで小さめの音量からお試しください。外部通信やインストールなしで再生できます。クレジットの外部リンクを開く場合は通信します。

各場面は Irodori 原音 → Standard → Emotion の順で比較できます。原音はモノラル、処理後はステレオです。原音と Standard を再生途中で切り替えると同じ時間位置を保ちます。Emotion は話す間が変わるため冒頭から再生します。

| 場面 | シード | 注目するところ |
| --- | --- | --- |
| 01 内緒話 | 2701 | 正面から左耳元へ。Standard は約1.05秒、Emotion は約3.4秒で到着。台詞の最後まで耳元に留まる。Emotion は後半に声をひそめる |
| 02 照れ | 2702 | 正面のまま少し引いて戻る |
| 03 眠気 | 782 | 冒頭で近づいて戻る。語尾の間と息遣い |
| 04 喜び | 783 | 動きなし。声の演技だけの比較 |

## 比較の条件

- 音声はすべて AI 合成です。台詞はこのデモ用に書き下ろしました。新しい架空の話者を、実在の人物を指定せず音声参照なしで文章から設計しました（voice=none、seed=7532）。その新規合成音だけを共通の声の参照として使用しました。実在人物の録音、既存の声ファイル、個人の会話ログは使用していません。
- 音声合成に speech.cpp 0.19.0、Irodori-TTS-v5-Small-PDD-4step Q8_0、w384-48k、duration_scale 1.05、keep_tail を使用しました。原音 WAV は 48 kHz PCM16。Standard はその原音を SASAYAKI 0.8.0 で処理。Emotion は同じ話者・台詞・シードで自動演技指示を加えて再合成し、同じ音響設定で処理しました。再合成に伴う揺らぎも含みます。
- 両モードとも各場面を正面から開始し、動きは「積極的」。台詞以外に位置や動きの指示は渡していません。演技指示は画面と tracks.js に記録しています。図は演出の模式図であり、実測した距離ではありません。
- 画面の音量補正は各 WAV の統合ラウドネスをもとに再生ゲインを調整します（目標 −21 LUFS、モノラルは両耳で再生する条件）。左右に同じ倍率を適用し、台詞内の強弱を維持します。個別にダウンロードする WAV は無補正。連続試聴用 WAV がある場合は補正済みです。
- 4場面の12本のみが比較素材です。モデル、話者用の参照音声、合成前の設定ファイルは同梱していません。

## 公開時に添えるクレジット

SASAYAKI Voice Demo © 2026 SASAYAKI contributors. AI 合成音声。音声デモは [CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/) で提供します。台詞・編集を含め、制作側が許諾できる範囲に適用します。試聴ページのコードは MIT です。

音声合成 [DeNA AI / Irodori-TTS-v5-Small-PDD-4step](https://huggingface.co/dena-ai/Irodori-TTS-v5-Small-PDD-4step)（[MIT](https://huggingface.co/dena-ai/Irodori-TTS-v5-Small-PDD-4step/blob/main/LICENSE)）・元モデル [Aratako / Irodori-TTS-v5-Small](https://huggingface.co/Aratako/Irodori-TTS-v5-Small)。

立体音響 [Johannes M. Arend, TH Köln / Neumann KU100 near-field HRIR](https://audiogroup.web.th-koeln.de/ku100nfhrir.html)（[HRIR_CIRC360_NF025.sofa](https://sofacoustics.org/data/database/thk/HRIR_CIRC360_NF025.sofa)、[CC BY-SA 3.0](https://creativecommons.org/licenses/by-sa/3.0/)）。25 cm・水平360方向の測定データを NumPy 形式に変換し、Standard と Emotion に畳み込み、距離感と移動の処理を適用しました。原音は KU100 未使用です。

音声を再配布する場合は作者、素材の出典、ライセンスへのリンク、変更点を添えてください。改変したデモ音声も同じライセンスで共有してください。各モデルの MIT 表記はモデルに関するものです。無断の声の複製やなりすまし、誤認を狙う合成を禁止する利用条件を確認しました。実在人物に偶然似る可能性は排除できません。各提供元の推薦や公認を示すものではありません。

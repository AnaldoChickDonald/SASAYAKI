# SASAYAKI 0.9.4 ・ 公開候補版 / Release candidate

## 今回試してほしいこと

1. イヤホンを両耳に着け、小さな音量で[内緒話のデモ](demo/voices/index.html)を聴いてください。Standard は原音を使い、Emotion は同じ台詞を演技指示付きで再合成しています。収録済みのデモなので、今回の調整値は反映されません。
2. Windows 版では Shy と「照れ」を選び、引く幅を100%から130%に変えて「設定を適用」を押します。同じ台詞で距離の差を確認できます。「感情の持続」で後続の台詞も試せます。
3. 同じ方向への自発的な動きが短い間隔で続くと、3回目から深さと時間が変化します。設定を0に戻すと一定です。感情を検出する頻度や、聞き手が指定した耳への経路は変えていません。
4. Language / 言語から英語表示に切り替えられます。話す言葉や日本語の指示はそのままです。

## 導入と更新

- Windows x64 用のファイル名は `SASAYAKI-0.9.4-Windows-x64.zip` です。ソース ZIP とは別です。[Windows 手順](WINDOWS.md)を参照してください。
- 旧版は終了し、新しいフォルダーに展開します。更新前に設定フォルダーを控えてください。0.9.3 の設定とプリセットは読み込めます。旧版へ戻すときは中継を解除し、退避しておいた旧版の設定を使用してください。
- Python 3.10 以上では `sasayaki_audio-0.9.4-py3-none-any.whl` を使えます。[エンジン別の接続例](ENGINES.md)を追加しました。
- 音声モデルは別途必要です。コードと音響データにはそれぞれ異なる利用条件があります。[同梱物](NOTICES.md)と[試聴音声のクレジット](demo/voices/README.md)を確認してください。

## 検証範囲

この開発機の Irodori で比較試聴用の合成と定位・感情の引き継ぎを確認。Windows 標準音声では WAV 変換を確認しました。VOICEVOX と Style-Bert-VITS2 は模擬サーバーでの確認です。別の未使用 PC での起動、聴感の個人差、各合成エンジンの全バージョンは未検証です。

## English

This candidate adds English desktop controls, configurable spontaneous gestures and subtle timing variation on repeated movements. Choose Language / 言語 → English, then reopen the launcher. Japanese acting cues and speech examples are unchanged. See [Windows setup](WINDOWS.en.md) and [engine examples](ENGINES.md). Keep a copy of your previous settings before updating. This version reads 0.9.3 presets. Older builds may reject customized presets.

Irodori was tested locally. Windows SAPI was tested via WAV files. VOICEVOX and Style-Bert-VITS2 integrations have mock HTTP tests only. Testing on a second, clean PC is still pending.

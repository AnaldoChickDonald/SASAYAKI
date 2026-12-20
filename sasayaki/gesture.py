"""Distance gestures for untagged Japanese replies."""
import re

_BLOCK = re.compile(r"<|\[|じゃない|くない|ません|ないけど|とは限ら|わけでは|けど|なんて|って言")
_QUOTES = re.compile(r"「[^」]*」|『[^』]*』")
# A feeling being denied or a goodnight being postponed is not a performance cue.
_DENIED = re.compile(
    r"(?:と[はも]?|なんて|なんか|とはとても)(?:思え|思わ|感じ|言え|いえ|思ってい?)な(?:い|かった)|"
    r"(?:嬉し|うれし|恥ずかし|照れ|楽しみ|眠た)[^。！？!?]{0,9}(?:わけ[はも]?ない|どころ[かで]|でもない|"
    r"とは違|ことはない|くなかった|くはない|くもない|気持ちに(?:は|も)?なれな|振り|ふり)|"
    r"(?:まだ|もう|今は)[^。！？!?]{0,6}おやすみ[^。！？!?]{0,6}(?:早|はや|ない|やめ)|"
    r"おやすみ[^。！？!?]{0,12}(?:まだ|早い|はやい|早すぎ|言わな|言えな|言うのは|言うには|言いたくな|"
    r"の意味|の練習|という言葉|って言葉|じゃな|ではな)")
_CHANGE = re.compile(
    r"ところで|それはさておき|話[はがを]変|別の話|真面目|相談|仕事|設定|テスト|改善|確認|"
    r"聞こえ|音声|マイク|調べて|教えて|違う|ごめん|やめ|嫌|やだ|困っ|怖|悲し|つら|辛い|痛い|失敗|"
    r"それより|そういえば|そう言えば|話題|予定|どうした|大変|怒っ|泣き")
_HOLD = re.compile(r"動かないで|動くな|動かなくて|動き[はを]?やめて|近づかないで|離れないで|"
                   r"(?:距離|位置).{0,5}(?:固定|変えないで|そのまま)|そのままの(?:距離|位置)で|じっとして")
_ALLOW = re.compile(r"動いて(?:も)?いい|動き(?:を|は)?(?:戻して|再開)|固定(?:を)?解除")

def hold_position(request, previous):
    line = _QUOTES.sub("", request)
    return bool(_HOLD.search(line) or (previous and not _ALLOW.search(line)))


def gesture_for(request, reply):
    if (_BLOCK.search(reply) or _DENIED.search(reply) or _DENIED.search(request)
            or _CHANGE.search(reply) or _CHANGE.search(request)
            or re.search(r"[「『？?]|ないで|ないよ|しない|そのまま", reply)
            or re.search(r"そのまま|ないで|やめて", request)):
        return ""
    if re.search(r"照れちゃ|照れま(?:す|した)|照れる[ねなよ。…]|恥ずかしい(?:です|[ねなよ。…])|えへへ", reply) or re.match(r"ふふ|あはは", reply):
        return "ease_back"
    if re.search(r"おやすみ|眠くなってきた|眠たいね|ねんねし|内緒(?:だよ|です|ね)|ここだけの話|そばにい(?:るよ|ますよ)", reply):
        return "lean_in"
    return ""

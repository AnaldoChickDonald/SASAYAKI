"""Distance gestures for untagged Japanese replies."""
import re
from typing import NamedTuple


class Motion(NamedTuple):
    scale: float
    rest: int


MOTIONS = {
    "subtle": Motion(.6, 4),
    "normal": Motion(1., 2),
    "active": Motion(1.4, 1),
    "off": Motion(0., 0),
}
_JAPANESE = {"控えめ": "subtle", "標準": "normal", "積極的": "active", "オフ": "off"}


def motion_name(value):
    if isinstance(value, str):
        name = value.strip().casefold()
        name = _JAPANESE.get(name, name)
        if name in MOTIONS:
            return name
    raise ValueError("Choose subtle, normal, active or off")


def validate_gesture(value):
    if value not in ("auto", "still", "lean_in", "ease_back", "secret"):
        raise ValueError("Unknown gesture")
    return value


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


_SECRET = re.compile(
    r"(?:内緒|ないしょ|秘密)(?:なんだ(?:けど|よ)?|だ(?:よね|よ|ね|ぞ|からね)?|です(?:よ|ね)?|ね|にして(?:ね|よ)?)"
    r"(?=[、。！!…〜ーっ\s]|$)"
    r"|(?:ここだけの話|内緒話|秘密の話)(?:なんだけど|だけど|だよ|です|ね)?(?=[、。！!…\s]|$)"
    r"|(?:二人|ふたり|君と私)だけの(?:秘密|内緒)(?=[、。！!…\s]|$)"
)
_SHY = re.compile(r"照れちゃ|照れま(?:す|した)|照れる[ねなよ。…]|恥ずかしい(?:です|[ねなよ。…])|えへへ")
_SLEEPY = re.compile(r"おやすみ|眠くなってきた|眠たいね|ねんねし")
_CUES = (
    ("serious", re.compile(r"大事な話|真剣に|ちゃんと話そう|落ち着いて話")),
    ("care", re.compile(r"無理しないで|無理しなくて|つらかった|辛かった|心配だよ|そばにいるよ")),
    ("sleepy", _SLEEPY),
    ("shy", _SHY),
    ("happy", re.compile(r"(?:嬉|うれ)し(?:い|かった)|やった[ね！!]|よかったね|おめでとう|楽しみだね")),
)
_DELIVERY = {
    "secret": "優しく、吐息まじりの声で密やかに、ゆっくりと耳打ちしている。",
    "serious": "落ち着いて、丁寧にはっきりと。",
    "care": "相手を気遣い、少しゆったりと。",
    "sleepy": "眠そうに、息をやわらかく。",
    "shy": "少し照れて、控えめな笑みを含んで。",
    "happy": "嬉しそうに、声を少し弾ませて。",
}

# Only suggest audible laughter or yawning when the line itself supports it.
_EXPRESSIVE = {
    "shy": (re.compile(r"えへへ|てへへ|ふふ"),
            "照れ笑いを浮かべ、少しはにかんで、くすくすと笑いながら話している。"),
    "sleepy": (re.compile(r"ふわ[ぁあ]+|ふぁ+|あくびが出(?:る|た|ちゃ)"),
               "眠そうにあくびをしながら、ゆっくりと優しい口調で話す。"),
    "happy": (re.compile(r"やった[ね！!]|(?:すっ?ごく|本当に|ほんとに|とっても|めっちゃ)(?:嬉|うれ)しい"),
              "嬉しさを隠しきれずに笑いながら話す。明るく軽快な口調で、語尾はやわらかく。"),
}


def _ambiguous(text):
    return (_BLOCK.search(text) or _DENIED.search(text)
            or re.search(r'[「『“"？?]|ではない|ません|なんて|とは言|という言葉|という意味|っていう意味|とは思わ', text))


def is_secret(text):
    return bool(_SECRET.search(text) and not _ambiguous(text))


def acting_instruction(reply):
    """A single local cue. Never send listener text to the voice engine."""
    if _ambiguous(reply):
        return ""
    if _SECRET.search(reply):
        return _DELIVERY["secret"]
    for key, pattern in _CUES:
        if pattern.search(reply):
            variant = _EXPRESSIVE.get(key)
            if variant and variant[0].search(reply) and not _CHANGE.search(reply):
                return variant[1]
            return _DELIVERY[key]
    return ""


def blocks_gesture(request):
    return _DENIED.search(request) or re.search(r"そのまま|ないで|やめて|嫌だ", request)


def gesture_for(request, reply):
    if _ambiguous(reply) or blocks_gesture(request):
        return ""
    # A request for a secret and "don't tell anyone" are common in this scene.
    if _SECRET.search(reply) and not _CHANGE.search(reply) and not _HOLD.search(reply):
        return "secret"
    if (_CHANGE.search(request) or _CHANGE.search(reply)
            or re.search(r"ないで|ないよ|しない|そのまま", reply)):
        return ""
    if _SHY.search(reply) or re.match(r"ふふ|あはは", reply):
        return "ease_back"
    if _SLEEPY.search(reply) or re.search(r"そばにい(?:るよ|ますよ)", reply):
        return "lean_in"
    return ""

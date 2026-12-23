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


_APPROACH = "最初は優しい話し声。耳元に近づくにつれて声をひそめ、最後は息まじりの柔らかな囁き声になる。"
_NEAR = "少し近くから、優しく息まじりで温かく、柔らかな小声で話している。"
_EAR = "耳元ですぐそばの相手に、優しく吐息だけで囁く。最初から最後まで、声帯を鳴らさない小さなひそひそ声。"
_NORMAL_VOICE = re.compile(
    r"(?:普通|普段|いつも|通常|元)の(?:声|話し方)|声を戻して|"
    r"(?:囁|ささや)(?:かない|くな|かなく|いてほしくない|くの(?:は|を)?やめ|き(?:声)?(?:は|を)?(?:なし|無し|やめ|止め|禁止|不要|オフ))|"
    r"(?:小声|ひそひそ声|ウィスパー)(?:は|を)?(?:なし|やめ|いらない)|大きな声で")
_WHISPER = re.compile(r"(?:(?:囁|ささや)(?:いて|き声で)|小声で話して|"
                      r"(?:(?:囁|ささや)くように|ひそひそ声で)(?:話して|言って|喋って))")


def _wants_whisper(request):
    line = _QUOTES.sub("", request).replace("そのまま", "")
    return _WHISPER.search(line) and not blocks_gesture(line)


def whisper_preference(request, previous):
    """A listener's request to stop whispering survives until they ask again."""
    line = _QUOTES.sub("", request)
    if _NORMAL_VOICE.search(line):
        return False
    if _wants_whisper(line):
        return True
    return previous


def spatial_instruction(reply, request, start, end, cue, allow_whisper, *, repeat_whisper=False):
    """Choose a delivery before synthesis, without changing the spoken text."""
    base = acting_instruction(reply)
    if not allow_whisper or _NORMAL_VOICE.search(reply):
        return "" if is_secret(reply) else base
    asked = _wants_whisper(request)
    if _ambiguous(reply) or re.search(r"音声テスト|マイクテスト|音量確認|聞こえない", reply):
        return base
    if not asked and blocks_gesture(request.replace("そのまま", "")):
        return "" if is_secret(reply) else base
    if not asked and start.endswith("-ear") and not end.endswith("-ear"):
        return "" if is_secret(reply) else base
    if end.endswith("-ear"):
        if start != end and len(reply.strip()) >= 9:
            return _APPROACH
        if repeat_whisper or asked or start != end or is_secret(reply) or not base:
            return _EAR
        return base + "耳元で、優しく小さな声で。"
    if asked:
        return _EAR
    if (start != end and (end == "near" or end.endswith("-close"))) or cue == "lean_in":
        return base or _NEAR
    return base



# A lighter inflection only on the immediately following acknowledgement.
_AFTERGLOW = {
    "shy": "少しはにかんだ笑みを残して、自然に話す。",
    "happy": "明るい笑みを少し残し、穏やかに話す。",
    "sleepy": "やわらかな息づかいで、ゆったり話す。",
    "care": "相手に寄り添うように、そっと話す。",
    "serious": "落ち着いた声で短く答える。",
}
_ACK = re.compile(r"(?:うん+|そうだね|ありがとう|ほんとに|私も|もちろん|そうだよ|ええ|はい|どういたしまして|だね|よかった|そっか|こちらこそ)(?:ね|よ|ございます)?[。…！!ー〜\s]*")


def next_tone(instruction):
    for key, soft in _AFTERGLOW.items():
        if instruction == _DELIVERY[key] or (key in _EXPRESSIVE and instruction == _EXPRESSIVE[key][1]):
            return soft
    return ""


def follow_up(reply, request):
    return (_ACK.fullmatch(reply.strip()) and len(request) <= 30
            and not (_CHANGE.search(request) or _ambiguous(request)
                     or blocks_gesture(request) or _NORMAL_VOICE.search(request)))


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

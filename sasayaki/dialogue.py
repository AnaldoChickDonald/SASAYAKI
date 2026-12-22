"""Local dialogue cues. Only a short-lived flag and optional turn ID survive playback."""
from dataclasses import dataclass
import re
import unicodedata

from .gesture import _ambiguous, _DENIED, _CHANGE, _HOLD, _NORMAL_VOICE, _SHY, _SLEEPY, is_secret


# Normalize only for matching. Do not change the string spoken by the engine.
_KANA = str.maketrans({k: k - 96 for k in range(ord("ァ"), ord("ヶ")+1)})


def folded(text):
    return re.sub(r"\s+", "", unicodedata.normalize("NFKC", text)).translate(_KANA)


_REPEAT = re.compile(
    r"(?:(?:もう|あと)(?:いっぺん|一遍|一回|1回|一度|いちど|いっかい)|もっ(?:かい|ぺん))"
    r"(?:(?:だけ)?(?:言|いっ|聞|きか|話|はな|お願い|頼|ゆっくり)|[。、?!ー…]*$)"
    r"|(?:最後|最初|今|さっき)の.{0,8}(?:もう一|もういっ|もう1|繰り返|言い直)"
    r"|なんて言った|何て言った|よく聞けな|聞き逃し|聞きそびれ|聞きとれな")
_EXHAUSTED = re.compile(
    r"へろへろ|ぐったり|ぼろぼろになった|くたびれ(?:た|て)|つかれ(?:た|ちゃっ[たて]|てて)"
    r"|しんどい|(?:力|燃え)尽き(?:た|て)|もう限界だ|へばっ[たて]|へとへと|くたくた|体力(?:を)?使い切っ"
    r"|(?:何も|なにも|もう)(?:する|やる)気(?:が|も)?(?:しない|起きない|出ない|でない)|気力が(?:ない|尽きた)")
# A figurative flat battery needs evidence of a person, not a device.
_DEVICE = re.compile(r"電池|すまほ|けーたい|携帯|いやほん|充電|ばってりー|まいく|電源|ぱそこん")
_RESULT = re.compile(
    r"(?:うかった|ごうかくした|合格できた|合格した|受かった|受かってた|通った|入賞した|優勝できた"
    r"|当選した|内定(?:が|を)?(?:出た|もらった)|(?:一位|1位|いちい|金賞|満点|100点|百点|優勝|一等|念願の賞)(?:が|を|に)?"
    r"(?:取れた|とれた|とった|取った|なれた|になった|獲った|だった))"
    r"(?:んだ|んです|んだよ|よ|よね|ぞ|んだってば)?[!。〜~ーっ…]*$")
_PASS = re.compile(r"試験|しけん|検定|選考|面接|めんせつ|審査|予選|入試|しんさ|おーでぃしょん")
_SUPPORT = re.compile(r"おつかれ|お疲れ|休も|休んで|おやすみ|頑張ったね|がんばったね|大変だった|ゆっくりし")
_CONGRATS = re.compile(r"おめでと|やった[!ねー]|良かった|よかった|すごい|凄い|さすが|頑張ったね")
_REFUSE = re.compile(r"近寄ら|寄らないで|寄って[こ来]ない|近づ|ちかづ|動か|動き|距離|じっと|その位置|そのまま|離れ|はなれて")
_NOT_SELF = re.compile(
    r"(?:猫|犬|ねこ|いぬ|ぺっと|わんこ|愛犬|愛猫|鳥|子供|子ども|子供たち)(?:が|は|も)|友人|友達|友だち|隣の席の人|ともだち|家族|あいつ|あの人|彼(?:が|は|も)|親戚|(?:息子|娘|相手|後輩|お母さん|お父さん|あの子|ちゃん|くん|誰か)(?:が|は|も)"
    r"|だそう|そうだって|みたいだ|らしく|とのこと|って聞|(?<![んっ])と聞|って言|と言|って話|だって[。!]*$|だった頃|昔の話")
_NOT_NOW = re.compile(
    r"仮に|仮の|としたら|たとえば|例えば|へろへろなら|ならば|だったら|になったら"
    r"|というわけ|どころ|わけで|ではな|じゃな|なくな|もう元気|もう平気|もう大丈夫|回復|復活|休めば|元気になった|今は平気"
    r"|そうにな|てない|なくて|わけが|じゃなく|なんか[な無]|ことはない|よりも|言葉|の意味|練習|[?]")
# Keep the distinction between a story continuation and a change of subject.
_PIVOT = re.compile(
    r"^(?:うん[、。]*)?(?:そうだ[、。].{0,16}(?:どうしよ|行こう|決めよ|どうする)|さて[、。]|それはそうと|それはいいとして|つぎの話|次の話|じゃあ次は|"
    r"じゃあ話|ともあれ|それじゃ[あ、])|話題を変え|に戻ろう|に戻って|話を戻|決めようか|にしようか")

_FATIGUE = re.compile(r"疲れ(?:た|ちゃった|ちゃって|てしまった|てて)|つかれた|しんどかった")
_OPEN = re.compile(r"(?:て|で|けど|から)(?:さ|ね|さあ)?[.。、〜~ー]*$|[.…]{2,}$")
_RESUME = re.compile(r"^(?:うん[、。]?)?(?:それで|でね|その後|それから|そしたら|続き|その話|そのあと)")
_MORE = re.compile(r"^(?:(?:んで|で)[、。]?)?(?:相手|向こう|その人|それから|それで|その後|そのあと|で、|でね|続けて|もっと聞かせて|その続き|誰に|何を|どんな)")
_ASK = re.compile(r"(?:内緒話|ないしょ話|ないしょばなし|秘密の話)(?:を|、)?(?:して|聞かせて|しよう|お願い|[。!？?]*$)")
_CARE = re.compile(r"無理しな(?:いで|くて)|心配だよ|そばにい(?:るよ|ますよ)|一人じゃないよ|ゆっくり休んで|お疲れさま|おつかれさま")
_PRAISE = re.compile(r"よく(?:頑張|がんば)った|えらいね|偉かったね|いい子だね|よしよし[、。…]")
_JOY = re.compile(r"おめでとう|やったね|(?:わあ|わぁ|わっ)[、!].{0,8}(?:よかった|嬉しい|うれしい)")
_TEASE = re.compile(r"ちょっと意地悪しちゃった|照れてるのかな|かわいいところあるね|からかっちゃった")
_CALL = re.compile(r"^(?:ねえ|ねぇ|あのね)[、…](?:ちょっと|聞いて|こっち|一緒に|もう少し)")
_REPAIR = re.compile(r"聞こえな|聞き取れな|聞き直|言い直|聞き間違|訂正|もう一度言|動かないで|じっとして")


@dataclass(frozen=True)
class Context:
    turn: str = ""
    pending_until: float = 0.
    handled: bool = False
    event: str = ""
    until: float = 0.


def validate(listener, turn):
    if not isinstance(listener, str) or len(listener) > 1024:
        raise ValueError("Invalid listener context")
    if not isinstance(turn, str) or not re.fullmatch(r"[a-zA-Z0-9_.-]{0,80}", turn):
        raise ValueError("Invalid turn ID")


_ADVICE = re.compile(r"どこで買|ればいい|したらいい|行き方|行けば|おすすめ|操作方法|手順")


def _supports(r, reply):
    return (_SUPPORT.search(r) or _CARE.search(reply)
            or re.match(r"うん|そっか|そうなんだ|話してくれて", r))


def classify(listener, reply, request, pending):
    """Return an interpretation, never a new position or a voice instruction."""
    u, r = folded(listener), folded(reply)
    if (_REPAIR.search(u) or _REPEAT.search(u) or _REFUSE.search(u) or _HOLD.search(reply)
            or re.search(r"ないで|やめて|なくていい|ほしくない|しないよう|しないよ", u)):
        return "still"
    if _PIVOT.search(u) or _PIVOT.search(r) or _PIVOT.search(request) or _NORMAL_VOICE.search(listener):
        return "topic"
    if re.search(r'[「『“"]|と聞いた|って言った|という意味|とは何', listener):
        return "still"
    # A quoted reaction may continue an existing aside. It cannot start one.
    if (_MORE.search(u) and len(u) <= 36 and len(r) <= 48 and not _ADVICE.search(u)
            and not _CHANGE.search(reply) and re.search(r"って言っ|と言っ|と答え", r)):
        return "continue"
    if _ambiguous(reply) or _CHANGE.search(reply):
        return ""
    if is_secret(reply):
        return "secret"
    if _CHANGE.search(u.replace("仕事で", "")) or _CHANGE.search(request):
        return "topic"
    if _ambiguous(request) and not _ASK.search(folded(request)):
        return ""
    if not _NORMAL_VOICE.search(request + reply) and any(
            _ASK.search(line) and not re.search(r'ないで|なくて|やめ|ほしくな|じゃな|[「『“"]|言った|って何|の意味', line)
            for line in (u, folded(request))):
        return "secret"
    if _SHY.search(reply) and not _DENIED.search(listener):
        return "shy"
    if _ADVICE.search(u):
        return "topic"
    follow = (_MORE.search(u) and len(u) <= 36 and len(r) <= 48)
    if pending and _RESUME.search(u) and _supports(r, reply):
        return "follow"
    if follow:
        return "continue"
    if _SLEEPY.search(reply) and not _DENIED.search(listener):
        return "sleepy"
    if (_NOT_NOW.search(u) or _NOT_SELF.search(u) or (_DEVICE.search(u) and not re.search(r"みたいに|のように",u))
            or re.search(r"疲れたら|かったら|したら|だったら|(?:同僚|彼女|先輩|弟|姉|兄|妹)(?:が|は|も)", listener)):
        return "skip"
    tired = _FATIGUE.search(u) or _EXHAUSTED.search(u)
    if tired and _OPEN.search(u):
        return "pending"
    if len(r) > 90 or re.search(r"やめて|ないで|そのまま", reply.replace("無理しないで","")):
        return ""
    if re.match(r"ふふ|あはは",reply):
        return "shy"
    if _NOT_SELF.search(r) or _NOT_NOW.search(r.replace("無理しなくて", "")):
        return "still"
    if _PRAISE.search(reply) and (not u or tired or _RESULT.search(u)
            or re.search(r"頑張|がんば|できた|終わった|褒め|ほめ|やり[き切]|やった|達成|甘え|甘やか|成功", u)):
        return "praise"
    if _CARE.search(reply) or (tired and (_SUPPORT.search(r) or re.match(r"うん|そっか|そうなんだ",r))):
        return "care"
    match = _RESULT.search(u)
    if _JOY.search(reply) or (match and (not match[0].startswith("通った") or _PASS.search(u))
                              and _CONGRATS.search(r)):
        return "joy"
    if _TEASE.search(reply):
        return "tease"
    if _CALL.search(reply):
        return "call"
    return ""

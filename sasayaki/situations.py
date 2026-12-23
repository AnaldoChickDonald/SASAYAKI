"""Short-lived scene cues from the speaker's words, without coordinates."""
import re

# An invitation to lend an ear is a confidence unless the speaker names a tool.
_ASIDE = re.compile(r"(?:お?耳(?:を)?(?:ちょっと)?[貸か]して(?:ね|くれる|くれない|ほしい)?)(?=[。…、!?！？]|$)")
_CLEAN = re.compile(r"耳(?:かき|掻き|掃除|そうじ)(?:を)?(?:してあげ|しよう|するね|始め|していく|します)")
_SWITCH = re.compile(r"(?:反対(?:側|の耳)?|もう片方|逆側)(?:も|は|を|に)(?:やる|する|いく|行く|移る|始め|お掃除|続け|しよう)")
_CHECK = re.compile(r"痛くない|くすぐったくない|はい、?いくよ|大丈夫|ゆっくり|きれいになった|綺麗になった|いくよ|もう少し")
_SLEEP = re.compile(r"一緒に寝(?:よう|るね)|添い寝(?:する|しよう|してあげ)")
_CLOSER = re.compile(r"(?:そっち|そば|隣|となり|もう少し|もうちょっと)(?:に|へ)?(?:寄ってもいい|寄るね|くっついてもいい|近づいてもいい)")
_SETTLE = re.compile(r"このまま(?:一緒に)?(?:寝よう|眠ろう|ねむろう)|あったかいね|暖かいね|眠るまで|寝るまで")
_HUG = re.compile(r"(?:ぎゅっ?と|ぎゅー)(?:してもいい|しよう|するね|してあげ)")
_BYE = re.compile(r"(?:そろそろ|もう)(?:行くね|いくね|帰るね|帰ります|失礼するね|出るね|行かなきゃ|帰らなきゃ)(?=[。…、!?！？]|$)")
_END = re.compile(r"おしまい|ここまで|離れ|お疲れ様でした|また明日|もういいよ|それじゃあね")
_BARRIER = re.compile(r'[「」『』“”"<>\[\]]|って言|と言っ|という|の意味|の動画|の話|ないで|しない|してほしくない|して欲しくない|やめて|嫌だ|なくていい|ふりを|しなくて|じゃない|ところで|話は変わ|からかって')
_TOPIC = re.compile(r"天気|予定|仕事|ランチ|買い物|明日何|設定|ニュース|打ち合わせ|何時|テスト|マイク")


# The speaker's question is only a small lean. Completing a movement
# requires another cue in the same scene. Angles are unsigned, below ear range.
CLOSE_POSES = {"bed": (20., .25), "ask": (27., .35), "nestle": (46., .85),
               "snug": (51., .91), "resting": (39., .48)}
# Keep 行って scoped to the listener, and keep optional も out of
# unrelated phrases such as 買っていい？. Only active in a proximity scene.
_ASK = re.compile(
    r"(?:寄って|くっついて|寄り添って|近づいて|近付いて|近寄って|"
    r"(?:そっち|そちら|そば|隣|となり|近く)(?:に|へ)?(?:行って|いって))"
    r"も?(?:いい|良い)(?:かなぁ?|ですか|かしら|の)?[？?…。！!]*$"
)
_JOIN = re.compile(r"(?:寄るね|寄り添うね|くっつくね|くっつこう|近づくね|そばに行くね)[。…！!]*$")
_ACCEPT = re.compile(r"^(?:うん[、。…]*)?(?:いいよ|おいで|どうぞ|じゃあ[、。…]*失礼します|あったかいね|暖かいね|温かいね)[。…！!]*$")
_MORE = re.compile(r"^(?:あと|もう)(?:少し|ちょっと)(?:だけ)?(?:、?近くに)?[。…！!]*$")
_STOP = re.compile(r"だめ|ダメ|いやだ|無理|待って|離れ|やめ|やだ|やっぱりいい|いいえ|嫌|言ってな|言っていな|いってな|許可してな|許してな|断る|こないで|来ないで|ないで|しなくていい|大丈夫です")


def decline(text):
    return bool(_STOP.search(re.sub(r"\s+", "", text)))


def proximity_phase(text, previous):
    """Resolve a single adjacent beat, shared by chat and complete scripts."""
    s = re.sub(r"\s+", "", text)
    if previous not in CLOSE_POSES and previous != "hug":
        return ""
    if _BARRIER.search(s) or _TOPIC.search(s) or decline(s):
        return ""
    if re.fullmatch(r"(?:うん、?)?そのまま(?:で|でいいよ)?[。…！!]*", s):
        return previous
    if re.search(r"お?店|コンビニ|スーパー|帰りに|立ち寄|寄り道|病院|会社|学校|実家|家に|駅に|駅の|交差点|図書館|店の|公園|カフェ|車の|窓の|壁の|机の", s):
        return ""
    if _ASK.search(s):
        return "ask" if previous in ("bed", "ask") else previous
    if previous in ("nestle", "snug"):
        if _MORE.fullmatch(s):
            return "snug"
        if _SETTLE.search(s) or _JOIN.search(s) or _ACCEPT.fullmatch(s):
            return previous
    if _JOIN.search(s) or (previous in ("ask", "hug") and _ACCEPT.fullmatch(s)):
        return "nestle"
    if previous == "ask":
        return ""  # A vague response does not confirm an invitation.
    if previous in ("bed", "resting") and _SETTLE.search(s):
        return "resting"
    return ""


def whispered(text):
    """An explicit performance in the line, not a quotation or a refusal."""
    return bool(not _BARRIER.search(text) and re.search(
        r"(?:囁|ささや)(?:くね|くよ|きます|いてあげる|き声で)(?=[。…、!?！？]|$)", text))


def recognize(text):
    s = re.sub(r"\s+", "", text)
    if _BARRIER.search(s) or _TOPIC.search(s):
        return ""
    if _BYE.search(s):
        return "farewell"
    if _END.search(s):
        return "end"
    if _CLEAN.search(s):
        return "clean"
    if _ASIDE.search(s) and not re.search(r"耳かき|掃除|綿棒|梵天", s):
        return "aside"
    if _SWITCH.search(s):
        return "across"
    if _SLEEP.search(s):
        return "bed"
    if _CLOSER.search(s):
        return "closer"
    if _SETTLE.search(s):
        return "settle"
    if _HUG.search(s):
        return "hug"
    return ""


def follow(text, previous, side, *, close_side=None):
    """Only an ongoing ear treatment can interpret 'the other one'."""
    event = recognize(text)
    if event == "aside":
        return "aside", side+"-ear"
    if event == "clean":
        return "clean", side+"-ear"
    if event == "bed":
        return "bed", "near"
    if event == "hug":
        return "hug", "near"
    if not previous or _BARRIER.search(text) or _TOPIC.search(text) or event in ("farewell", "end"):
        return None
    if previous in ("clean", "switched"):
        if event == "across":
            if previous == "switched":
                return "switched", side+"-ear"
            return "switched", ("right" if side == "left" else "left")+"-ear"
        if _CHECK.search(text):
            return "clean", side+"-ear"
    phase = proximity_phase(text, previous)
    if phase:
        return phase, "near" if phase in ("bed", "hug") else (close_side or side)+"-close"
    if previous == "aside" and not event and len(text) <= 32:
        return "told", side+"-ear"
    return None

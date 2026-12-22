"""Scene cues shared by the offline analysis and script reader."""
import math
import re
PATTERNS = {
"ear": r"耳(?:の?中|元|もと|たぶ|に|は|を|かき|掻|そうじ|掃除|きれい|で|が|っ|の|から)|お耳|みみかき|ミミカキ|耳垢",
"clean": r"お?掃除|そうじ|取れた|とれた|綿棒|めんぼう|梵天|ぼんてん|ふわふわ|こしょこしょ|かきかき|ゴシゴシ|ごしごし|きれいに|綺麗に|拭き|拭い",
"lean": r"近[づ付]|近く[にでま]|近いね|くっつ|寄り添|そばに|隣に|となりに|ぎゅ[ーっ]|ギュ[ーッ]|もっとこっち|くっ付",
"whisper": r"内緒|ないしょ|ひそひそ|こっそり|囁|ささや|小声で|耳打ち|秘密だ|秘密に|ここだけの話",
"breath": r"息を[吸吐]|息[をが]?[吹ふ]|深呼吸|呼吸|吐息|息をかけ|ふ[ぅう]ー|ふーっ|フーッ",
"turn": r"反対(?:側|の|も|に|へ|向|を|は)|逆(?:側|の耳|の方|向)|もう片方|向き[をも]?変|向き直|寝返り|向き替|反対[だね]|反対$",
"side": r"右(?:側|耳|の|に|を|向|から|も|が|は|で)|左(?:側|耳|の|に|を|向|から|も|が|は|で)",
"switch": r"次は|今度は|こんどは|こっちも|こちらも|こっちの|もう片|今から|それじゃ|それでは|じゃあ",
"pillow": r"膝枕|ひざまくら|膝まくら|膝の上|横に[な寝]|寝転|寝ころ|ごろん|ゴロン|仰向け|うつ伏せ|うつぶせ|頭[をはが]?[乗の]|あおむけ|お布団",
"touch": r"マッサージ|もみもみ|揉[むみん]|ほぐ|さすっ|なでなで|撫で|触[るれっ]|肩|背中|おでこ|お顔|髪の毛",
"comfort": r"気持ち(?:が?[い良よ]|悪)|きもち[いよ]|くすぐった|くすぐる|こそばゆ|痛[いく]|痛かっ|いたくない|力を?抜|熱くない|加減|強さ|リラックス|どうですか|大丈夫",
"settle": r"眠[っるくいれ]|ねむ|おやすみ|お休み|寝て|寝る|寝ちゃ|おねんね|目[をは]?閉じ|ゆっくり|休んで|休めて|羊が|匹目",
"praise": r"疲れ|つかれ|がんば|頑張|えらい|偉い|よしよし|いい子|ご苦労|無理し|ありがとう|おかえり|お帰り|大変だ",
"affection": r"大好き|好きだ|好きです|かわいい|可愛い|嬉しい|うれしい|恥ずかし|照れ|甘え",
"kiss": r"キス|チュッ|ちゅっ|口づけ|くちづけ|唇|くちびる",
"stop": r"終わり|終わった|終わります|おしまい|終[え了]|ここまで|起きて|離れ|戻って|戻りま|終わったら|もういい|起き上が",
"stay": r"そのまま|動かないで|じっと|もう少し|もうちょっと|まだまだ|このまま|続け|つづけ",
"attention": r"こっち[向来]|こちら[をに]|こっちに|こっちを|顔を|おいで|ちょっと待|ちょっとだけ|ねえ|ねぇ|ちょっとね|いいかな",
"ordinary": r"今日|昨日|明日|最近|この前|本当|ほんと|お仕事|昔|学校|天気|初めて|初めまして|私[がはの]|わたし[がはの]|時間|そういえば|そう言えば|ところで|なんだか|お久しぶり|思いま",
}
CUES = {k:re.compile(v) for k,v in PATTERNS.items()}
def flags(text):
    return sum(1<<i for i,pattern in enumerate(CUES.values()) if pattern.search(text))

# Phrase groups are intentionally broad. Lack of evidence is neutral.
SCENES = (
    ("ear", "clean"), ("lean", "whisper", "breath"),
    ("turn", "side"), ("switch",), ("pillow",), ("touch",),
    ("comfort",), ("settle",), ("praise",), ("affection", "kiss"),
    ("stop",), ("stay",), ("attention",), ("ordinary",),
)
_INDEX = {name: 1 << i for i, name in enumerate(CUES)}
SCENE_MASKS = tuple(sum(_INDEX[k] for k in group) for group in SCENES)


def features(bits, recent):
    return [int(bool(bits & mask)) for mask in SCENE_MASKS] + [int(recent)]

# Interpret spoken movement cues conservatively. "Right answer", quoted
# dialogue, negation, and mentioning a kiss should never trigger a pan.
_SIDE = re.compile(r"(?:今度は|次は|じゃあ|では|まずは|今から|それじゃ)?"
                   r"(右|左|反対|逆|もう片方|もう一方)(?:側)?(?:の)?(?:お?耳(?:もと|元)?|"
                   r"から(?:やる|始め|する|いく)|(?:を|も)(?:やる|やろ|する|しよ|きれいに|掃除|拭))")
_OPPOSITE = re.compile(r"反対側(?:も|に|へ|だ|ね)|今度は反対(?:も|ね|だ|。|$)|"
                       r"反対(?:を|に)向い|もう片方(?:も|に)|逆側も")
_CLEAN = re.compile(r"(?:耳|みみ)(?:かき|掻き|掃除|そうじ|を?拭|を?きれい|を?綺麗|の中|に息|を?見せ|を?貸し)"
                    r"|お耳(?:の|を|も|に|から)|綿棒|梵天|ぼんてん")
_EFFECT = re.compile(r"ear[- ]?(?:clean|pick|brush|massage|blow)|耳(?:かき|掻き|掃除|ふー|フー)|梵天", re.I)
_NEAR = re.compile(r"耳(?:もと|元)(?:で|に|へ|まで)|耳に(?:そっと)?(?:息|ふー|囁|ささや)|"
                   r"(?:もっと|もう少し|少し|ちょっと)?近(?:くで|くに|づく|づい|寄っ)|"
                   r"(?:そっと|小さな声で|ここで)囁|こっそり(?:教え|話す)|くっつ[くい]")
_END = re.compile(r"ここまでに|おしまい|離れる|離れよう|離れて|起き上が|元の位置|正面に戻|耳(?:かき|掃除)は終|"
                  r"普通の声|ところで|話は変わ")
_NEGATIVE = re.compile(r'「|『|“|”|"|という言葉|って言っ|だって言|の話を|について|嫌だ|'
                       r'しない|しません|さない|やらない|いらない|したくない|ないで(?!す)|禁止|やめて|'
                       r'吹かない|じゃない|ではない|苦手|怖い')
def intent(plain, tags, effect):
    """Numerical features only. Never keep dialogue in the cue sheet."""
    s = re.sub(r"[\s、，,]+", "", plain)
    if _NEGATIVE.search(s) or re.search(r"耳(?:かき|掃除)(?:を?買|が好き|の話|って何|という|したいですか|は苦手)",s):
        return (0, "release" if re.search("やめて|いらない|離れて",s) else "skip", "")
    side = ""
    for label in [tags, s]:
        m = _SIDE.search(label)
        if m:
            side = {"右":"right", "左":"left"}.get(m[1], "opposite")
            break
    if not side:
        tagged = re.search(r"\b(left|right|opposite)[- ]ear\b",tags+" "+effect,re.I)
        side = tagged[1].lower() if tagged else ""
    if not side and _OPPOSITE.search(s):
        side = "opposite"
    if _END.search(s):
        return (flags(s), "release", "")
    if _EFFECT.search(tags+" "+effect.replace("-", " ")):
        kind = "effect"
    elif re.search(r"(?:耳(?:もと|元)|[左右]の?耳)で(?:そっと|小さく|小声で)?(?:話|ささや|囁)|耳に(?:そっと)?(?:息を|ふー)|耳打ちする", s):
        kind = "aside"
    elif _NEAR.search(s):
        kind = "near"
    elif _CLEAN.search(s):
        kind = "ear"
    elif re.search(r"膝枕|ひざまくら|膝に(?:頭|乗)|頭[をは]?[乗の]|横になって",s):
        kind = "pillow"
    elif re.search(r"痛くない|くすぐった|力を?抜|そのまま|もう少し|もうちょっと|大丈夫|加減|気持ちい|どうかな", s):
        kind = "check"
    elif re.search(r"反対|逆側|右耳|左耳|もう片方",s) and side:
        kind = "ear"
    else:
        kind = ""
    return (flags(s),kind,side)


def probability(bits, recent, at):
    score = BETA[0] + sum(w*v for w,v in zip(BETA[1:], features(bits,recent)+[int(at)], strict=True))
    return 1/(1+math.exp(-score))


class Director:
    """One script, on the master clock. No wall-clock expiry or persisted session."""
    def __init__(self, side):
        self.side = side
        self.last_ear = self.until = self.last_change = self.anchor = -100.

    def decide(self, cue, start, end, previous):
        # Timings in seconds. An explicit performance tag takes priority.
        bits, scene, target = cue.signal
        is_recent = start-self.last_ear < 40.
        prob = probability(bits, is_recent, previous[0] >= 55)
        if scene == "release":
            self.until = self.last_ear = self.anchor = -100.
            return "release", (0.,0.), None, prob
        if scene == "skip":
            return "", None, None, prob
        if scene in ("ear","effect") or bits & SCENE_MASKS[0]:
            self.last_ear = end
        established = start-self.anchor < 40.
        changed = False
        if target == "opposite":
            target = ("right" if self.side == "left" else "left") if (
                established and start-self.last_change >= COOLDOWN) else ""
        if target and target != self.side:
            changed = established or previous[0] > 10
            self.side = target
            if changed:
                self.last_change = start
        kind, pose, until = "", None, None
        if cue.kind in ("whisper","contact") or scene in ("effect","aside"):
            self.until = max(end+BRIDGE, start+DWELL)
            self.anchor = end
            if cue.kind not in ("whisper","contact"):
                kind, pose = ("ear_effect", (81., .87)) if scene == "effect" else ("aside", (74., .76))
        elif cue.kind in ("kiss","shy") or cue.events or (cue.kind == "hold" and not target):
            pass
        elif scene == "near":
            # Proximity alone is not an instruction to change ears.
            kind, pose = "approach", (29.+prob*10, .49+prob*.14)
            self.until = min(end+BRIDGE, start+DWELL+BRIDGE)
            self.anchor = end
        elif cue.signal[2] == "opposite" and not target and established:
            kind, pose = "hold", previous
        elif (scene == "ear" and cue.signal[2] != "opposite") or target or (is_recent and scene == "check"):
            # Spoken preparation stays a little farther back than the sound.
            amount = min(1., max(0., .5 + 1.8*(prob-BASE)))
            if scene == "check" and not established:
                amount *= .5
            kind, pose = "ear_care", (24.+amount*36, .30+amount*.37)
            if established and previous[0] >= 65 and start < self.until:
                pose = (68., .67)
            self.anchor = end
            if scene != "check":
                self.until = max(self.until, min(end+BRIDGE, start+DWELL+BRIDGE))
        elif scene == "pillow":
            kind, pose = "pillow", (15., .27+prob*.12)
        elif previous[0] > 20 and start < self.until and cue.kind in ("front","care","soft","intimate"):
            # No refresh on a filler: the original gesture has a finite tail.
            kind, pose = "linger", (min(60.+prob*10,previous[0]), min(.57+.12*prob,previous[1]))
            until = self.until
        elif cue.kind in ("soft","intimate","breath") and previous[0]>=66:
            # End the old automatic infinite chain of close soft lines.
            kind, pose = "ease", (23.,.32) if cue.kind!="breath" else (43.,.51)
        elif cue.kind in ("care","soft") and bits:
            # Small learned variation, never an ear jump on a word alone.
            delta = min(.08,max(-.04,(prob-BASE)*.35))
            kind, pose = cue.kind, (15.+30*delta, (.18 if cue.kind=="care" else .23)+delta)
        if changed:
            kind = "cross"
        return kind, pose, until, prob

# Fitted for the offline script renderer. Only aggregate numbers survive.
# Inputs: SCENES, recent ear-care context and prior lateral position.
# These scores modulate a pose; they cannot determine physical range.
DWELL = 3.0
BRIDGE = 2.4
CROSS = 1.15
COOLDOWN = 6.8
BASE = 0.261513
BETA = (-1.038118, 0.212448, 0.350473, -0.003709, 0.180616, -0.344516, -0.054137, -0.192591, 4.8e-05, -0.120915, -0.147419, 0.039498, 0.310196, -0.20438, -0.458818, 0.47897, 2.336732)

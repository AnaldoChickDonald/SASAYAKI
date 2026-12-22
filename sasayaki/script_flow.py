"""Additional dialogue roles for untagged Japanese script lines."""
import re
from math import exp
from .script_context import SCENE_MASKS

# A claim about a scene isn't necessarily an invitation to act it out.
_MENTION = re.compile(r"[「」『』“”\"]|なんて言|って言|と言う台詞|の練習|(?:という|って)言葉|"
                      r"の意味|の話題|という曲|映画|アニメ|小説|セリフ|台詞|マイク|スピーカー|イヤホン|"
                      r"録音|配信|動画|音量設定|駅の近|店の近|近く(?:の|にある)|近づ(?:いてくる|いてきた)|"
                      r"(?:耳かき|綿棒)(?:を|が|は|って)?(?:買|売|好|苦手|探|なく|無く|どこ|必要)|"
                      r"(?:耳かき|耳掃除|内緒話|囁き)(?:って|について|のこと|の仕方)")
_DECLINE = re.compile(r"近[づ付]か(?:ないで|なくて)|寄らないで|耳(?:を)?[貸か]して(?:ほしくない|欲しくない)|やめて|いらない|離れて|距離を(?:取|と)って")
_HUSH = re.compile(r"誰にも(?:言わないで|言っちゃだめ|聞かれたくない)|"
                   r"他の人には(?:言わないで|聞かれたくない)|二人だけの話|ふたりだけの話|"
                   r"(?:君|きみ|あなた)にだけ(?:は)?(?:話す|言う|教え)|"
                   r"(?:耳を|耳ちょっと|耳、?ちょっと)(?:貸して|かして)|耳寄せて|"
                   r"こっそり(?:話す|言う|教える|教えちゃう)|(?:声|こえ)をひそめ|小さな声で(?:言う|話す|教え)")
_BREAK = re.compile(r"話(?:が|を|は)変|それはさておき|そういえば|それより|別の話|ところで|"
                    r"(?:はい|これで|もう|今日は|じゃあ)?(?:おしまい|終わりだ|終わったよ|おわったよ|ここまでだよ)|"
                    r"起き上が|目を開けていい|普通の声に|元の場所に|離れるね|ちょっと離れ|お茶にしよ|一旦休憩")
_SETUP = re.compile(r"ちょっと(?:だけ)?(?:いい|こっち|聞いて|耳)|こっち(?:向いて|来て|おいで)|"
                    r"話したいこと|伝えたいこと|教えてあげる|こっちだよ|顔を(?:寄せ|こっち)|^ね[ぇえー]+[。、…？?!]*$")
_TOOL = re.compile(r"梵天|ぼんてん|綿棒で|柔らかいほう|ふわふわの(?:方|ほう)|反対の(?:方|ほう)も|"
                   r"(?:耳|お耳)(?:の中|の奥|の入り口|を見せ|から始め|をきれい|を掃除|の掃除|を拭|も綺麗)")
_ACTION = re.compile(r"いくよ|いくね|始めるね|始めよう|そっとね|優しくね|じっとして|動かないでね|"
                     r"力を?抜いて|ゆっくり(?:する|いく)|そのままね|きれいになった|取れたよ|とれたよ|もう少し奥|こしょこしょ")
_CHECK = re.compile(r"くすぐった|痛くない|もう少しだけ|加減|このくらい|強すぎ|気持ちい|どうかな|"
                    r"聞こえ(?:る|てる)|大丈夫|平気|びっくりした|こんな感じ|^うん[。、…]*$|そうそう")
_REST = re.compile(r"お布団|横になって|肩の力|目を?閉じ|瞼を閉じ|まぶたを閉じ|眠れ|眠く|寝息|寝ちゃ|"
                   r"眠っていい|ゆっくり休|寝てもいい|おやすみ|お休みなさい|羊が")
_DISCLOSE = re.compile(r"実はね|ほんとはね|本当はね|じつはね|あのね|好きだよ|大好き|言いたかった|約束だよ|二人だけだよ")
_HOLD = re.compile(r"そのままの位置|移動しないで|動かないで|離れないで")


def role(text):
    s = re.sub(r"\s+", "", text)
    if _MENTION.search(s):
        return "mention"
    if _HOLD.search(s):
        return "fixed"
    if _DECLINE.search(s) or _BREAK.search(s):
        return "end"
    if _HUSH.search(s) and not re.search("貸さない|貸してとは|言わないでとは|しない|ないでほしくない",s):
        return "hush"
    if re.search(r"しません|しない|じゃない|ではない|嫌だ|怖い|苦手|ないで(?!す)|さない",s):
        return "omit"
    for pattern, label in ((_TOOL,"tool"),(_ACTION,"action"),(_CHECK,"check"),
                           (_DISCLOSE,"tell"),(_SETUP,"setup"),(_REST,"rest")):
        if pattern.search(s):
            return label
    return ""


def _fields(bits):
    return [int(bool(bits & mask)) for mask in SCENE_MASKS]


def context_rows(spans):
    """Return bounded past/current/future features, never acoustic target values.

    Each span is (start seconds, end seconds, concept bit mask). A None mask
    marks a hard boundary. Compute the surrounding conversation once.
    """
    start = 0
    features = []
    for i, (a,b,bits) in enumerate(spans):
        if bits is None:
            start = i+1
            features.append(None)
            continue
        if i and a-spans[i-1][1] > 18:
            start = i
        earlier = [0.]*len(SCENE_MASKS)
        later = earlier.copy()
        count = 0
        for j in range(i-1,max(start-1,i-9),-1):
            gap = max(0.,a-spans[j][1])
            if gap>36:
                break
            count += 1
            for k, hit in enumerate(_fields(spans[j][2])):
                if hit:
                    earlier[k] = max(earlier[k],exp(-gap/18))
        for j in range(i+1,min(i+4,len(spans))):
            gap = max(0.,spans[j][0]-b)
            if gap>12 or spans[j][2] is None:
                break
            for k, hit in enumerate(_fields(spans[j][2])):
                if hit:
                    later[k] = max(later[k],exp(-gap/7))
        prev_gap = max(0.,a-spans[i-1][1]) if i>start else 0.
        next_gap = max(0.,spans[i+1][0]-b) if i+1<len(spans) and spans[i+1][2] is not None else 0.
        timing = [min(1., (a-spans[start][0])/80), count/8,
                  min(1.,(b-a)/4), min(1.,prev_gap/6), min(1.,next_gap/6)]
        features.append(_fields(bits)+earlier+later+timing)
    return features


# The weights estimate strong lateral sound at or soon after a line, not
# distance in metres. The effect on ordinary speech is deliberately bounded.
def _strength(row):
    if row is None:
        return 0.
    z = COEF[0] + sum(w*v for w,v in zip(COEF[1:], row, strict=True))
    return max(0., min(1., (1/(1+exp(-z))-.25)/.32))


def _pose(angle, depth, weight, extent=5):
    return angle+extent*(2*weight-1), depth+.08*(2*weight-1)


def _plain(cue):
    return cue.signal and cue.beat is not None


def _scene(cue):
    if not _plain(cue):
        return ""
    if cue.beat in ("end","mention","fixed","omit","hush"):
        return cue.beat
    _, scene, side = cue.signal
    if scene in ("release","skip"):
        return "end" if scene=="release" else "omit"
    if cue.kind=="whisper" or scene=="aside":
        return "hush"
    if scene=="ear" and side!="opposite":
        return "ear"
    return cue.beat or scene


_BARRIER = {"end","mention","omit","fixed"}


class Flow:
    """Short-lived context for a single offline timeline, in seconds."""
    def __init__(self, spans, rate):
        self.roles = [_scene(c) for _,_,_,c in spans]
        self.sides = [c.signal[2] if c.signal else '' for _,_,_,c in spans]
        self.lines = [(a/rate,b/rate,c.signal[0] if _plain(c) and role not in _BARRIER else None)
                      for (_,a,b,c),role in zip(spans,self.roles)]
        self.weights = [_strength(row) for row in context_rows(self.lines)]
        # A sequence of equivalent bedtime lines (e.g. counting sheep)
        # is one sustained reading. It must not renew an approach forever.
        i = 0
        while i < len(spans):
            j = i+1
            if self.roles[i]=="rest":
                while (j < len(spans) and self.roles[j]=="rest"
                       and self.lines[j][0]-self.lines[j-1][1] <= 4.
                       and self.lines[j][2]==self.lines[i][2]):
                    j += 1
                if j-i >= 4:
                    self.roles[i:j] = ["reading"]*(j-i)
            i = j
        self.reset()

    def reset(self):
        self.topic = ""
        self.until = self.started = -100.

    def upcoming(self, i):
        # Never pre-empt a side change, an authored cue or a scene break.
        for j in range(i+1,min(i+4,len(self.lines))):
            a,_,mask = self.lines[j]
            if (mask is None or self.sides[j] or (not self.roles[j] and self.lines[j][1]-a>5) or
                    a-self.lines[i][1]>8 or a-self.lines[j-1][1]>3.5):
                break
            if self.roles[j] in ("ear","tool","hush","near","tell","rest","action","check","pillow"):
                return self.roles[j]
        return ""

    def begin(self, topic, a, b, seconds):
        self.topic, self.started, self.until = topic, a, b+seconds

    def apply(self, i, cue, action, pose, expires, previous, director):
        """Refine only untagged lines. Semantic constraints outrank the fit."""
        a,b,bits = self.lines[i]
        role = self.roles[i]
        before = self.roles[i-1] if i and a-self.lines[i-1][1]<=3.5 else ""
        if not _plain(cue):
            self.reset()
            return action,pose,expires
        if (role in _BARRIER or (i and a-self.lines[i-1][1]>2.5)
                or a>self.until):
            self.reset()
        if role=="end":
            director.anchor = director.last_ear = director.until = -100.
            return "release",(0.,0.),None
        if role=="fixed":
            return "hold",previous,None
        if role in ("omit","mention"):
            director.anchor = director.last_ear = director.until = -100.
            return "front",(0.,0.),None
        strength = self.weights[i]
        upcoming = self.upcoming(i)
        if role=="hush":
            self.begin("aside",a,b,5.)
            director.until, director.anchor = b+2.4,b
            return ("cross" if action=="cross" else "confide"), _pose(73.,.77,strength,4),None
        if cue.signal[2] or action=="cross":
            if action in ("ear_care","cross"):
                self.begin("care",a,b,8.)
            return action,pose,expires
        if self.topic and (a-self.started>15. or
                (bits & SCENE_MASKS[-1] and role not in ("check","action","tell")
                 and not (self.topic=="aside" and before=="hush"))):
            self.reset()
            director.until = director.last_ear = -100.
            if role not in ("ear","near","tool"):
                return "release",(0.,0.),None
        if role in ("ear","tool"):
            already = self.topic=="care"
            self.begin("care",a,b,8.)
            director.anchor = director.last_ear = b
            director.until = b+2.4
            if already and role=="tool":
                return "tend",_pose(68.,.7,strength),None
            return "ear_care",_pose(43.,.49,strength,10),None
        if role=="pillow":
            self.begin("rest",a,b,8.)
            return action,pose,expires
        if role=="near":
            self.begin("close",a,b,5.)
            return action,pose,expires
        if role=="setup" and upcoming in ("hush","tell","ear","tool","near"):
            self.begin("prepare",a,b,5.)
            return "lean",_pose(22.,.32,strength),None
        if role=="tell" and (self.topic in ("aside","prepare","close") or before=="setup"):
            self.begin("aside",a,b,4.)
            director.anchor=b
            return "confide",_pose(70.,.74,strength),None
        if self.topic=="care" and role in ("action","check"):
            # A check during treatment belongs at the working ear. A check
            # in isolation never starts a treatment.
            self.until = min(b+5.,self.started+15.)
            director.until, director.anchor = b+2.4,b
            if previous[0]>65 and role=="check":
                return "check_in",_pose(67.,.66,strength,3),None
            return "ear_care",_pose(64.,.67,strength,6),None
        if role=="reading":
            if before=="reading":
                return "hold",previous,None
            self.reset()
            director.until = director.last_ear = director.anchor = -100.
            return "withdraw",(0.,0.),None
        if role=="rest":
            continuing = self.topic=="rest" or before in ("rest","pillow")
            self.begin("rest",a,b,5.)
            if continuing:
                return "settle",_pose(42.,.51,strength,6),None
            if upcoming=="rest":
                return "settle",_pose(19.,.27,strength,4),None
        if role=="check" and not self.topic and action=="ear_care" and previous[0]<20:
            return "front",(0.,0.),None
        if self.topic in ("care","aside","close","rest") and previous[0]>25 and cue.kind!="shy":
            # Decay over real time, not a number of lines. A short reply
            # cannot keep the speaker at the ear forever.
            remaining = min(self.until, self.started+15.)
            if remaining>a and (role in ("action","check","tell") or b-a<=3.6):
                return "continue_near",(previous[0]*.95,previous[1]*.94),remaining
            self.reset()
            director.until=-100.
            return "withdraw",(10.,.1),None
        if action in ("linger","cross","hold","ear_care","release","approach") or cue.kind=="shy":
            return action,pose,expires
        if upcoming in ("ear","tool","hush","near") and b-a<=4.5 and not bits & SCENE_MASKS[-1]:
            return "anticipate",_pose(16.,.21,strength,5),None
        if cue.kind=="care":
            return "care",_pose(13.,.18,strength,4),None
        # A cluster of earlier cues can support a gentle lean. Elapsed
        # time or a pause alone never moves the speaker to an ear.
        if i and strength>.5 and (
                (before in ("action","check","setup","rest","pillow","tell") and
                 role in ("action","setup","tell","rest","check")) or
                (bits & (SCENE_MASKS[4]|SCENE_MASKS[5]|SCENE_MASKS[11]) and upcoming)):
            return "incline",(4.+12.*strength,.04+.16*strength),None
        return action,pose,expires


# Ridge logistic fit. Per-recording offsets are excluded.
COEF = (
    -0.679935, 0.207462, 0.162088, -0.010373, -0.006024, -0.184639,
    0.078795, 0.103588, 0.090232, -0.265961, -0.023779, -0.084001,
    0.123640, -0.191758, -0.158055, 0.480600, 0.321244, -0.132620,
    -0.035195, -0.655732, 0.049458, 0.320000, 0.281368, -0.478807,
    -0.194997, -0.217073, 0.218642, -0.250138, -0.490809, 0.030796,
    0.080330, -0.206654, -0.284926, -0.384507, -0.055374, 0.018767,
    0.136974, -0.294158, -0.018614, -0.036956, 0.027345, -0.367287,
    -0.295927, 0.608393, -0.337490, -0.006961, 0.283162, 0.248298,
)

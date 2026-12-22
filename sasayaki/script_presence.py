"""Script-local affect and small changes in head and upper-body posture."""
from dataclasses import dataclass
from math import exp
import re

import numpy as np

from .dialogue import classify, folded
from .gesture import _DENIED, _HOLD
from .script_sync import HZ

# Mood half-life (seconds), signed depth at the crest, body yaw in degrees,
# maximum off-axis high-frequency attenuation in dB, crest in voiced time.
_PROFILES = {
    "shy":    (4.1, -.047, -2.3, 1.30, .57),
    "joy":    (3.4,  .036,  2.2,  .74, .37),
    "care":   (6.6,  .041,  1.8,  .69, .60),
    "sleepy": (7.2,  .023,  1.1,  .54, .72),
    "secret": (5.2,  .031,  1.4,  .79, .58),
    "warm":   (5.6,  .029,  1.6,  .73, .55),
}
_NAMES = dict(shy="照れ", joy="喜び", care="気遣い", sleepy="眠気", secret="内緒話", warm="親しみ")
_SCENE = {"nursing":"care", "comfort":"care", "private":"secret", "sleep":"sleepy"}
_BREAK = re.compile(r"話題|それはさておき|普通に戻|仕事の話|ところで|そういえば|天気|明日の予定|"
                    r"操作方法|設定|録音|調べて|真面目な話|違う話|買い物|今何時|何時に|やめて|やめよう")
_DENY = re.compile(r"じゃな|ではな|しなくていい|しないで|ないよ|わけじゃ|とは違|どころじゃ|したくない|"
                   r"ないでほしい|くありません|くない|くなかった|って言|と言った|と言われ|という意味|[「『“\"]")
_HAPPY = re.compile(r"(?:嬉|うれ)し(?:い|かった|くて)|やった[ね!]|よかったね|おめでとう|楽しみだね")
_KIND = re.compile(r"無理しなくて|大変だったね|そばにいる|心配して|休んでね|大丈夫だよ|つらかったね|お疲れ")
_WARM = re.compile(r"大好き|好きだよ|会いたかった|一緒にいよう|ありがとう[ね。!]|安心した")
_ACK = re.compile(r"^(?:ええ|うん|ううん|そう|そっか|ほんと|本当|あの|ねえ|ん[ー〜]|だよね|"
                  r"それで|ふふ|もちろん|まだ|もう少し|大丈夫|いいよ|うれし|嬉し|でもね|ありがとう)")


@dataclass(frozen=True)
class Feeling:
    mood: str = ""
    strength: float = 0.
    warmth: float = 0.
    fresh: bool = False

    def describe(self):
        if not self.mood:
            return {}
        return dict(emotion=self.mood, emotionLevel=round(self.strength, 3),
                    closeness=round(self.warmth, 3), carried=not self.fresh)


def _emotion(text, step, entering):
    mood = classify("", text, "", False)
    if mood in ("shy", "sleepy", "care", "joy", "secret"):
        return mood
    if mood == "praise" or _KIND.search(text):
        return "care"
    if _HAPPY.search(text):
        return "joy"
    if _WARM.search(text):
        return "warm"
    if step.action in ("approach", "resume") or (entering and step.action == "work"):
        return _SCENE.get(step.scene, "")
    return ""


def feelings(lines, cues, steps, times):
    """Each pass starts neutral. Acknowledgements never extend the deadline."""
    state = Feeling()
    anchor, last, last_scene = -100., -100., ""
    result = []
    for line, cue, step, (a,b) in zip(lines, cues, steps, times, strict=True):
        text = folded(line["text"])
        entering = step.scene != last_scene
        if (a-last > 2.5 or a < last or a-anchor > 12 or
                (entering and last_scene not in ("", "chat") and step.scene != "chat")):
            state = Feeling()
        blocked = (cue.beat is None or cue.beat in ("fixed","end","mention","omit")
                   or cue.signal[2] or cue.events or cue.kind in ("hold","contact","kiss")
                   or step.scene == "explicit" or step.action in ("leave","fetch","away","prepare")
                   or _HOLD.search(text) or _BREAK.search(text) or _DENIED.search(text)
                   or _DENY.search(text) or re.search(r"ません|くもな|くはな|らしい|そうですか|と聞いた",text))
        if blocked:
            state = Feeling()
        else:
            mood = _emotion(text, step, entering) or ("secret" if cue.beat == "hush" else "")
            since = max(0., a-anchor)
            if mood:
                # Warmth builds over related utterances and outlasts a brief
                # blush. A repeated scene label cannot build unlimited depth.
                residual = state.warmth*exp(-max(0., a-last)/7)
                warmth = .52 + .30*residual if mood != "shy" else .23 + .55*residual
                state = Feeling(mood, 1., warmth, True)
                anchor = b
            elif (state.mood and b-a <= 5 and b-anchor <= 13 and
                  (step.action in ("stay","check","maintain","work","ask","nestle","snug","resting") or _ACK.search(text)
                   or cue.beat in ("check","tell"))):
                half = _PROFILES[state.mood][0]
                strength = .87 * 2**(-(since + .45*(b-a))/half)
                gap = max(a,last)-last
                warmth = state.warmth * 2**(-(gap+b-a)/10)
                state = Feeling(state.mood, strength, warmth) if strength >= .14 else Feeling()
            else:
                state = Feeling()
        result.append(state)
        last, last_scene = b, step.scene
    return result


def posture(state, step, kind, pose):
    """Only bridge frontal dialogue. Never add an ear visit or undo a release."""
    if (not state.mood or step.scene != "chat" or step.action != "pass"
            or kind not in ("front", "incline", "care", "shy") or pose[0] > 19):
        return pose
    if state.mood == "shy":
        return (max(10.*state.strength, pose[0]), -.12*state.strength+.05*state.warmth)
    # Decay in seconds, independent of how the author split the dialogue.
    bearing = 11.*state.strength + 4.*state.warmth
    depth = .115*state.strength + .115*state.warmth
    return max(pose[0], bearing), max(pose[1], depth)


def _curve(u):
    v = u.clip(0.,1.)
    return v*v*(3-2*v)


def animate(angle, depth, rows, states):
    """Add at most one nonperiodic gesture per phrase on the common clock.

    Face direction changes articulation radiance, independently of location.
    The head and torso settle at slightly different times.
    """
    face = np.zeros(len(angle), dtype="f")
    next_motion = 0
    for row, state in zip(rows, states, strict=True):
        # A task can involve small physical adjustments without implying a
        # change of feeling. Do not invent a mood for these unmarked lines.
        working = row.get("scene") in ("ear", "massage") and row.get("phase") in ("work", "check")
        if not state.mood and not working:
            continue
        row.update(state.describe())
        a = round(row.get("onsetSec",row["startSec"])*HZ)
        b = round(row.get("tailEndSec",row["endSec"])*HZ)
        if a < next_motion or b-a < 52 or row["cue"] in ("hold","cross","release"):
            continue
        # Don't place a second gesture over an existing entrance or pause.
        if "motionWindowSec" in row:
            a = max(a, round(row["motionWindowSec"][1]*HZ)+9)
        if "pauseSec" in row:
            l,r = (round(t*HZ) for t in row["pauseSec"])
            if a < r:
                if l-a > b-r and state.mood in ("joy","shy"):
                    b = l
                else:
                    a = r
        if b-a < 52:
            continue
        _, push, yaw, loss, focus = _PROFILES[state.mood or "care"]
        mid = a + round((b-a)*focus)
        lo,hi = max(a,mid-105), min(b,mid+137)
        # Trim an entrance or exit rather than turning through it. Keep
        # only the continuous plateau around the selected voiced crest.
        steady = ((np.abs(angle[lo:hi]-angle[mid]) <= 3.5)
                  & (np.abs(depth[lo:hi]-depth[mid]) <= .065)
                  & (np.abs(angle[lo:hi]) >= 2.5))
        if not steady[mid-lo]:
            continue
        before = np.flatnonzero(~steady[:mid-lo])
        after = np.flatnonzero(~steady[mid-lo:])
        if before.size:
            lo += int(before[-1])+1
        if after.size:
            hi = mid+int(after[0])
        duration = hi-lo
        if duration < 52 or min(mid-lo,hi-1-mid) < .21*duration:
            continue
        sl = slice(lo,hi)
        mag = np.abs(angle[sl])
        scale = min(1., duration/120)*(state.strength if state.mood else .87)
        if not state.fresh:
            scale *= .65
        # A shy face turns away. For reassurance the mouth turns toward
        # the listener and settles slightly off axis after the voiced crest.
        t = np.arange(duration)/(duration-1)
        crest = (mid-lo)/(duration-1)
        pivot = crest-.09 if state.mood == "shy" else min(.87,crest+.21)
        swivel = _curve(t/pivot)*_curve((1-t)/(1-pivot))
        weight = _curve(t/crest)*_curve((1-t)/(1-crest))
        # No swinging around the head. At an ear the source stays on that ear.
        scale *= min(1.,float(mag.min())/7)
        offset = weight*(yaw*scale)
        angle[sl] += np.sign(angle[sl])*offset
        depth[sl] += push*scale*weight
        face[sl] = loss*scale*swivel
        start, end = (round(row[k]*HZ) for k in ("startSec","endSec"))
        peak = start + int(np.argmax(abs(angle[start:end])))
        row.update(turnDb=round(float(face[sl].max()),3), swayDeg=round(yaw*scale,3),
                   degrees=round(float(angle[peak]),2), depth=round(float(depth[peak]),3))
        next_motion = hi + (115 if state.mood in ("care","sleepy") else 75)
    return face if face.any() else None


# Triangular low pass, exact DC gain and nonnegative magnitude response.
_OFF_AXIS = np.array([1,2,3,4,3,2,1],dtype="f")/16


def directivity(dry, gain):
    """Subtle off-axis roll-off. Symmetric seven taps, no delay or pitch shift."""
    low = np.convolve(dry, _OFF_AXIS,"same")
    dry += (low-dry)*gain

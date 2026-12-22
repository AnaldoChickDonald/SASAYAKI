"""Offline script direction. Nothing in the script is executed or spoken."""
import re
from dataclasses import dataclass

import numpy as np

from . import kiss
from .dialogue import classify
from .gesture import is_secret
from .dsp import RATE
from .script_context import Director, intent, CROSS
from .script_flow import Flow, role
from .script_sync import HZ, align, describe, measure, stage_motion


# Stage directions, never free dialogue. A soft tag describes delivery,
# whereas a contact cue describes an event *within* that delivery.
_TOKEN = re.compile(r"<[^<>]{1,120}>|\[[^\[\]]{1,240}\]|【[^【】]{1,240}】")
_CONTACT = re.compile(r"\b(?:kiss(?:es|ing)?|smooch(?:es|ing)?|lip[- ]?smack(?:ing)?|"
                      r"ear[- ]?lick(?:ing)?|wet (?:mouth|sucking)|tongue sounds?|mouth sounds?)\b"
                      r"|キス(?:音)?|口づけ|くちづけ|チュッ?|リップノイズ|唇の音|耳[舐な]め|ちゅっ?|💋|👅", re.I)
_WHISPER = re.compile(r"\bwhisper(?:ing|ed)?\b|囁|ささや|耳元|👂", re.I)
_BREATH = re.compile(r"\b(?:inhale|exhale|breathing|sigh|breath)\b|吐息|深呼吸|息を(?:吸|吐)|ため息", re.I)
_CLOSE = re.compile(r"\b(?:intimate|close[- ]?mic|breathy|hushed)\b|息多め|寄り添", re.I)
_SOFT = re.compile(r"\bsoft\b|小声|優しく", re.I)
_NEG = re.compile(r"\b(?:not|no|without|avoid)\b|禁止|なし|しない", re.I)
_HOLD = re.compile(r"近[づ付]かないで|離れないで|動かないで|そのままの位置")
_POSES = {"front": (0., 0.), "care": (14., .18), "shy": (10., -.12),
          "soft": (15., .23), "intimate": (19., .36), "prepare": (48., .56),
          "kiss": (20., .63),
          "breath": (43., .51), "whisper": (76., .79), "contact": (86., .94)}


@dataclass(frozen=True)
class Cue:
    kind: str
    # Relative position of an embedded event, not phoneme-level alignment.
    events: tuple = ()
    signal: tuple = ()
    beat: str | None = None
    # One for an isolated take or one per embedded contact (including non-kisses).
    kisses: tuple = ()
    whispered: bool = False


def interpret(line, *, classic=False):
    cue = _delivery(line)
    if classic:
        return cue
    text = line["text"]
    tags = " ".join(tag[1:-1] for tag in _TOKEN.findall(text)
                    if not tag.startswith("</") and not _NEG.search(tag))
    effect = str(line.get("id","")).replace("_"," ") if line.get("nonverbal") else ""
    plain = _TOKEN.sub("", text)
    signal = intent(plain, tags, effect)
    # Keep authored performance and effects on the established tag path.
    hint = line.get("instructions", "")
    directed = any(pattern.search(hint) for pattern in
                   (_SOFT, _CLOSE, _WHISPER, _BREATH, _CONTACT, _NEG))
    beat = None if (_TOKEN.search(text) or directed or line.get("nonverbal")) else role(plain)
    if beat in ("mention","omit","fixed","end"):
        signal = (0, "release" if beat=="end" else "skip", "")
    return Cue(cue.kind, cue.events, signal, beat, cue.kisses, cue.whispered)


def _delivery(line):
    text = line["text"]
    tags, events, sounds = [], [], []
    weight = 0
    for frag in re.split("(" + _TOKEN.pattern + ")", text):
        if not _TOKEN.fullmatch(frag):
            weight += len(re.sub(r"\s", "", frag))
            continue
        tag = frag[1:-1].strip()
        if tag.startswith("/") or _NEG.search(tag):
            continue
        tags.append(tag)
        if _CONTACT.search(tag):
            events.append(weight + 1)
            sounds.append(tag)
            weight += 2
        elif _BREATH.search(tag) or "pause" in tag.lower():
            weight += 2
    plain = _TOKEN.sub("", text).strip()
    desc = " ".join(tags)
    # Instructions are weaker than a native delivery tag. In particular
    # "soft whisper-like" in a voice description is not a whisper switch.
    hint = line.get("instructions", "")
    if _NEG.search(hint):
        hint = ""
    if _HOLD.search(plain) or re.search(r"耳(?:元|もと)で(?:話し|ささや|囁)か?ないで", plain):
        return Cue("hold")
    effect = str(line.get("id", "")).replace("_", " ").replace("-", " ") if line.get("nonverbal") else ""
    isolated = events and len(re.sub(r"[\s。、…！？!?.]", "", plain)) <= 2
    if isolated or (line.get("nonverbal") and any(_CONTACT.search(t) for t in (desc, hint, effect))):
        # An isolated kiss doesn't specify an ear. A simultaneous whisper
        # or an established ear position takes precedence.
        label = desc+" "+effect
        if not _CONTACT.search(label):
            label = hint
        where = kiss.target(label, bool(_WHISPER.search(label)))
        return Cue("contact" if where in (None,"ear") else "kiss",
                   kisses=(where,) if where else ())
    delivery = desc if _SOFT.search(desc) or _WHISPER.search(desc) else hint
    if _WHISPER.search(delivery) or is_secret(plain):
        kind = "whisper"
    elif _BREATH.search(desc) or (line.get("nonverbal") and _BREATH.search(hint+" "+effect)):
        kind = "breath"
    elif _SOFT.search(delivery) and re.search(r"耳(?:元|もと)で(?:そっと)?(?:話す|話し|ささや|囁)", plain):
        kind = "whisper"
    elif _CLOSE.search(desc) or (_SOFT.search(delivery) and _CLOSE.search(hint)):
        kind = "intimate"
    elif _SOFT.search(delivery):
        kind = "soft"
    elif line.get("nonverbal") or line.get("continue_from") and len(plain) <= 8:
        kind = "hold"
    else:
        mood = classify("", plain, "", False)
        kind = ("shy" if mood == "shy" else "care" if mood in
                ("care", "praise", "sleepy", "joy", "call", "tease") else "front")
    return Cue(kind, tuple(v/max(1, weight) for v in events),
               whispered=kind == "whisper" and (bool(_WHISPER.search(delivery)) or not is_secret(plain)),
               kisses=tuple(kiss.target(tag, kind=="whisper") for tag in sounds))


def _smooth(values):
    # One filter across the entire work, including pauses and crossfades.
    # A smooth symmetric kernel starts a gesture before the sound itself.
    n = 42
    window = np.hanning(2*n+1)
    return np.convolve(np.pad(values, n, mode="edge"), window/window.sum(), "valid")


def plan(spans, size, side, audio=None, *, steps=None, sync=True, expression=None):
    """spans are (clip id, start frame, end frame, Cue), on the master clock."""
    if side not in ("left", "right"):
        raise ValueError("side must be left or right")
    n = int(np.ceil(size*HZ/RATE)) + 1
    track = np.zeros((n, 2))
    touch = np.zeros(n)
    ear_touch = np.zeros(n)
    contacts = []
    report = []
    # Lead into an early named side from that side of front, avoiding a
    # gratuitous crossing from the default when the opening is still neutral.
    for _, start, _, cue in spans[:3]:
        if start > 7*RATE or not cue.signal:
            break
        target = cue.signal[2]
        if target in ("left","right"):
            side = target
            break
        if cue.kind not in ("front","care","soft","intimate") or cue.signal[1]:
            break
    director = Director(side)
    flow = Flow(spans, RATE) if any(c.beat is not None for _,_,_,c in spans) else None
    sign = -1 if side == "left" else 1
    crossings = []
    previous = (0., 0.)
    last = 0
    use_audio = sync and steps is not None and audio is not None
    prior = None
    for i, (key, start, end, cue) in enumerate(spans):
        a, b = round(start*HZ/RATE), round(end*HZ/RATE)
        if a-last > 250:
            track[last:last+50] = sign*previous[0], previous[1]
            previous = (0., 0.)
        kind = cue.kind
        if i+1 < len(spans):
            _, upcoming, _, nxt = spans[i+1]
            if (kind in ("intimate", "breath") and upcoming-end < RATE
                    and nxt.kind in ("whisper", "contact")):
                kind = "prepare"
        pose = previous if kind == "hold" else _POSES[kind]
        if previous[0] >= 66:
            if kind == "kiss":
                pose = _POSES["contact"]
            elif cue.kind in ("breath", "intimate", "soft"):
                # Avoid bouncing to center between asides.
                pose = (69., .68)
            elif cue.kind == "whisper":
                pose = (79., .80)
        expires = None
        if cue.signal:
            action, override, expires, _ = director.decide(cue, start/RATE, end/RATE, previous)
            if action:
                kind = action
            if override is not None:
                pose = override
            if kind == "cross" and previous[0] and pose[0] == 0.:
                pose = (44.,.52)
        if flow is not None:
            kind, pose, expires = flow.apply(i, cue, kind, pose, expires, previous, director)
        if steps is not None:
            from .staging import refine
            step = steps[i]
            if step.action in ("fetch", "leave", "away") and flow:
                flow.reset()
            kind, pose, expires = refine(step, kind, pose, expires, previous, director,
                                          end/RATE, flow.weights[i] if flow else .5)
        if expression is not None:
            from .script_presence import posture
            pose = posture(expression[i], steps[i], kind, pose)
        # Lock the bearing of a continuing ear scene. Explicit cheek, neck
        # and lip directions can override it locally without switching sides.
        new_sign = -1 if director.side == "left" else 1
        at_ear = previous[0] >= 66 and sign == new_sign
        if not cue.events and kind in ("kiss","contact","ear_effect") and (cue.kisses or kind=="kiss"):
            where = cue.kisses[0] if cue.kisses else "auto"
            az = kiss.bearing(where, new_sign, at_ear)
            if az is None and at_ear:
                pose = previous[0], max(previous[1], .94)
            elif az is not None:
                contacts.append((a, max(a,b-1), az))
        # Full contact takes have a short lead-in even when the take is brief.
        # A separate depth envelope keeps the side stable for embedded sounds.
        left = max(0, a-32) if kind in ("contact", "kiss", "ear_effect") else a
        if i == 0 and kind in ("soft", "intimate", "care", "shy", "prepare", "breath"):
            left += min(25, (b-a)//4)
        if left > last and a-last <= 250:
            track[last:left] = sign*previous[0], previous[1]
        track[left:b] = new_sign*pose[0], pose[1]
        glide = kind in ("lean","anticipate","tend","ear_care","confide","settle","withdraw","release")
        if steps is not None and steps[i].action in ("work","resume","fetch","check","maintain","approach","prepare"):
            glide = True
        ramp = 0
        if cue.beat is not None and sign == new_sign and glide:
            # Spread a large change over the opening of the actual line,
            # while leaving enough time at the destination for the last words.
            ramp = min(round(.38*(b-left)), round(25+abs(previous[0]-pose[0])))
            if ramp > 1:
                u = np.linspace(0.,1.,ramp)[:,None]
                base = np.array([sign*previous[0],previous[1]])
                track[left:left+ramp] = base + u*u*(3-2*u)*(track[left]-base)
        if sign != new_sign and previous[0] and pose[0]:
            # Keep old and new ears separate. Recede through front, with
            # some preparation before the line and no added time.
            length = round(CROSS*HZ)
            lo = max(0, a-length//3, crossings[-1][1] if crossings else 0)
            hi = min(b, lo+length)
            if hi > lo:
                crossings.append((lo,hi))
        phrase = measure(audio, start, end) if use_audio else None
        notes = describe(phrase)
        special = "farewell" if steps and steps[i].farewell and kind == "release" else kind
        if (steps and special in ("ask", "nestle", "snug", "resting", "farewell")
                and sign == new_sign and left == a and not cue.events and not (i and spans[i-1][3].events)):
            stage_motion(track, a, b, last, np.array([sign*previous[0], previous[1]]),
                         np.array([sign*pose[0], pose[1]]), phrase, prior, special, notes)
        elif (phrase and sign == new_sign and left == a and expires is None
                and not cue.events and (kind not in ("breath","prepare") or phrase.breath) and
                not (i and spans[i-1][3].events) and
                (not crossings or a-120 >= crossings[-1][1])):
            align(track, a, b, last, np.array([sign*previous[0], previous[1]]),
                  np.array([sign*pose[0], pose[1]]), phrase, prior, kind, ramp, notes)
        prior = phrase
        sign = new_sign
        if expires is not None:
            k = min(b,max(left,round(expires*HZ)))
            if k < b:
                pose = _POSES["soft"] if cue.kind in ("soft","intimate") else _POSES["front"]
                track[k:b] = sign*pose[0],pose[1]
        # Grow a small amount closer through a quiet sustained whisper.
        # Preserve that depth over a sequence of short countdown clips.
        if kind == "whisper" and b-left > 100 and previous[0] < 66 and "sync" not in notes:
            track[left:b,1] = np.linspace(.71, pose[1], b-left)
        if cue.events:
            ticks = np.arange(a,b)
            if audio is not None and b-a > 1:
                # Ignore long leading/trailing silence and pauses when
                # estimating a tag's location within a take.
                step = RATE//HZ
                chunk = audio[start:end]
                chunks = len(chunk)//step
                if chunks:
                    rms2 = np.mean(chunk[:chunks*step].reshape(-1,step)**2,axis=1)
                    active = np.flatnonzero(rms2 > np.max(rms2)*.0001)
                    if active.size:
                        ticks = a + active
            for index, fraction in enumerate(cue.events):
                mid = ticks[round((len(ticks)-1)*fraction)] if len(ticks) else a
                where = cue.kisses[index] if cue.kisses else None
                az = kiss.bearing(where, new_sign, pose[0]>=66 or kind=="whisper")
                if pose[0]<66 and (where=="ear" or (where=="auto" and at_ear and mid-a<=45)):
                    # An opening kiss still belongs to the preceding whisper.
                    az = new_sign*(previous[0] if at_ear else 82.)
                if az is not None:
                    contacts.append((max(a,mid-14), min(b-1,mid+14), az))
                else:
                    envelope = ear_touch if where else touch
                    envelope[max(0,mid-28):mid+28] = 1.
        previous, last = pose, b
        report.append(dict(id=key, startSec=round(start/RATE, 5), endSec=round(end/RATE, 5),
                           cue=kind, accents=len(cue.events), **notes))
    track[last:] = sign*previous[0],previous[1]
    for lo,hi in crossings:
        v = np.linspace(0,1,hi-lo)
        left, right = track[lo].copy(), track[hi-1].copy()
        w = (v*v*(3-2*v))[:,None]
        track[lo:hi] = left*(1-w) + right*w
        track[lo:hi,1] *= (2*w[:,0]-1)**2
    amount = _smooth(touch)
    angle, near = (_smooth(v) for v in track.T)
    # Contact alone does not imply an ear. Within a soft line keep the
    # existing bearing, adding mainly depth; in a whisper stay at that ear.
    direction = np.where(angle == 0, -1 if side=="left" else 1, np.sign(angle))
    angle += direction*amount*np.minimum(8., 86.-abs(angle))
    if ear_touch.any():
        amount = _smooth(np.maximum(touch, ear_touch))
    near += amount*np.minimum(.26, .94-near)
    kiss.focus(angle, near, contacts)
    for row in report:
        a, b = [round(row[k]*HZ) for k in ("startSec","endSec")]
        j = a + int(np.argmax(abs(angle[a:max(a+1,b)])))
        row.update(degrees=round(float(angle[j]), 2), depth=round(float(near[j]), 3))
    return angle, near, report

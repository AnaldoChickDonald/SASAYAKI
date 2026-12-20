"""Small character-specific distance gestures. Never change the voice model."""
import re

from .gesture import (_AFTERGLOW, _CHANGE, _NORMAL_VOICE, _ambiguous, _CUES,
                      blocks_gesture, follow_up)


CHARACTERS = ("Natural", "Shy", "Cheerful", "Gentle", "Intimate")
FADE = {
    _AFTERGLOW["shy"]: "はにかんだ表情をかすかに残し、普段の声に戻る。",
    _AFTERGLOW["happy"]: "ほのかに微笑んで、いつもの調子で話す。",
    _AFTERGLOW["sleepy"]: "ゆったりと、自然な声で。",
    _AFTERGLOW["care"]: "ほんの少し優しく、自然な口調で。",
    _AFTERGLOW["serious"]: "静かに、普段の調子で話す。",
}


def character_name(value):
    if isinstance(value, str):
        for name in CHARACTERS:
            if value.strip().casefold() == name.casefold():
                return name
    raise ValueError("Unknown character preset")


# Only carry across short acknowledgements and explicit continuations.
_MORE = re.compile(r"(?:それでね|続きはね|実はね|それからね|続きなんだけど|もう一つだけ|あとね|"
                   r"私もだよ|私もそう思う|そう言ってくれてありがとう|こちらこそありがとう|"
                   r"約束だよ|二人だけだよ|誰にも言わないでね)[、…。！!〜ー\s]*")
_PREFIX = re.compile(r"^(?:うん|そうだね|ええ|ふふ)[、…\s]+")


def continues(reply, request):
    if (not reply or len(reply) > 32 or len(request) > 36
            or any(_CHANGE.search(t) or _ambiguous(t) or _NORMAL_VOICE.search(t)
                   for t in (reply, request)) or blocks_gesture(request)):
        return False
    line = _PREFIX.sub("", reply.strip())
    return bool(follow_up(line, "") or _MORE.fullmatch(line)
                or re.fullmatch(r"(?:それでね|続きはね|実はね|あとね|それからね)、.{1,22}", line))


def character_cue(name, cue, reply, request):
    if (name == "Natural" or cue or not reply or _ambiguous(reply)
            or blocks_gesture(request) or _CHANGE.search(request) or _CHANGE.search(reply)):
        return cue
    mood = next((key for key, pattern in _CUES if pattern.search(reply)), "")
    if name == "Cheerful" and mood == "happy":
        return "lean_in"
    if name == "Gentle" and mood == "care":
        return "lean_in"
    if name == "Intimate" and mood in ("care", "happy"):
        return "lean_in"
    return cue


# Maximum distance change, time to complete the gesture, subtle secondary motion.
PROFILES = {
    "Natural": (1., 1., 2.6, 0.),
    "Shy": (.7, 1.4, 2.3, -.028),
    "Cheerful": (1.25, .8, 1.8, .036),
    "Gentle": (.8, .7, 3.6, .018),
    "Intimate": (1.45, .6, 3.1, .032),
}

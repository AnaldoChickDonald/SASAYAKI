"""Read-only performance cues for live speech. Never strip tags from TTS input."""
import re

from sasayaki.gesture import _NORMAL_VOICE, blocks_gesture

# Only named performance cues count. In particular, an ordinary word in a
# conversation, an attribute value or a closing tag cannot start a movement.
_NAME = r"(?:whisper(?:ed|ing)?|囁き(?:声)?|ささやき(?:声)?)"
_TAG = re.compile(rf"\[\s*{_NAME}\s*\]|【\s*{_NAME}\s*】|<\s*{_NAME}\s*>", re.I)
_MARKUP = re.compile(r"<[^<>]{1,120}>|\[[^\[\]]{1,240}\]|【[^【】]{1,240}】")
_STYLE = re.compile(r"\bwhisper(?:ing|ed)?\b|(?:囁|ささや)(?:き(?:声)?|いて|く)|ひそひそ声", re.I)
_NEG = re.compile(r"\b(?:not|no|without|avoid|never|don't|non)\b|禁止|なし|しない|ではなく|じゃなく", re.I)
# Contact may be the entire utterance or mixed with dialogue. A live reply
# has no timestamps for separating a mouth sound from a spoken whisper.
_CONTACT = re.compile(
    r"kiss|smooch|lip[-_ ]?smack|mouth[-_ ]?sound|ear[-_ ]?lick|mwah|"
    r"(?<!テ)キス|きす(?:して|する|音)|口[づ付]け|くちづけ|[ちチ][ゅュ](?![うウ][いイ])|"
    r"リップノイズ|唇の音|耳[な舐]め|💋|👄|👅", re.I)
_MENTION = re.compile(r"""[「『“"'‘]|\x60|タグ|という意味|って何|とは何|って言|という言葉|と書|を入力|の例|サンプル""")
_STOP = re.compile(r"動かない|離れ|近[づ付]かない|そのまま|正面|真ん中|距離を保|やめて|やめよう|おしまい")
_SPEECH = re.compile(r"[ぁ-んァ-ヶ一-龥a-zA-Z0-9]")


def motion_hint(reply, instructions="", *, request="", listener=""):
    """Return an existing gesture hint, without changing text or acting."""
    style = instructions if isinstance(instructions, str) else ""
    match = _TAG.search(reply)
    if not match and not _STYLE.search(style):
        return "auto"
    if match and match[0].startswith("<"):
        # Do not act on an unclosed XML fragment or an empty whisper span.
        close = re.search(r"</\s*" + re.escape(match[0][1:-1].strip()) + r"\s*>",
                          reply[match.end():], re.I)
        if not close or not _SPEECH.search(_MARKUP.sub("", reply[match.end():match.end()+close.start()])):
            return "still"
    if match and not _SPEECH.search(_MARKUP.sub("", reply[match.end():])):
        return "still"
    words = _MARKUP.sub("", reply)
    if (not _SPEECH.search(words) or _MENTION.search(words)
            or re.fullmatch(r"[んンっッぁァぅゥー〜～…、。！？!?.\s]+", words)
            or _NEG.search(style) or _NORMAL_VOICE.search(style)
            or _NORMAL_VOICE.search(words) or _STOP.search(words)
            or any(_CONTACT.search(s) for s in (reply, style, request, listener))
            or any(_STOP.search(s) or _NORMAL_VOICE.search(s) or blocks_gesture(s)
                   for s in (request, listener))):
        return "still"
    return "secret"

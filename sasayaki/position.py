"""Local, deterministic placement and end-of-turn cues for Japanese voice calls."""
import re
from typing import NamedTuple


class Move(NamedTuple):
    kind: str
    side: str = ""


_SIDE = r"(?P<side>左|右)(?:の)?(?P<ear>お?耳(?:元|もと|の耳元)?(?:のそば|の近く)?)?(?:側|隣|の方|ほう|のほう)?"
_ASK = (r"(?:きて|来て|みて|み)?(?:もらえ(?:る|ますか|ないかな)|くれ(?:る|ますか|ないかな)|"
        r"ほしい|欲しい|ください|下さい|お願い(?:します)?)?(?:な|ね|よ|かな|なあ|です)?")
_VOICE = r"(?:話して|喋って|しゃべって|囁いて|ささやいて|吹きかけて)"
_NEAR = r"(?:近[づ付]いて|近[づ付]けて|近寄って|寄って|近く(?:に|へ)?(?:来て|きて|寄って))"
_TRAVEL = r"(?:来て|きて|行って|いって|戻って|戻して|移動して(?:来て|きて)?|回り込んで|回って)"
_DIRECTION = re.compile(
    _SIDE + r"(?:で|に|から|へ|まで|の方で|の方に)?も?、?(?:もう少し|ちょっと|そっと|優しく|少しずつ|ゆっくり)?"
    r"(?P<action>(?:(?:来て|きて)、?(?:そっと|優しく)?)?" + _VOICE + "|" + _NEAR + "|" + _TRAVEL
    + r"|変えて|して|お願い(?:します)?)" + _ASK + "$")
_WHISPER_REQUEST = re.compile(
    r"(?:(?:ねえ|じゃあ|今度は|次は|もう一度|もう一回|ちょっと|少し|そっと|優しく|やさしく|小さく|ゆっくり|もっと|"
    r"小さ(?:な|い)声で|小声で|ひそひそ(?:声)?で|静かに|こっそり)、?)*"
    r"(?:(?P<side>左|右|反対)(?:の)?(?:お?耳(?:元|もと)?)?(?:で|から|に)、?)?"
    r"(?:(?:そっと|優しく|小さな声で|小声で|もう一回)、?)*"
    r"(?:耳(?:元|もと)で、?)?"
    r"(?:(?:(?:「[^「」『』]{1,32}」|『[^「」『』]{1,32}』)(?:って|と)|[^。！？!?、。「」『』]{1,24}って)"
    r"、?(?:そっと|優しく|やさしく|小声で|小さな声で)?、?)?"
    r"(?:(?:囁|ささや)いて|(?:(?:囁|ささや)(?:き声で|くように)|ひそひそ声で)(?:話して|言って|喋って))"
    + _ASK + r"(?:んだけど|んですが)?$")


def _whisper_placement(body):
    # Only a complete request. Quoted content must be followed by an actual
    # whisper command and cannot supply a placement instruction itself.
    if len(body) > 100 or re.search(r"そのまま|正面|真ん中|離れ|動か|ないで|やめ|待って|嫌|普通の声|近づか|言われ|聞いた|禁止|止め|やだ|ほしくな", body):
        return None
    match = _WHISPER_REQUEST.fullmatch(body)
    if match:
        side = match["side"]
        return Move("ear", "opposite" if side == "反対" else side or "")


_EAR = re.compile(r"(?:(?:お?耳(?:元|もと)で|近くで)(?:そっと|優しく)?(?:囁いて|ささやいて)|"
                  r"耳(?:元|もと)(?:で" + _VOICE + r"|(?:に|へ)?(?:戻って|戻して|来て|きて))|息[もを]?吹きかけて)" + _ASK + "$")
# A particle or an explicit change cue distinguishes a request from a fragment
# like "えっと、あの左". Match only a whole final clause.
_BRIEF = re.compile(
    r"(?:(?:じゃあ?|では|今度は?|次は?|また|もう一回|もう一度|やっぱり?|今は)、?)*"
    r"(?P<target>左|右|反対(?:側)?|逆(?:側)?|正面|真ん中|耳元|耳もと)"
    r"(?P<detail>の?お?耳(?:元|もと)?|側|隣)?(?P<particle>に|へ|で|から)?"
    r"(?P<ask>お願い(?:します)?|ね)?$")


def _brief_request(last):
    clause = last.rsplit("、", 1)[-1]
    match = _BRIEF.fullmatch(last) or _BRIEF.fullmatch(clause)
    if not match or not (match["particle"] or match["ask"] or match.start("target")):
        return None
    target = match["target"]
    if target in ("正面", "真ん中"):
        return Move("reset")
    if target in ("耳元", "耳もと"):
        return Move("ear")
    side = target if target in ("左", "右") else "opposite"
    kind = "side" if match["detail"] in ("側", "隣") or target.endswith("側") else "ear"
    return Move(kind, side)


_MOVE = re.compile(
    r"(?P<reset>(?:正面|元の(?:位置|距離|場所)|いつもの距離|真ん中)(?:に|へ)?(?:戻って|戻して|来て|きて|お願い)|"
    r"(?:距離|位置)(?:を)?(?:元に)?戻して)|"
    r"(?P<near>" + _NEAR + r"|近くで(?:話して|しゃべって|喋って))|"
    r"(?P<far>離れて|はなれて|下がって|遠ざかって|距離(?:を)?(?:取って|とって|空けて|あけて))")
_TRAIL = re.compile(_SIDE + r"(?:に|へ|で)$")
_END = re.compile(_ASK + "$")
_AWAY = re.compile(
    r"離れ(?:て|た(?:ところ|所|位置|場所)?で?)|はなれて|遠く(?:から|で|に)|"
    r"下がって|距離を?(?:とって|取って|空けて|あけて)|立って|立ったまま")
_STAND_END = re.compile(
    r"(?:(?:" + _VOICE + "|" + _TRAVEL + r"|立って|離れて|下がって|お願い)" + _ASK +
    r"|(?:話す|喋る|しゃべる|立つ)(?:こと)?(?:って|は)?(?:できる|できそう|できますか|出来る|出来そう)(?:かな)?"
    r"|(?:話せる|喋れる|しゃべれる)(?:かな)?|(?:側|隣|横|方|ほう)(?:に|で|から))$")
_STAND_SIDE = re.compile(r"(左|右)(?:の)?(?:側|隣|横|方|ほう|耳(?:元)?)?(?:の側面)?(?:の方|のほう)?(?=に|へ|で|から|、|まで|立って|$)")
_OTHER = re.compile(r"立ち|通り|偏|片|頼|車|画面|マイク|椅子|写真|カメラ|画像|締め切り|スピーカー|ハンドル")
_STOP = re.compile(r"やめ|止めて|待って|禁止|嫌|やだ|ないで|ないよう|なくていい|ほしくない|[「『」』]")


_VIA = re.compile(
    r"(正面|目の前|顔の前|前側|前|背中(?:側)?|背後|後ろ(?:側)?)"
    r"(?:の方|のほう)?(?:を|から|側を)?(?:、|ゆっくり|ぐるっと|そっと|ぐるりと)*"
    r"(?:回|まわ|通|とお|横切|経由|移動)")


def travel_route(text):
    """Direction of transit, distinct from the target ear or a return to center."""
    matches = _VIA.findall(text)
    if matches:
        return "back" if matches[-1].startswith(("背", "後")) else "front"


# Resolve the omitted action in 「耳元で話すことってできる？」.
# Match the entire ending so a recollection, conditional or trailing objection
# cannot be turned into a placement command.
_CAN = r"(?:こと(?:って|は|が|も)?|のは|のって)?(?:できる|出来る|できそう|出来そう|できますか|出来ますか|可能)(?:かな|ですか|の)?"
_FAVOR = (r"(?:もらう|いただく|みる|もらってみる)" + _CAN +
          r"|(?:もらって|くれて)(?:も)?(?:いい|大丈夫)(?:ですか|かな)?|もらえそう(?:ですか|かな)?")
_INDIRECT = re.compile(
    r"(?P<place>(?:反対(?:側)?|左|右)(?:の)?(?:お?耳(?:元|もと)?|側|隣)?|耳元|耳もと|正面|真ん中)"
    r"(?P<particle>で|から|に|へ|まで)も?、?(?:(?:もう一度|もう一回|もう1回|また|そっと|少し|ゆっくり|さっきの話を|今の話を)、?)*"
    r"(?P<action>話して|しゃべって|喋って|囁いて|ささやいて|言って|聞かせて|やって|して|来て|きて|移動して|戻って|近づいて|"
    r"話す|喋る|しゃべる|囁く|ささやく|言う|する|来る|移動する|戻る|近づく|話せる|囁ける|話せますか)"
    r"(?P<ending>" + _FAVOR + "|" + _CAN + "|" + _ASK + r")$")
_VERBS = {"話す":"話して", "しゃべる":"しゃべって", "喋る":"喋って", "言う":"話して",
          "する":"話して", "囁く":"囁いて", "ささやく":"ささやいて", "来る":"来て",
          "移動する":"移動して", "戻る":"戻って", "近づく":"近づいて"}
_RELATIVE_FAVOR = re.compile(
    r"(" + _VOICE + "|" + _NEAR + "|" + _TRAVEL +
    r"|離れて|はなれて|下がって|立って|遠ざかって)(?:" + _FAVOR + r")$")


def _direct_wording(clause):
    match = _INDIRECT.search(clause)
    if not match:
        return _RELATIVE_FAVOR.sub(r"\1", clause)
    place, particle, action, ending = match.groups()
    if action in _VERBS:
        if not re.fullmatch(_CAN, ending):
            return clause
        action = _VERBS[action]
    elif action in ("話せる", "話せますか", "囁ける"):
        action = "囁いて" if action == "囁ける" else "話して"
    elif action in ("して", "言って", "聞かせて", "やって"):
        if particle not in ("で", "から") or "耳" not in place:
            return clause
        action = "話して"
    if place in ("正面", "真ん中"):
        action, particle = "戻って", "に"
    elif place in ("耳元", "耳もと"):
        place, particle = "耳元", "で"
        if action not in ("囁いて", "ささやいて"):
            action = "話して"
    return clause[:match.start()] + place + particle + action


def placement(text):
    body = re.sub(r"\s+", "", text).rstrip("ー〜～っ。！？!?…、")
    if _STOP.search(text):
        if "「" in body or "『" in body:
            return _whisper_placement(body)
        return
    body = re.sub(r"(?<=耳)で内緒話を?して|(?<=耳元)で内緒話を?して", "で囁いて", body)
    parts = re.split(r"[。！？!?]+", body)
    last = parts[-1]
    # Recognizers can split the target off after the request ("近づいて？右耳に").
    tail = _TRAIL.fullmatch(last) if len(parts) > 1 else None
    if tail:
        last = parts[-2]
    if _OTHER.search(last) or re.search("左右|右左|どっち|どちら", last):
        return
    last = _direct_wording(last)
    if not tail and (short := _brief_request(last)):
        return short
    if tail and not re.search(_NEAR, last) and not _AWAY.search(last):
        return _brief_request(parts[-1])
    # Match both orders ("離れて左側で…" and "左側に少し離れて…").
    # Limit this to actual requests, not reports about a prior position.
    if _AWAY.search(last) and _STAND_END.search(last):
        next_ear = _DIRECTION.search(last)
        if next_ear and next_ear["ear"] and "耳から離れて" in last[:next_ear.start()]:
            return Move("ear", next_ear["side"])
        sides = _STAND_SIDE.findall(last)
        if sides:
            return Move("stand", sides[-1])
        if re.search("横に立って|隣に立って|横で話して|隣で話して", last):
            return Move("stand")
    if travel_route(last):
        # "正面を通って左耳へ" and "左耳まで正面を通って移動して".
        destination = re.search(_SIDE + r"(?:へ|に|まで)$", last)
        if destination:
            return Move("ear" if destination["ear"] else "side", destination["side"])
        last = re.sub(_VIA.pattern + r"(?:って|で|して|り|りながら)、?", "", last)
        if short := _brief_request(last):
            return short
    # Spoken check of the app's position control after correcting the direction.
    check = re.search(r"(左|右)の?耳(?:元|もと)って言ったら変わる(?:の)?かな$", last)
    if check:
        return Move("ear", check[1])
    correction = re.search(r"(?:右じゃなくて、?|左じゃなくて、?|今度は|次は)" + _SIDE + r"(?:で|に|から)?$", last)
    if correction:
        return Move("ear" if correction["ear"] else "side", correction["side"])
    opposite = re.search(r"反対(?:側)?(?:の)?(耳(?:元)?)?(?:に|へ|で|から|まで)?(?:も)?(?:お願い|" + _TRAVEL + "|" + _VOICE + ")" + _ASK + "$", last)
    if opposite:
        return Move("ear" if opposite[1] else "side", "opposite")
    direct = _DIRECTION.search(last)
    if direct:
        ear = direct["ear"] or re.search("囁|ささや|吹き|来て|きて|近づいて|近寄って", direct["action"])
        return Move("ear" if ear else "side", direct["side"])
    want = re.search(r"(左|右)(?:側|隣)?(?:で|から)聞こえるように(?:して|なるといい)(?:ほしい|かも)?(?:ね)?$", last)
    if want:
        return Move("side", want[1])
    care = re.fullmatch(r"(?:(左|右)の?)?耳(?:かき|掃除)(?:を)?して" + _ASK, body)
    if care:
        return Move("ear", care[1] or "")
    if whisper := _whisper_placement(body):
        return whisper
    if _EAR.search(last):
        return Move("ear")
    relative = re.search(r"(?:もっと|もう少し|もうちょっと|あと少し)(近く|遠く)(?:で|に|へ)?(?:お願い)?$", last)
    if relative:
        return Move("near" if relative[1] == "近く" else "far")
    for move in _MOVE.finditer(last):
        if not _END.fullmatch(last[move.end():]):
            continue
        if move[0] == "寄って" and not re.search(r"こっち|そば|側|隣|もう|少し|ちょっと", last[:move.start()]):
            continue
        if tail and move.lastgroup == "near":
            return Move("ear" if tail["ear"] else "side", tail["side"])
        return Move(move.lastgroup)

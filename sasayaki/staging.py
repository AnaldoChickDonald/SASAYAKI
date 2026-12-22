"""Script-wide scene planning. No language model is required."""
from dataclasses import dataclass
import re

from .direction import interpret
from .situations import CLOSE_POSES, proximity_phase, recognize, decline

# A model may only suggest these roles. It never chooses coordinates, sides,
# filenames, speech, timing or an executable operation.
SCENES = ("ear", "private", "massage", "nursing", "sleep", "comfort")
ROLES = SCENES + ("chat", "lead", "fetch", "resume", "check", "stay", "out")
_HINTS = (
    ("private", r"ここだけ|ふたりの秘密|二人の秘密|聞かれちゃ|声を落と|聞こえないように|(?:みんな|他の人)には(?:まだ)?(?:黙って|秘密|内緒)|二人きりだから|誰にも内緒"),
    ("ear", r"耳[掻か]き|耳掃除|耳そうじ|お耳を|耳の奥|綿棒|梵天"),
    ("nursing", r"看病|(?:三十[七八九]|3[789])度|熱(?:がある|っぽ|を測|をはか|は何度)|体温計|おでこ|冷えピタ|氷枕|お薬|風邪|咳が|冷たいタオル|お粥|おかゆ"),
    ("massage", r"マッサージ|揉んで|揉むね|もみほぐ|ほぐす|ほぐして|肩が凝|肩こり|肩凝|凝ってる|ツボを|指圧"),
    ("sleep", r"寝かしつけ|眠れない|寝付けない|添い寝|布団に|おやすみ|寝るまで|寝ちゃって|一緒に寝|眠くな|目を閉じ|眠って|トントン"),
    ("comfort", r"甘えて|甘やか|よしよし|泣いていい|つらかった|辛かった|頑張った|がんばった|えらいね|なでなで|撫でて|撫でる|ぎゅっと|ぎゅー|抱きしめ"),
)
_HINTS = [(name, re.compile(expr)) for name, expr in _HINTS]
_LEAD = re.compile(r"こっちに|ちょっとだけ|待ってね|聞いてほしい|始めよう|疲れてる|顔を見せ|横になって|座って|楽にして|力を抜いて|後ろ向いて")
_FETCH = re.compile(r"取って(?:くる|きます|くるね)|取りに|持ってくる|用意してくる|探してくる|ちょっと待ってて|席を外|行ってくる")
_RESUME = re.compile(r"お待たせ|持ってきた|持って来た|戻ったよ|戻ってきた|取ってきた|ただいま")
_END = re.compile(r"ここまでに|これで終|お疲れ様でした|起きていい|もういいよ|また明日|それじゃあね|一旦やめ|話を戻|そう言えば|では次の話")
_SKIP = re.compile(r"という話|の話を|って知って|の動画|の予約|の店|の値段|って何|を買|のことを|してほしくない|したくない|(?<!我慢)しなくていい|近づかなくてもいい|しないで")
_TASK = re.compile(r"そっと|軽く|始める|いくよ|するね|当てる|拭く|拭いて|飲んで|張ってる|固いね|押すね|強さ|この辺|ほらね|息を吐|ゆっくり|とんとん|そのまま")
_NEUTRAL = re.compile(r"天気|雨が|晴れ|ランチ|何時|の予定|駅まで|どこ行|買い物|何食べ|お昼ご飯")


@dataclass(frozen=True)
class Step:
    scene: str = "chat"
    action: str = "pass"
    farewell: bool = False


def _classify(line, cue):
    s = re.sub(r"\s+", "", line["text"])
    if cue.beat is None:
        return "authored"
    if cue.beat == "end" or cue.signal[1] == "release":
        return "out"
    if cue.signal[2]:
        return "side"
    if cue.beat == "hush":
        return "private"
    if cue.beat in ("omit", "fixed", "mention") or cue.signal[1] == "skip":
        return "barrier"
    if _SKIP.search(s):
        return "out"
    event = recognize(s)
    if event == "aside":
        return "private"
    if event == "farewell" or _END.search(s):
        return "out"
    if _FETCH.search(s):
        return "fetch"
    if _RESUME.search(s):
        return "resume"
    if cue.kind == "whisper" or cue.signal[1] == "aside":
        return "private"
    if cue.signal[1] == "near":
        return "position"
    if cue.signal[1] == "ear" or cue.beat == "tool":
        return "ear"
    for name, pattern in _HINTS:
        if pattern.search(s):
            return name
    if "羊が" in s:
        return "reading"
    if _NEUTRAL.search(s):
        return "chat"
    if cue.beat == "tell":
        return "tell"
    if cue.beat == "setup" or cue.signal[1] == "pillow" or _LEAD.search(s):
        return "lead"
    if s.startswith(("今なら大丈夫", "今なら平気")):
        return ""
    if cue.beat == "check" or cue.signal[1] == "check":
        return "check"
    if cue.beat == "action" or _TASK.search(s):
        return "stay"
    if cue.beat == "rest":
        return "sleep"
    return ""


def _link_phrases(lines, local, times):
    # A weak hint earns a role only within a short, uninterrupted exchange.
    # Switching off the light in isolation could be a perfectly ordinary chore.
    prior = []
    for i, (line, tag) in enumerate(zip(lines, local)):
        if (tag in ("out", "chat", "barrier", "authored", "side", "position", "reading")
                or i and times[i][0]-times[i-1][1] > 2.5):
            prior.clear()
        if tag not in ("", "lead", "check", "stay"):
            prior.clear()
            continue
        s = re.sub(r"[\s、,]", "", line["text"])
        recent = [value for j,value in prior[-4:] if times[i][0]-times[j][1] <= 10.]
        if re.search(r"(電気|明かり|灯り|照明)(を)?消", s) and "awake" in recent:
            local[i] = "sleep"
            prior.append((i, "dark"))
        elif "dark" in recent and re.search(r"朝まで|そばに|おいで|一緒に", s):
            local[i] = "sleep"
        elif re.search(r"まだ起き|寝られ|寝れない|眠れ", s):
            prior.append((i, "awake"))
        elif re.search(r"顔が赤|顔色が悪|しんどそう|寒気が", s):
            prior.append((i, "unwell"))
        elif "unwell" in recent and re.search(r"測って|測ろう|測る|冷や|横にな", s):
            local[i] = "nursing"
        else:
            prior.append((i, ""))


def _resolve(local, suggested, times=None):
    """Strong cues win. Require support before an inferred ear approach."""
    if not suggested:
        return local
    merged = local.copy()
    for i, guess in enumerate(suggested):
        if local[i] not in ("", "lead", "stay", "check"):
            continue
        if guess in SCENES:
            neighbors = [j for j in (i-1, i+1) if 0 <= j < len(local)]
            for j in (i-2, i+2):
                if 0 <= j < len(local) and local[(i+j)//2] in ("", "stay", "check"):
                    neighbors.append(j)
            if times is not None:
                neighbors = [j for j in neighbors if all(
                    times[k][0]-times[k-1][1] <= 2.5 for k in range(min(i, j)+1, max(i, j)+1))]
            if any(local[j] == guess or (suggested[j] == guess and
                   local[j] in ("", "lead", "stay", "check")) for j in neighbors):
                if local[i] not in ("check", "lead"):
                    merged[i] = guess
        elif not local[i] and guess in ("lead", "stay", "check", "out", "fetch", "resume"):
            merged[i] = guess
    return merged


def _sequence(lines, cues, times, roles, local):
    # Keep both scene and phase. A prop change interrupts proximity without
    # finishing the treatment. A new subject stops it immediately.
    steps = []
    preparing_until = -1
    scene = None
    away = False
    until = 0.
    last = 0.
    stage = 0
    proximity = ""
    for i, (label, cue, (a, b)) in enumerate(zip(roles, cues, times, strict=True)):
        if scene and (a > until or a-last > (10. if away else 3.5)):
            scene = None
        if not scene:
            away, stage = False, 0
        gap = a-last
        last = b
        text = lines[i]["text"]
        eligible = (proximity and scene in ("sleep", "comfort") and 0 <= gap <= 2.5
                    and label in ("", "check", "stay", "lead", "sleep", "comfort", "position"))
        phase = proximity_phase(text, proximity) if eligible else ""
        if label == "position" and phase != "ask":
            phase = ""
        if eligible and decline(text) and label != "position":
            label = "out"
        step = Step()
        if phase:
            stage += 1
            action = "maintain" if phase == proximity else phase
            step = Step(scene, action)
            until = b+7.
        elif eligible and proximity == "ask" and label in ("lead", "check", "stay"):
            step = Step(scene, "maintain")
        elif label in ("authored", "barrier", "position", "side"):
            step = Step("explicit", "pass")
            scene = None
            if label == "side" and cue.signal[1] == "ear":
                scene, stage, until = "ear", 2, b+6.
        elif label == "reading":
            step = Step("sleep", "leave")
            scene = None
        elif label in ("out", "chat"):
            if scene or label == "out":
                step = Step(scene or "chat", "leave", recognize(text) == "farewell")
            scene = None
        elif label == "fetch":
            prop = next((name for name, pattern in _HINTS if pattern.search(lines[i]["text"])), None)
            if scene or prop or cue.signal[1] == "ear":
                scene = prop or scene or "ear"
                step = Step(scene, "fetch")
                away, until = True, b+10.
        elif label == "resume" and away:
            step = Step(scene, "resume")
            away, stage, until = False, 1, b+6.
        elif label in SCENES:
            if label != scene:
                stage = 0
            scene = label
            away = False
            stage += 1
            # Repetition alone must not generate a fresh movement each line.
            explicit = scene == "private" and local[i] == "private"
            action = "work" if stage >= 2 or explicit else "approach"
            if stage > 2:
                action = "maintain"
            step = Step(scene, action)
            until = b + (5. if scene == "private" else 7.)
        elif scene and away:
            step = Step(scene, "away")
        elif scene == "private" and label == "tell":
            step = Step(scene, "work")
            until = b+4.
        elif scene and label in ("check", "stay", "lead"):
            stage += 1
            step = Step(scene, "check" if label == "check" else "work")
        elif scene and b-a <= 4. and b <= until:
            step = Step(scene, "stay")
        elif scene:
            step = Step(scene, "leave")
            scene = None
        elif i < preparing_until:
            step = Step(roles[preparing_until], "prepare")
        elif label == "lead":
            for j in range(i+1, min(i+4, len(lines))):
                if times[j][0]-b > 7 or times[j][0]-times[j-1][1] > 2.5:
                    break
                if roles[j] in SCENES:
                    preparing_until = j
                    step = Step(roles[j], "prepare")
                    break
                if roles[j] not in ("", "lead", "check"):
                    break
        # Only adjacent cues can complete a pending question.
        if phase:
            proximity = phase
        elif step.scene == "sleep" and step.action == "approach":
            proximity = "bed"
        elif step.scene == "comfort" and recognize(text) == "hug":
            proximity = "hug"
        else:
            proximity = ""
        steps.append(step)
    return steps


def arrange(lines, *, cues=None, times=None, llm_port=None):
    """Plan in playback order. Script-only previews use a provisional clock."""
    cues = cues if cues is not None else [interpret(line) for line in lines]
    if times is None:
        times = [(2.5*i, 2.5*i+2.) for i in range(len(lines))]
    local = [_classify(line, cue) for line, cue in zip(lines, cues, strict=True)]
    _link_phrases(lines, local, times)
    source, hints = "local", None
    if llm_port is not None:
        from .script_llm import suggestions
        hints = suggestions(lines, local, llm_port)
        source = "llm" if hints else "fallback"
    roles = _resolve(local, hints, times)
    return _sequence(lines, cues, times, roles, local), source


# Each row is (preparation, first approach, working position). All angles
# are unsigned. The existing timeline director owns the ear and crossings.
_POSES = {
    "ear":     ((16., .19), (37., .42), (67., .70)),
    "private": ((19., .26), (42., .48), (72., .75)),
    "massage": ((12., .14), (26., .28), (44., .43)),
    "nursing": ((10., .12), (19., .25), (29., .44)),
    "sleep":   ((12., .16), CLOSE_POSES["bed"], (40., .48)),
    "comfort": ((13., .16), (24., .32), (38., .50)),
}


def refine(step, action, pose, expires, previous, director, end, weight):
    """Convert a validated action to a target, preserving authored motion."""
    scene, phase = step.scene, step.action
    if phase == "pass" or action == "cross":
        return action, pose, expires
    if phase in ("leave", "fetch", "away"):
        director.until = director.last_ear = director.anchor = -100.
        return ("release" if phase == "leave" else "fetch"), (0., 0.), None
    if phase in CLOSE_POSES:
        return phase, CLOSE_POSES[phase], None
    if phase == "stay":
        if previous[0] < 12:
            return action, pose, expires
        return "stay", (previous[0]*.965, previous[1]*.965), None
    if phase == "maintain" and previous[0] > 12:
        return "stay", previous, None
    if phase == "prepare":
        index = 0
    elif phase in ("approach", "resume"):
        index = 1
    else:
        index = 2
    angle, near = _POSES[scene][index]
    if scene == "ear" and index == 2:
        director.anchor = director.last_ear = end
        director.until = end+2.4
    if phase == "check" and scene not in ("ear", "private"):
        angle, near = angle*.84, near*.85
    # Retain the lightweight fit for small variations in each performance.
    delta = (weight-.5) * (4. if index < 2 else 6.)
    return phase, (angle+delta, near+delta*.009), None

"""Keep spoken questions separate from the movement that follows."""
import unittest
from unittest.mock import patch

import numpy as np

from sasayaki import RATE, Scene, staging
from sasayaki.direction import interpret, plan

BED = "今日は一緒に寝ようか。"
ASK = "もう少しそっちに寄ってもいい？"
WARM = "うん、あったかいね。"
STAY = "このまま眠ろうね。"


def perform(*texts, side="left", gap=40, sync=True):
    # Two-second clips with known speech tails. In the third take a
    # short acknowledgement is followed by a 40-centisecond pause.
    n = RATE//100
    lines = [dict(text=t) for t in texts]
    times = [(i*(200+gap), i*(200+gap)+200) for i in range(len(lines))]
    x = np.zeros(times[-1][-1]*n)
    spans = []
    for i, (a,b) in enumerate(times):
        spans.append((str(i), a*n, b*n, interpret(lines[i])))
        x[(a+10)*n:(b-10)*n] = .1*np.sin(2*np.pi*200*np.arange(180*n)/RATE)
        if i == 2:
            x[(a+55)*n:(a+95)*n] = 0.
    steps, _ = staging.arrange(lines, times=[(a/100, b/100) for a,b in times])
    return plan(spans, len(x), side, x, steps=steps, sync=sync)


class ProximityTests(unittest.TestCase):
    def test_moves_after_question_and_arrives_in_pause(self):
        angle, depth, rows = perform(BED, ASK, WARM, STAY)
        self.assertEqual(rows[1]["cue"], "ask")
        self.assertEqual(rows[2]["sync"], "nestle")
        start, end = rows[2]["motionWindowSec"]
        self.assertGreater(start, rows[1]["tailEndSec"])
        self.assertLess(start, rows[2]["onsetSec"])
        self.assertAlmostEqual(end, rows[2]["pauseSec"][1])
        self.assertTrue(.30 < depth[425] < .38)
        self.assertTrue(.55 < depth[500] < .78)
        self.assertTrue(np.all((.82 < depth[600:]) & (depth[600:] < .89)))
        self.assertTrue(np.all((-55 < angle[100:]) & (angle[100:] < 0)))
        self.assertLess(abs(np.diff(depth)).max(), .015)
        other, mirrored, _ = perform(BED, ASK, WARM, STAY, side="right")
        np.testing.assert_allclose(other, -angle)
        np.testing.assert_allclose(mirrored, depth)

    def test_clip_clock_and_expiry(self):
        _, d, rows = perform(BED, ASK, WARM, gap=0, sync=False)
        self.assertNotIn("sync", rows[2])
        self.assertLess(d[380], .39)
        self.assertGreater(d[-1], .8)
        for gap in (251, 420):
            self.assertNotEqual(perform(BED, ASK, WARM, gap=gap)[2][2]["cue"], "nestle")

    def test_rejection_or_unrelated_words_do_not_pull_closer(self):
        for text in ("ちょっと待って。", "だめ。", "やめて。", "そこから離れて。", "いいえ。", "そのままで。",
                     "「あったかいね」って言った。", "明日の予定は？", "もう少し寄ってもいい？",
                     "仕事に行くね。", "あとでコンビニに寄ってもいい？"):
            self.assertLess(perform(BED, ASK, text)[1][400:].max(), .4, text)
        for text in ("[whisper]あったかいね。", "右耳で囁いて。"):
            self.assertNotEqual(perform(BED, ASK, text)[2][2]["cue"], "nestle")

    def test_context_and_additional_step(self):
        for ask, join in (("寄ってもいい？", "じゃあ、失礼します。"),
                          ("もう少し近づいてもいい？", "いいよ。"), (ASK, "うん、くっつこう。")):
            a,d,_ = perform(BED, ask, join, "もうちょっとだけ。", "もう少しだけ。")
            self.assertAlmostEqual(d[650], .85, places=2)
            self.assertAlmostEqual(d[-1], .91, places=2)
            self.assertLess(abs(a).max(), 55)
        self.assertLess(perform(ASK, WARM)[1].max(), .5)

    def test_invitation_variants_in_both_modes(self):
        for ask in ("そっちに行ってもいい？", "もうちょっとくっついていい？",
                    "となりへいっていいかな？", "寄り添っても良いですか？",
                    "もう少し、近付いていい？"):
            with self.subTest(ask=ask):
                _, depth, rows = perform(BED, ask, WARM)
                self.assertEqual(rows[1]["cue"], "ask")
                self.assertGreater(depth[-1], .8)
                self.assertLess(perform(BED, ask, "ちょっと待って。")[1].max(), .4)
                s = Scene(secret_side="left")
                for line in (BED, ask, WARM):
                    s.render(np.zeros(RATE), reply=line)
                    depth = s.last_path["points"][-1][1]
                    self.assertTrue(depth > .8 if line == WARM else depth < .4)
        for text in ("駅のそばに行っていい？", "コンビニに寄っていい？",
                     "「そっちに行ってもいい？」", "そっちに行ってもいいって言った？",
                     "明日は仕事に行っていい？", "行っていい？"):
            self.assertNotEqual(perform(BED, text, WARM)[2][1]["cue"], "ask", text)

    def test_live_preview_and_listener(self):
        x = np.zeros(RATE)
        for side, sign in (("left",-1), ("right",1)):
            s = Scene(secret_side=side)
            s.render(x, reply=BED)
            s.render(x, reply=ASK)
            before = s.last_path
            s.render(x, reply=WARM, commit=False)
            self.assertIs(s.last_path, before)
            s.render(x, reply=WARM)
            p = np.asarray(s.last_path["points"])
            self.assertTrue(.32 < p[0,1] < .38 and .80 < p[-1,1] < .92)
            self.assertGreater((p[-1,0]-p[0,0])*sign, 15)
            s.render(x, reply=STAY)
            self.assertGreater(min(d for _,d in s.last_path["points"]), .79)
            self.assertFalse(s.last_path["earActive"])
            self.assertEqual(s.last_path["earIntensity"], "natural")
            s.render(x, reply=WARM, to="front")
            self.assertEqual(s.position, "front")
        for kwargs in (dict(request="だめ"),dict(listener="やめて"),dict(gesture="still")):
            s = Scene()
            for t in (BED, ASK):
                s.render(x, reply=t)
            s.render(x, reply=WARM, **kwargs)
            self.assertLess(max(d for _,d in s.last_path["points"]), .4)

    def test_cancelling_does_not_snap_to_default_or_leave_an_offer(self):
        x = np.zeros(RATE)
        for refusal in ("来ないで", "近づかないで", "まだいいとは言ってないよ"):
            s = Scene()
            for t in (BED, ASK):
                s.render(x, reply=t)
            s.render(x, request=refusal, reply=WARM)
            self.assertLess(max(d for _,d in s.last_path["points"]), .4, refusal)
            s.render(x, reply=WARM)
            self.assertLess(max(d for _,d in s.last_path["points"]), .4, refusal)

    def test_live_expiry_and_off(self):
        x = np.zeros(RATE)
        with patch("sasayaki.core.monotonic", return_value=0.) as now:
            for s in (Scene(), Scene(motion="off"), Scene(adaptive=False)):
                now.return_value = 0.
                for t in (BED, ASK):
                    s.render(x, reply=t)
                now.return_value = 26.
                s.render(x, reply=WARM)
                self.assertEqual(s.position, "front")

    def test_departure_waits_for_farewell(self):
        bye = "じゃあ、そろそろ行くね。"
        _,d,rows = perform(BED, ASK, WARM, bye)
        self.assertEqual(rows[-1]["sync"], "farewell")
        self.assertGreater(d[770], .8)
        self.assertLess(d[-1], .05)
        s = Scene()
        for t in (BED, ASK, WARM, bye):
            s.render(np.zeros(2*RATE), reply=t)
        path = np.asarray(s.last_path["points"])
        self.assertGreater(path[15,1], .79)
        self.assertLess(path[-1,1], .04)

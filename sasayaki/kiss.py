"""Local contact gestures on the existing script clock (no resampling)."""
import re

import numpy as np

from .script_sync import HZ


_KISS = re.compile(r"\b(?:kiss(?:es|ing)?|smooch(?:es|ing)?)\b|キス|口づけ|くちづけ|ちゅ|チュ|💋", re.I)
_EAR = re.compile(r"\bears?\b|耳|👂", re.I)


def target(tag, whispered=False):
    """Only performance metadata reaches this function. None means another effect."""
    if not _KISS.search(tag):
        return None
    if re.search(r"\bcheeks?\b|ほっぺ|頬|ほお", tag, re.I):
        degrees = 20
    elif re.search(r"\b(?:neck|nape)\b|首|うなじ", tag, re.I):
        degrees = 38
    elif _EAR.search(tag) or whispered:
        return "ear"
    elif re.search(r"\b(?:lips?|front)\b|唇|くちびる|正面", tag, re.I):
        return "front"
    else:
        return "auto"
    hand = -1 if re.search(r"\bleft\b|左", tag, re.I) else (
        1 if re.search(r"\bright\b|右", tag, re.I) else 0)
    return degrees, hand


def bearing(where, sign, at_ear):
    if where is None or where == "ear" or (where == "auto" and at_ear):
        return None
    if where in ("auto", "front"):
        return 0
    angle, hand = where
    return angle * (hand or sign)


def _ease(u):
    return u*u*(3.-2.*u)


def focus(angle, depth, events):
    """Shape just the lead, contact and release. Events are (first, last, signed angle).

    Two nearby contacts share a breath instead of returning to the original
    position in between. The existing near-field filters supply extra warmth
    and suppress room returns as depth approaches one.
    """
    if not events:
        return
    limit = len(angle)-1
    reach = round(.76*HZ)
    groups = []
    for a,b,az in sorted(events):
        a,b = max(0, a), min(limit, b)
        if a > b:
            continue
        if groups and a-groups[-1][1] <= 2*reach and groups[-1][2] == az:
            groups[-1][3].append((groups[-1][1], a))
            groups[-1][1] = max(b, groups[-1][1])
        else:
            groups.append([a,b,az,[]])

    for i,(a,b,az,gaps) in enumerate(groups):
        # Clip the rendered slice, not the gesture. A contact at the end
        # of a file must not snap back on its last sample.
        left = a-reach
        right = b+reach
        if i:
            left = max(left, (groups[i-1][1]+a)//2)
        if i+1 < len(groups):
            right = min(right, (b+groups[i+1][0])//2)
        if right < left:
            continue
        cut = slice(max(0,left), min(limit,right)+1)
        ticks = np.arange(cut.start,cut.stop)
        to = _ease(np.clip((ticks-left)/max(1,a-left),0,1)) if a>left else 1.
        away = _ease(np.clip((right-ticks)/max(1,right-b),0,1)) if right>b else 1.
        mix = np.ones(len(ticks))*to*away
        for start,stop in gaps:
            if stop-start > 1:
                mid = (ticks>start) & (ticks<stop)
                u = (ticks[mid]-start)/(stop-start)
                mix[mid] *= 1.-.12*min(1., (stop-start)/(.7*HZ))*np.sin(np.pi*u)**2
        angle[cut] += (az-angle[cut])*mix
        near = .98 if az==0 else .94 if abs(az)>=66 else .86 if abs(az)<=25 else .82
        depth[cut] += (near-depth[cut])*mix

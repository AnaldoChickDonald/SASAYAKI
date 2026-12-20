"""Conservative adjustments to spontaneous gestures only."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Tuning:
    lean: int = 100
    retreat: int = 100
    speed: int = 100
    variation: int = 60

    def __post_init__(self):
        for value, low, high in ((self.lean, 0, 150), (self.retreat, 0, 150),
                                 (self.speed, 70, 130), (self.variation, 0, 100)):
            if type(value) is not int or not low <= value <= high:
                raise ValueError("Invalid gesture tuning")

    @classmethod
    def parse(cls, data):
        if isinstance(data, cls):
            return data
        if not isinstance(data, dict) or set(data) != {"lean", "retreat", "speed", "variation"}:
            raise ValueError("Invalid gesture preset")
        return cls(**data)

    def adjust(self, cue, pulse, period, micro, repeats):
        factor = (self.lean if cue == "lean_in" else self.retreat) / 100
        period *= 100 / self.speed
        if self.variation and repeats >= 2:
            # Keep the same direction. Ease off on the third repetition and
            # vary depth and timing independently, without draws or an LLM.
            depth = (.34, .12, .25, .04, .18)[(repeats-2) % 5]
            factor *= 1 - depth*self.variation/100
            period *= 1 + (.15 if repeats % 2 == 0 else -.10)*self.variation/100
        return pulse*factor, period, micro*factor

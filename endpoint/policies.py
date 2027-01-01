"""Four ways to decide the user has stopped talking.

The first is the classic: wait for N frames of quiet, where quiet means below a
constant that was chosen in a quiet room. The others define quiet relative to a noise
floor they track while the call runs, so the same constant means the same thing in a
cafe as it does at a desk.

A fourth idea, scaling the wait with the measured floor, was written and removed: it
never beat the plain adaptive version, because the floor says how loud a room is and
not how long a masking burst lasts, and it is the burst that sets the wait.

The floor tracker only falls fast and rises slowly. A tracker that follows the signal
upward would climb on the speech itself and then call the speech silence, which is
the failure mode that makes naive adaptive detectors worse than fixed ones.
"""

from dataclasses import dataclass


class Policy:
    name = "policy"

    def detect(self, probability):
        """Frame index where the policy declares the turn over, or None."""
        raise NotImplementedError

    def describe(self):
        return self.name


class FixedSilence(Policy):
    name = "fixed-silence"

    def __init__(self, hold_ms=500, speech_threshold=0.5):
        self.hold = max(1, int(round(hold_ms / 10)))
        self.speech_threshold = speech_threshold

    def detect(self, probability):
        quiet = 0
        spoke = False
        for index, value in enumerate(probability):
            if value >= self.speech_threshold:
                spoke = True
                quiet = 0
            elif spoke:
                quiet += 1
                if quiet >= self.hold:
                    return index
        return None

    def describe(self):
        return "fixed-silence hold %dms" % (self.hold * 10)


class FloorTracker:
    """A noise floor that falls quickly and rises slowly, in probability units."""

    def __init__(self, start=0.05, fall=0.2, rise=0.005):
        self.value = start
        self.fall = fall
        self.rise = rise

    def update(self, sample):
        if sample < self.value:
            self.value = (1 - self.fall) * self.value + self.fall * sample
        else:
            self.value = (1 - self.rise) * self.value + self.rise * sample
        return self.value


class AdaptiveFloor(Policy):
    """Quiet means below the tracked floor plus a margin."""

    name = "adaptive-floor"

    def __init__(self, hold_ms=400, margin=0.30):
        self.hold = max(1, int(round(hold_ms / 10)))
        self.margin = margin

    def detect(self, probability):
        tracker = FloorTracker()
        quiet = 0
        spoke = False
        for index, value in enumerate(probability):
            floor = tracker.update(value)
            if value >= floor + self.margin:
                spoke = True
                quiet = 0
            elif spoke:
                quiet += 1
                if quiet >= self.hold:
                    return index
        return None

    def describe(self):
        return "adaptive-floor hold %dms margin %.2f" % (self.hold * 10, self.margin)


class Hysteresis(Policy):
    """Two constants instead of one: speech starts loud and continues until quiet."""

    name = "hysteresis"

    def __init__(self, hold_ms=500, high=0.60, low=0.40):
        self.hold = max(1, int(round(hold_ms / 10)))
        self.high = high
        self.low = low

    def detect(self, probability):
        speaking = False
        quiet = 0
        for index, value in enumerate(probability):
            if not speaking and value >= self.high:
                speaking = True
                quiet = 0
            elif speaking and value < self.low:
                quiet += 1
                if quiet >= self.hold:
                    return index
            elif speaking:
                quiet = 0
        return None

    def describe(self):
        return "hysteresis hold %dms %.2f/%.2f" % (self.hold * 10, self.high, self.low)


POLICIES = (FixedSilence, AdaptiveFloor, Hysteresis)

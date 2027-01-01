"""Synthetic VAD output for three rooms, with the truth kept alongside.

Each frame is 10 ms. The truth says whether the person was speaking; the probability
is what a voice activity detector reported. Noise does two different things and both
are modelled: it masks speech, so a spoken stretch comes back quiet, and it imitates
speech, so a silent stretch comes back loud.

Both arrive in bursts rather than frame by frame, because that is how rooms behave: a
truck passes and masks half a second of speech, a table of people laughs and looks
like talking for a moment. Independent per-frame noise almost never produces a run
long enough to fool an endpointer, which is why the burst is the part that matters.
"""

import random
from dataclasses import dataclass

FRAME_MS = 10
TRAILING_SILENCE_MS = 3000

ENVIRONMENTS = {
    # floor: typical probability in silence. babble: per-frame chance a silent frame
    # looks like speech. mask: per-frame chance a spoken frame looks like silence.
    # babble_burst / mask_burst: chance the utterance contains a burst of each.
    "quiet": {"floor": 0.04, "babble": 0.02, "mask": 0.02, "babble_burst": 0.0, "mask_burst": 0.0},
    "cafe": {"floor": 0.30, "babble": 0.15, "mask": 0.05, "babble_burst": 0.60, "mask_burst": 0.05},
    "street": {"floor": 0.16, "babble": 0.06, "mask": 0.06, "babble_burst": 0.10, "mask_burst": 0.65},
}


@dataclass(frozen=True)
class Utterance:
    utterance_id: str
    environment: str
    truth: tuple
    probability: tuple

    @property
    def true_end(self):
        last = -1
        for index, speaking in enumerate(self.truth):
            if speaking:
                last = index
        return last

    @property
    def length(self):
        return len(self.probability)


def _frames(ms):
    return max(1, int(round(ms / FRAME_MS)))


def _clamp(value):
    return max(0.0, min(1.0, value))


def _bursts(rng, length, chance):
    """Frame flags for one or two bursts of 150 to 800 ms."""
    flags = [False] * length
    if chance <= 0 or rng.random() >= chance:
        return flags
    for _ in range(rng.randint(1, 2)):
        start = rng.randint(0, max(0, length - 1))
        duration = _frames(rng.randint(150, 800))
        for index in range(start, min(length, start + duration)):
            flags[index] = True
    return flags


def generate(count=200, seed=30, environments=None):
    """One list of utterances per environment."""
    rng = random.Random(seed)
    names = tuple(environments or ENVIRONMENTS)
    out = {name: [] for name in names}
    for name in names:
        settings = ENVIRONMENTS[name]
        for index in range(count):
            truth = []
            for _ in range(rng.randint(3, 10)):
                truth.extend([True] * _frames(rng.randint(250, 700)))
                truth.extend([False] * _frames(rng.randint(40, 260)))
            truth.extend([False] * _frames(TRAILING_SILENCE_MS))
            babble_burst = _bursts(rng, len(truth), settings["babble_burst"])
            mask_burst = _bursts(rng, len(truth), settings["mask_burst"])
            probability = []
            for frame, speaking in enumerate(truth):
                if speaking:
                    if mask_burst[frame] or rng.random() < settings["mask"]:
                        probability.append(_clamp(rng.gauss(0.33, 0.10)))
                    else:
                        probability.append(_clamp(rng.gauss(0.88, 0.06)))
                else:
                    if babble_burst[frame] or rng.random() < settings["babble"]:
                        probability.append(_clamp(rng.gauss(0.58, 0.10)))
                    else:
                        probability.append(_clamp(rng.gauss(settings["floor"], 0.05)))
            out[name].append(Utterance("%s-%03d" % (name, index), name, tuple(truth), tuple(probability)))
    return out

"""Cut-offs, latency, hangs, and the operating point a policy can actually be run at.

Three outcomes, and they are not interchangeable. A cut-off ends the turn while the
person is still talking. Latency is the wait after they stop. A hang never ends the
turn at all inside the trailing silence, which in a product means the assistant sits
there saying nothing.

So a parameter is only usable if it keeps cut-offs and hangs under their budgets;
among those, the fastest wins.
"""

from dataclasses import dataclass

from .data import FRAME_MS


@dataclass(frozen=True)
class Point:
    policy: str
    environment: str
    cut_off_rate: float
    hang_rate: float
    mean_latency_ms: float
    p95_latency_ms: float
    utterances: int

    def describe(self):
        return "%-40s cut-off %5.1f%%  hang %5.1f%%  mean %4dms  p95 %4dms" % (
            self.policy,
            self.cut_off_rate * 100,
            self.hang_rate * 100,
            round(self.mean_latency_ms),
            round(self.p95_latency_ms),
        )


def _percentile(values, share):
    if not values:
        return 0.0
    ordered = sorted(values)
    position = min(len(ordered) - 1, int(round(share * (len(ordered) - 1))))
    return float(ordered[position])


def evaluate(policy, utterances):
    cut_offs = hangs = 0
    latencies = []
    for utterance in utterances:
        detected = policy.detect(utterance.probability)
        if detected is None:
            hangs += 1
            continue
        if detected < utterance.true_end:
            cut_offs += 1
            continue
        latencies.append((detected - utterance.true_end) * FRAME_MS)
    total = len(utterances)
    return Point(
        policy.describe(),
        utterances[0].environment if utterances else "",
        cut_offs / total if total else 0.0,
        hangs / total if total else 0.0,
        sum(latencies) / len(latencies) if latencies else 0.0,
        _percentile(latencies, 0.95),
        total,
    )


def _build(policy_class, value):
    return policy_class(**value) if isinstance(value, dict) else policy_class(value)


def tune(policy_class, grid, utterances, cut_off_budget=0.02, hang_budget=0.05):
    """(policy, point) at the fastest parameter inside both budgets, or (None, best effort)."""
    best = None
    points = []
    for value in grid:
        policy = _build(policy_class, value)
        point = evaluate(policy, utterances)
        points.append(point)
        if point.cut_off_rate > cut_off_budget or point.hang_rate > hang_budget:
            continue
        key = (point.mean_latency_ms, point.cut_off_rate, point.hang_rate)
        if best is None or key < best[0]:
            best = (key, policy, point)
    if best is not None:
        return best[1], best[2]
    fallback = min(points, key=lambda point: (point.cut_off_rate + point.hang_rate, point.mean_latency_ms))
    return None, fallback

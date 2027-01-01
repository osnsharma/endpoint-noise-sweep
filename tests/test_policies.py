import unittest

from endpoint.policies import AdaptiveFloor, FixedSilence, FloorTracker, Hysteresis


def frames(pattern):
    """'s' for a spoken frame, '.' for a silent one."""
    return [0.9 if value == "s" else 0.05 for value in pattern]


class FixedSilenceTest(unittest.TestCase):
    def test_fires_after_the_hold(self):
        policy = FixedSilence(hold_ms=300)
        self.assertEqual(policy.detect(frames("ss" + "." * 30)), 2 + 29)

    def test_does_not_fire_before_the_hold(self):
        self.assertIsNone(FixedSilence(hold_ms=300).detect(frames("ss" + "." * 20)))

    def test_never_fires_without_speech(self):
        self.assertIsNone(FixedSilence(hold_ms=100).detect(frames("." * 50)))

    def test_speech_resets_the_counter(self):
        policy = FixedSilence(hold_ms=200)
        self.assertEqual(policy.detect(frames("ss" + "." * 10 + "s" + "." * 30)), 13 + 19)

    def test_describe_names_the_hold(self):
        self.assertEqual(FixedSilence(hold_ms=500).describe(), "fixed-silence hold 500ms")


class FloorTrackerTest(unittest.TestCase):
    def test_falls_fast_toward_quiet(self):
        tracker = FloorTracker(start=0.5)
        tracker.update(0.05)
        self.assertLess(tracker.value, 0.5)

    def test_rises_slowly_toward_loud(self):
        tracker = FloorTracker(start=0.05)
        tracker.update(0.9)
        self.assertLess(tracker.value, 0.1)


class AdaptiveFloorTest(unittest.TestCase):
    def test_learns_a_floor_that_sits_above_a_fixed_threshold(self):
        # a cafe floor of 0.45 would look like speech to a fixed 0.5 threshold
        cafe = [0.45] * 300 + [0.9] * 20 + [0.45] * 60
        policy = AdaptiveFloor(hold_ms=300, margin=0.2)
        self.assertIsNotNone(policy.detect(cafe))

    def test_does_not_fire_during_speech(self):
        self.assertIsNone(AdaptiveFloor(hold_ms=300, margin=0.3).detect(frames("s" * 60)))

    def test_describe_names_the_margin(self):
        self.assertEqual(AdaptiveFloor(hold_ms=300, margin=0.3).describe(), "adaptive-floor hold 300ms margin 0.30")


class HysteresisTest(unittest.TestCase):
    def test_a_marginal_frame_keeps_the_turn_open(self):
        # 0.72 is below the start threshold but above the stop threshold
        policy = Hysteresis(hold_ms=200, high=0.8, low=0.7)
        self.assertIsNone(policy.detect([0.9] * 5 + [0.72] * 30))

    def test_a_frame_below_the_stop_threshold_starts_the_wait(self):
        policy = Hysteresis(hold_ms=200, high=0.8, low=0.7)
        self.assertIsNotNone(policy.detect([0.9] * 5 + [0.65] * 30))

    def test_a_value_below_low_counts_as_quiet(self):
        policy = Hysteresis(hold_ms=200, high=0.8, low=0.7)
        self.assertIsNotNone(policy.detect([0.9] * 5 + [0.1] * 30))

    def test_a_loud_frame_restarts_the_turn(self):
        policy = Hysteresis(hold_ms=200, high=0.8, low=0.7)
        self.assertIsNone(policy.detect([0.1] * 40))

    def test_describe_names_both_thresholds(self):
        self.assertEqual(Hysteresis(hold_ms=300, high=0.8, low=0.7).describe(), "hysteresis hold 300ms 0.80/0.70")


if __name__ == "__main__":
    unittest.main()

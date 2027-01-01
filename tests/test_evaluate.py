import unittest

from endpoint.data import Utterance
from endpoint.evaluate import _percentile, evaluate, tune
from endpoint.policies import FixedSilence


def utterance(truth, probability, name="u"):
    return Utterance(name, "quiet", tuple(truth), tuple(probability))


SPEECH_THEN_SILENCE = utterance([True] * 5 + [False] * 40, [0.9] * 5 + [0.05] * 40)


class EvaluateTest(unittest.TestCase):
    def test_latency_is_measured_from_the_true_end(self):
        point = evaluate(FixedSilence(hold_ms=100), [SPEECH_THEN_SILENCE])
        self.assertEqual(point.mean_latency_ms, 100)
        self.assertEqual(point.cut_off_rate, 0.0)

    def test_an_early_detection_is_a_cut_off(self):
        early = utterance([True] * 20 + [False] * 5 + [True] * 20 + [False] * 40, [0.9] * 20 + [0.05] * 5 + [0.9] * 20 + [0.05] * 40)
        point = evaluate(FixedSilence(hold_ms=50), [early])
        self.assertEqual(point.cut_off_rate, 1.0)

    def test_never_detecting_is_a_hang(self):
        hang = utterance([True] * 5 + [False] * 5, [0.9] * 5 + [0.05] * 5)
        point = evaluate(FixedSilence(hold_ms=500), [hang])
        self.assertEqual(point.hang_rate, 1.0)
        self.assertEqual(point.mean_latency_ms, 0.0)

    def test_rates_are_fractions_of_the_sample(self):
        point = evaluate(FixedSilence(hold_ms=100), [SPEECH_THEN_SILENCE] * 4)
        self.assertEqual(point.utterances, 4)
        self.assertEqual(point.cut_off_rate, 0.0)

    def test_percentile_interpolates_by_position(self):
        self.assertEqual(_percentile([], 0.95), 0.0)
        self.assertEqual(_percentile([1, 2, 3, 4], 0.5), 3)
        self.assertEqual(_percentile([5], 0.95), 5)


class TuneTest(unittest.TestCase):
    def test_picks_the_fastest_setting_inside_the_budget(self):
        samples = [SPEECH_THEN_SILENCE] * 20
        policy, point = tune(FixedSilence, ({"hold_ms": 100}, {"hold_ms": 500}), samples)
        self.assertEqual(policy.hold, 10)
        self.assertEqual(point.mean_latency_ms, 100)

    def test_reports_nothing_when_every_setting_breaks_the_budget(self):
        early = utterance([True] * 20 + [False] * 5 + [True] * 20 + [False] * 40, [0.9] * 20 + [0.05] * 5 + [0.9] * 20 + [0.05] * 40)
        policy, point = tune(FixedSilence, ({"hold_ms": 50},), [early] * 10)
        self.assertIsNone(policy)
        self.assertEqual(point.cut_off_rate, 1.0)


if __name__ == "__main__":
    unittest.main()

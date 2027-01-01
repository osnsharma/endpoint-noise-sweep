import unittest

from endpoint.data import ENVIRONMENTS, FRAME_MS, TRAILING_SILENCE_MS, generate


class GenerateTest(unittest.TestCase):
    def test_one_list_per_environment(self):
        data = generate(count=5, seed=1)
        self.assertEqual(set(data), set(ENVIRONMENTS))
        self.assertTrue(all(len(items) == 5 for items in data.values()))

    def test_same_seed_gives_the_same_frames(self):
        first = generate(count=3, seed=7)
        second = generate(count=3, seed=7)
        self.assertEqual(first["street"][0].probability, second["street"][0].probability)

    def test_different_seed_changes_the_frames(self):
        first = generate(count=3, seed=7)
        second = generate(count=3, seed=8)
        self.assertNotEqual(first["quiet"][0].probability, second["quiet"][0].probability)

    def test_probabilities_are_bounded(self):
        for items in generate(count=5, seed=2).values():
            for utterance in items:
                self.assertTrue(all(0.0 <= value <= 1.0 for value in utterance.probability))

    def test_truth_and_probability_are_the_same_length(self):
        for items in generate(count=5, seed=2).values():
            for utterance in items:
                self.assertEqual(len(utterance.truth), len(utterance.probability))
                self.assertEqual(utterance.length, len(utterance.probability))

    def test_every_utterance_ends_with_trailing_silence(self):
        tail = int(round(TRAILING_SILENCE_MS / FRAME_MS))
        for items in generate(count=3, seed=2).values():
            for utterance in items:
                self.assertFalse(any(utterance.truth[-tail:]))

    def test_true_end_points_at_the_last_speech_frame(self):
        for utterance in generate(count=3, seed=2)["cafe"]:
            self.assertTrue(utterance.truth[utterance.true_end])
            self.assertFalse(any(utterance.truth[utterance.true_end + 1 :]))

    def test_street_masks_more_speech_than_quiet_does(self):
        data = generate(count=40, seed=3)
        def masked(room):
            count = 0
            for utterance in data[room]:
                for speaking, value in zip(utterance.truth, utterance.probability):
                    if speaking and value < 0.5:
                        count += 1
            return count
        self.assertGreater(masked("street"), masked("quiet"))

    def test_cafe_has_more_false_speech_than_quiet(self):
        data = generate(count=40, seed=3)
        def babble(room):
            count = 0
            for utterance in data[room]:
                for speaking, value in zip(utterance.truth, utterance.probability):
                    if not speaking and value > 0.5:
                        count += 1
            return count
        self.assertGreater(babble("cafe"), babble("quiet"))


if __name__ == "__main__":
    unittest.main()
